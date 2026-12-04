import uuid
from dataclasses import dataclass
from importlib import import_module
from typing import Any, Protocol

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import HospitalProfile, SystemConfiguration
from apps.audit.models import AuditEvent, AuditOutcome
from apps.integration.models import IntegrationOutbox


class SharedDependencyPendingError(Exception):
    """Raised when an A-CP01 shared platform service is not yet merged/available."""

    def __init__(self, dependency: str, detail: str):
        self.dependency = dependency
        self.detail = detail
        super().__init__(f"{dependency}: {detail}")


class IdempotencyHeaderError(Exception):
    """Raised on missing or malformed mandatory Idempotency-Key header (`G2-F03`)."""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class IdempotencyConflictError(Exception):
    """Raised on 409 idempotency payload conflict or active in-progress lease."""

    def __init__(self, code: str, message: str, *, retryable: bool = False):
        self.code = code
        self.message = message
        self.retryable = retryable
        super().__init__(message)


@dataclass(frozen=True)
class IdempotencyClaim:
    record_id: str | None
    lease_token: str | None
    replayed: bool
    response_status: int | None = None
    response_body: dict[str, Any] | None = None


class UhidAllocator(Protocol):
    def allocate_uhid(self, *, hospital: HospitalProfile) -> str: ...


class IdempotencyCoordinator(Protocol):
    def acquire_or_replay(
        self,
        *,
        scope: str,
        actor_user_id,
        idempotency_key: str,
        request_sha256: str,
    ) -> IdempotencyClaim: ...

    def complete_in_tx(
        self,
        *,
        claim: IdempotencyClaim,
        response_status: int,
        response_body: dict[str, Any],
    ) -> None: ...

    def release_on_failure(self, *, claim: IdempotencyClaim) -> None: ...


def validate_idempotency_key_header(raw_header: str | None) -> str:
    """Validate mandatory Idempotency-Key header (`1..120` printable ASCII, no whitespace)."""
    if raw_header is None:
        raise IdempotencyHeaderError(
            "IDEMPOTENCY_KEY_REQUIRED",
            "The Idempotency-Key header is required for patient registration.",
        )
    key = raw_header.strip()
    if (
        not key
        or len(key) > 120
        or any(ord(ch) <= 0x20 or ord(ch) >= 0x7F for ch in key)
    ):
        raise IdempotencyHeaderError(
            "IDEMPOTENCY_KEY_INVALID",
            "Idempotency-Key must be 1 to 120 printable ASCII characters without spaces or control chars.",
        )
    return key


def _resolve_optional_attr(module_path: str, attr_name: str):
    try:
        mod = import_module(module_path)
    except ModuleNotFoundError:
        return None
    return getattr(mod, attr_name, None)


def shared_dependency_status() -> dict[str, bool]:
    """Report availability of Developer A P01-A-CP01 shared runtime interfaces."""
    return {
        "administration_next_sequence": _resolve_optional_attr(
            "apps.administration.services", "next_sequence"
        )
        is not None,
        "common_request_idempotency": _resolve_optional_attr(
            "apps.common.idempotency", "acquire_idempotency_lease"
        )
        is not None
        or _resolve_optional_attr("apps.common.models", "RequestIdempotency") is not None,
        "iam_portal_permission": _resolve_optional_attr(
            "apps.iam.permissions", "PortalPermission"
        )
        is not None,
    }


class SharedAdminUhidAllocator:
    """Consumes Developer A's shared FR-ADM `next_sequence("UHID")` service."""

    def allocate_uhid(self, *, hospital: HospitalProfile) -> str:
        next_sequence = _resolve_optional_attr(
            "apps.administration.services", "next_sequence"
        )
        if next_sequence is None:
            raise SharedDependencyPendingError(
                "FR-ADM.next_sequence",
                "Shared UHID sequence service (P01-A-CP01) is not yet available on this branch.",
            )
        return next_sequence("UHID")


class SharedRequestIdempotencyCoordinator:
    """Consumes Developer A's shared `common.RequestIdempotency` lease service."""

    def _service(self):
        return _resolve_optional_attr("apps.common.idempotency", "RequestIdempotencyService")

    def acquire_or_replay(
        self,
        *,
        scope: str,
        actor_user_id,
        idempotency_key: str,
        request_sha256: str,
    ) -> IdempotencyClaim:
        service = self._service()
        if service is None:
            raise SharedDependencyPendingError(
                "common.RequestIdempotency",
                "Shared RequestIdempotency service (P01-A-CP01) is not yet available on this branch.",
            )
        return service.acquire_or_replay(
            scope=scope,
            actor_user_id=actor_user_id,
            idempotency_key=idempotency_key,
            request_sha256=request_sha256,
        )

    def complete_in_tx(
        self,
        *,
        claim: IdempotencyClaim,
        response_status: int,
        response_body: dict[str, Any],
    ) -> None:
        service = self._service()
        if service is None:
            raise SharedDependencyPendingError(
                "common.RequestIdempotency",
                "Shared RequestIdempotency service (P01-A-CP01) is not yet available on this branch.",
            )
        service.complete_in_tx(
            claim=claim,
            response_status=response_status,
            response_body=response_body,
        )

    def release_on_failure(self, *, claim: IdempotencyClaim) -> None:
        service = self._service()
        if service is not None:
            service.release_on_failure(claim=claim)


def _client_ip(request) -> str | None:
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_patient_audit(
    request,
    *,
    actor_user=None,
    actor_role_code: str = "",
    action: str,
    resource_type: str,
    resource_id=None,
    patient_id=None,
    outcome: str = AuditOutcome.SUCCESS,
    reason: str = "",
    before_snapshot=None,
    after_snapshot=None,
    correlation_id=None,
) -> AuditEvent:
    """Append an immutable FR-PAT audit event using shared `audit.AuditEvent`."""
    request_id = getattr(request, "request_id", None) if request is not None else None
    return AuditEvent.objects.create(
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        action=action,
        module_code="FR-PAT",
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        outcome=outcome,
        reason=reason,
        ip_address=_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:500] if request else ""),
        request_id=request_id,
        correlation_id=correlation_id or request_id,
        before_snapshot=before_snapshot,
        after_snapshot=after_snapshot,
    )


def maybe_enqueue_registration_fee_outbox(
    *,
    patient,
    actor_user_id,
    correlation_id,
    occurred_at,
) -> IntegrationOutbox | None:
    """Emit optional INT-01 `billing.charge_requested.v1` inside caller tx ONLY if enabled."""
    now = timezone.now()
    cfg = (
        SystemConfiguration.objects.filter(
            config_key="billing.registration_fee_enabled",
            is_active=True,
            effective_from__lte=now,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=now))
        .order_by("-effective_from")
        .first()
    )
    if cfg is None or not isinstance(cfg.config_value, dict):
        return None
    if not bool(cfg.config_value.get("enabled", False)):
        return None

    service_code = str(cfg.config_value.get("service_code") or "REG-OPD-CARD").strip()[:60]
    event_id = uuid.uuid4()
    corr_uuid = correlation_id or uuid.uuid4()
    payload = {
        "event_id": str(event_id),
        "source_module": "FR-PAT",
        "source_record_id": str(patient.id),
        "charge_key": "reg-card",
        "patient_id": str(patient.id),
        "encounter_id": None,
        "admission_id": None,
        "service_code": service_code,
        "description": "Patient registration card fee",
        "quantity": "1.000",
        "unit_price": None,
        "discount_amount": "0.00",
        "tax_code": None,
        "performed_at": occurred_at.isoformat(),
        "ordered_by_user_id": str(actor_user_id),
        "approved_by_user_id": None,
        "idempotency_key": f"pat-reg-{patient.id}",
        "correlation_id": str(corr_uuid),
    }
    outbox = IntegrationOutbox.objects.create(
        event_id=event_id,
        event_type="billing.charge_requested.v1",
        schema_version=1,
        aggregate_type="Patient",
        aggregate_id=patient.id,
        payload=payload,
        occurred_at=occurred_at,
        available_at=occurred_at,
        correlation_id=corr_uuid,
    )

    dispatcher = _resolve_optional_attr("apps.integration.services", "schedule_outbox_dispatch")
    if dispatcher is not None:
        transaction.on_commit(lambda outbox_id=outbox.id: dispatcher(outbox_id))
    return outbox
