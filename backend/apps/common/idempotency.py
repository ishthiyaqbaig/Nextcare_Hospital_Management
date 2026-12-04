import hashlib
import json
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.administration.models import SystemConfiguration

from .exceptions import NextCareApiError
from .models import IdempotencyStatus, RequestIdempotency

IDEMPOTENCY_KEY_PATTERN = re.compile(r"^[\x21-\x7E]{1,120}$")
DEFAULT_IDEMPOTENCY_LEASE_SECONDS = 30
DEFAULT_IDEMPOTENCY_RETENTION_DAYS = 30
SENSITIVE_RESPONSE_KEYS = frozenset(
    {
        "password",
        "token",
        "access_token",
        "refresh_token",
        "raw_token",
        "session_hash",
        "secret",
        "api_key",
        "authorization",
        "csrftoken",
        "csrf_token",
        "otp",
        "pin",
    }
)


class IdempotencyLeaseLostError(NextCareApiError):
    """Raised inside Tx 2 when another worker reclaimed the expired lease."""

    def __init__(
        self,
        message: str = "Idempotency lease expired and was reclaimed by another request.",
    ):
        super().__init__(
            code="IDEMPOTENCY_REQUEST_IN_PROGRESS",
            message=message,
            status_code=409,
            retryable=True,
            headers={"Retry-After": "1"},
        )


@dataclass(frozen=True)
class LeaseAcquisition:
    """Result of Phase 1 short idempotency lease acquisition."""

    outcome: str  # "acquired" | "replay"
    lease_id: uuid.UUID
    lease_token: uuid.UUID
    cached_status: int | None = None
    cached_body: Any = None


def validate_idempotency_key(raw_key: str | None) -> str:
    """Validate trimmed visible ASCII Idempotency-Key header (1..120 chars)."""
    if raw_key is None:
        raise NextCareApiError(
            code="IDEMPOTENCY_KEY_REQUIRED",
            message="Idempotency-Key header is required.",
            status_code=400,
        )
    if not isinstance(raw_key, str):
        raise NextCareApiError(
            code="IDEMPOTENCY_KEY_INVALID",
            message="Idempotency-Key header must be a visible ASCII string (1..120 chars).",
            status_code=400,
        )
    trimmed = raw_key.strip()
    if not trimmed or not IDEMPOTENCY_KEY_PATTERN.fullmatch(trimmed):
        raise NextCareApiError(
            code="IDEMPOTENCY_KEY_INVALID",
            message=(
                "Idempotency-Key must be 1..120 visible ASCII characters without "
                "whitespace or control characters."
            ),
            status_code=400,
        )
    return trimmed


def _canonical_json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (uuid.UUID, datetime)):
        return str(value)
    return str(value)


def compute_request_sha256(payload: Any) -> str:
    """Compute deterministic canonical SHA-256 hex digest for request payloads."""
    canonical = json.dumps(
        payload if payload is not None else {},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=_canonical_json_default,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def redact_response_body(value: Any) -> Any:
    """Recursively redact sensitive keys and coerce JSON-safe primitive values."""
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            if key_str.lower() in SENSITIVE_RESPONSE_KEYS:
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = redact_response_body(item)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [redact_response_body(item) for item in value]
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def _read_positive_int_config(
    config_key: str, *, value_keys: tuple[str, ...], default: int
) -> int:
    now = timezone.now()
    cfg = (
        SystemConfiguration.objects.filter(
            config_key=config_key,
            is_active=True,
            effective_from__lte=now,
        )
        .filter(effective_to__isnull=True)
        .order_by("-effective_from")
        .first()
    )
    if cfg is None:
        cfg = (
            SystemConfiguration.objects.filter(
                config_key=config_key,
                is_active=True,
                effective_from__lte=now,
                effective_to__gt=now,
            )
            .order_by("-effective_from")
            .first()
        )
    if cfg is None:
        return default
    raw = cfg.config_value
    candidate: Any = None
    if isinstance(raw, int) and not isinstance(raw, bool):
        candidate = raw
    elif isinstance(raw, dict):
        for candidate_key in (*value_keys, "value"):
            if candidate_key in raw:
                candidate = raw[candidate_key]
                break
    try:
        parsed = int(candidate)
    except (TypeError, ValueError):
        return default
    return parsed if parsed >= 1 else default


def get_idempotency_lease_seconds() -> int:
    return _read_positive_int_config(
        "sys.idempotency_lease_seconds",
        value_keys=("seconds", "lease_seconds"),
        default=DEFAULT_IDEMPOTENCY_LEASE_SECONDS,
    )


def get_idempotency_retention_days() -> int:
    return _read_positive_int_config(
        "sys.idempotency_retention_days",
        value_keys=("days", "retention_days"),
        default=DEFAULT_IDEMPOTENCY_RETENTION_DAYS,
    )


def acquire_idempotency_lease(
    *,
    scope: str,
    actor_user,
    idempotency_key: str,
    request_sha256: str,
    lease_seconds: int | None = None,
    retention_days: int | None = None,
    pre_replay_check: Callable[[], None] | None = None,
) -> LeaseAcquisition:
    """Tx 1: Acquire or reclaim an idempotency lease in a short committed transaction."""
    effective_lease = (
        lease_seconds if lease_seconds is not None else get_idempotency_lease_seconds()
    )
    effective_retention = (
        retention_days
        if retention_days is not None
        else get_idempotency_retention_days()
    )

    with transaction.atomic():
        now = timezone.now()
        lock_expires_at = now + timedelta(seconds=effective_lease)
        expires_at = now + timedelta(days=effective_retention)

        record = (
            RequestIdempotency.objects.select_for_update()
            .filter(
                scope=scope,
                actor_user=actor_user,
                idempotency_key=idempotency_key,
            )
            .first()
        )

        if record is None:
            new_token = uuid.uuid4()
            try:
                with transaction.atomic():
                    record = RequestIdempotency.objects.create(
                        scope=scope,
                        actor_user=actor_user,
                        idempotency_key=idempotency_key,
                        request_sha256=request_sha256,
                        status=IdempotencyStatus.IN_PROGRESS,
                        lease_token=new_token,
                        lock_expires_at=lock_expires_at,
                        expires_at=expires_at,
                    )
                return LeaseAcquisition(
                    outcome="acquired",
                    lease_id=record.id,
                    lease_token=new_token,
                )
            except IntegrityError:
                record = RequestIdempotency.objects.select_for_update().get(
                    scope=scope,
                    actor_user=actor_user,
                    idempotency_key=idempotency_key,
                )

        if record.request_sha256 != request_sha256:
            raise NextCareApiError(
                code="IDEMPOTENCY_PAYLOAD_CONFLICT",
                message="Idempotency-Key was already used with a different request payload.",
                status_code=409,
            )

        if record.status == IdempotencyStatus.COMPLETED:
            if pre_replay_check is not None:
                pre_replay_check()
            return LeaseAcquisition(
                outcome="replay",
                lease_id=record.id,
                lease_token=record.lease_token,
                cached_status=record.response_status,
                cached_body=record.response_body,
            )

        if (
            record.status == IdempotencyStatus.IN_PROGRESS
            and record.lock_expires_at > now
        ):
            raise NextCareApiError(
                code="IDEMPOTENCY_REQUEST_IN_PROGRESS",
                message="A request with this Idempotency-Key is already in progress.",
                status_code=409,
                retryable=True,
                headers={"Retry-After": "1"},
            )

        # Lease expired or previous execution rolled back cleanly: reclaim with fresh token.
        new_token = uuid.uuid4()
        while new_token == record.lease_token:
            new_token = uuid.uuid4()

        reclaimed = RequestIdempotency.objects.filter(
            id=record.id,
            lease_token=record.lease_token,
            status__in=[
                IdempotencyStatus.IN_PROGRESS,
                IdempotencyStatus.FAILED_ROLLED_BACK,
            ],
        ).update(
            status=IdempotencyStatus.IN_PROGRESS,
            lease_token=new_token,
            lock_expires_at=lock_expires_at,
            expires_at=expires_at,
            response_status=None,
            response_body=None,
            error_code="",
            updated_at=now,
        )
        if reclaimed != 1:
            raise NextCareApiError(
                code="IDEMPOTENCY_REQUEST_IN_PROGRESS",
                message="Idempotency lease was concurrently acquired by another worker.",
                status_code=409,
                retryable=True,
                headers={"Retry-After": "1"},
            )
        return LeaseAcquisition(
            outcome="acquired",
            lease_id=record.id,
            lease_token=new_token,
        )


def complete_idempotency_lease(
    *,
    lease_id: uuid.UUID,
    lease_token: uuid.UUID,
    response_status: int,
    response_body: Any,
) -> None:
    """Tx 2 completion fence: must run inside the business transaction.atomic() block."""
    redacted_body = redact_response_body(response_body)
    updated = RequestIdempotency.objects.filter(
        id=lease_id,
        status=IdempotencyStatus.IN_PROGRESS,
        lease_token=lease_token,
    ).update(
        status=IdempotencyStatus.COMPLETED,
        response_status=response_status,
        response_body=redacted_body,
        error_code="",
        updated_at=timezone.now(),
    )
    if updated != 1:
        raise IdempotencyLeaseLostError()


def release_failed_idempotency_lease(
    *,
    lease_id: uuid.UUID,
    lease_token: uuid.UUID,
    error_code: str = "EXECUTION_FAILED",
) -> int:
    """Tx 3 fenced cleanup: marks failure only if this worker still holds lease_token."""
    with transaction.atomic():
        return RequestIdempotency.objects.filter(
            id=lease_id,
            status=IdempotencyStatus.IN_PROGRESS,
            lease_token=lease_token,
        ).update(
            status=IdempotencyStatus.FAILED_ROLLED_BACK,
            error_code=(error_code or "EXECUTION_FAILED")[:80],
            updated_at=timezone.now(),
        )


def execute_idempotent_operation(
    *,
    scope: str,
    actor_user,
    raw_idempotency_key: str | None,
    payload: Any,
    work_fn: Callable[[], tuple[int, Any]],
    pre_replay_check: Callable[[], None] | None = None,
    lease_seconds: int | None = None,
    retention_days: int | None = None,
) -> tuple[int, Any, bool]:
    """Execute a write operation under two-phase fenced PostgreSQL idempotency."""
    key = validate_idempotency_key(raw_idempotency_key)
    request_hash = compute_request_sha256(payload)
    lease = acquire_idempotency_lease(
        scope=scope,
        actor_user=actor_user,
        idempotency_key=key,
        request_sha256=request_hash,
        lease_seconds=lease_seconds,
        retention_days=retention_days,
        pre_replay_check=pre_replay_check,
    )
    if lease.outcome == "replay":
        return (lease.cached_status or 200), lease.cached_body, True

    try:
        with transaction.atomic():
            status_code, response_body = work_fn()
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=status_code,
                response_body=response_body,
            )
            return status_code, redact_response_body(response_body), False
    except Exception as exc:
        err_code = getattr(exc, "code", None) or exc.__class__.__name__
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(err_code),
        )
        raise
