import logging
import re
import uuid
from collections.abc import Callable, Iterable
from typing import Any

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.administration.models import Department, SystemConfiguration

logger = logging.getLogger("nextcare.realtime")

DISPLAY_TOKEN_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]*$")
COUNTER_LABEL_RE = re.compile(r"^\S.*\S$|^\S$")

ALLOWED_ENVELOPE_KEYS = frozenset(
    {
        "event_id",
        "event_type",
        "schema_version",
        "resource_type",
        "resource_id",
        "version",
        "occurred_at",
        "correlation_id",
        "department_id",
        "display_token",
        "status",
        "counter_label",
    }
)

REQUIRED_ENVELOPE_KEYS = frozenset(
    {
        "event_id",
        "event_type",
        "schema_version",
        "resource_type",
        "resource_id",
        "version",
        "occurred_at",
        "correlation_id",
    }
)

# Canonical resource_type normalization supporting contract sample snake_case
# (sprint1_admin_billing_contracts.md §5.2: "queue_token") and domain model names.
CANONICAL_RESOURCE_TYPES: dict[str, str] = {
    "queue_token": "queue_token",
    "QueueToken": "queue_token",
    "appointment": "appointment",
    "Appointment": "appointment",
    "billing_charge_request": "billing_charge_request",
    "BillingChargeRequest": "billing_charge_request",
    "invoice": "invoice",
    "Invoice": "invoice",
    "payment": "payment",
    "Payment": "payment",
    "department": "department",
    "Department": "department",
    "service_catalog": "service_catalog",
    "ServiceCatalog": "service_catalog",
    "tariff": "tariff",
    "Tariff": "tariff",
    "document_sequence": "document_sequence",
    "DocumentNumberSequence": "document_sequence",
}

# Contracted WebSocket event types mapped to their allowed canonical resource_type(s)
# per contracts/openapi/sprint1_reception_contracts.md §§2-4.1 and
# docs/specifications/02_api_and_socket_specs.md §29.1 & §29.6.
APPROVED_RESOURCE_BY_EVENT_TYPE: dict[str, frozenset[str]] = {
    "queue.token.created": frozenset({"queue_token"}),
    "queue.token.called": frozenset({"queue_token"}),
    "queue.token.recalled": frozenset({"queue_token"}),
    "queue.token.started": frozenset({"queue_token"}),
    "queue.token.completed": frozenset({"queue_token"}),
    "queue.token.skipped": frozenset({"queue_token"}),
    "appointment.status_changed": frozenset({"appointment"}),
    "billing.charge.accepted": frozenset({"billing_charge_request"}),
    "billing.charge.reconciliation_required": frozenset({"billing_charge_request"}),
    "billing.invoice.finalized": frozenset({"invoice"}),
    "payment.recorded": frozenset({"payment"}),
    "administration.master.updated": frozenset(
        {"department", "service_catalog", "tariff", "document_sequence"}
    ),
}

APPROVED_WS_EVENT_TYPES = frozenset(APPROVED_RESOURCE_BY_EVENT_TYPE.keys())

# Per-resource-type persistent statuses verified from contracts:
# - FR-QUE (sprint1_reception_contracts.md §§3, 4): waiting, called, recalled,
#   in_service, skipped, completed, cancelled ("recalled" is an explicit state).
# - FR-APT (sprint1_reception_contracts.md §2): requested, confirmed, checked_in,
#   waiting, in_consultation, completed, cancelled, no_show.
# - FR-BIL (sprint1_admin_billing_contracts.md §4): charges & invoices.
APPROVED_STATUSES_BY_RESOURCE_TYPE: dict[str, frozenset[str]] = {
    "queue_token": frozenset(
        {
            "waiting",
            "called",
            "recalled",
            "in_service",
            "skipped",
            "completed",
            "cancelled",
        }
    ),
    "appointment": frozenset(
        {
            "requested",
            "confirmed",
            "checked_in",
            "waiting",
            "in_consultation",
            "completed",
            "cancelled",
            "no_show",
        }
    ),
    "billing_charge_request": frozenset(
        {"pending", "invoiced", "reversed", "on_hold_tariff"}
    ),
    "invoice": frozenset(
        {"draft", "final", "part_paid", "paid", "cancelled", "adjusted"}
    ),
    "payment": frozenset({"pending", "completed", "reversed", "refunded", "failed"}),
    "department": frozenset({"active", "inactive"}),
    "service_catalog": frozenset({"active", "inactive"}),
    "tariff": frozenset({"active", "inactive"}),
    "document_sequence": frozenset({"active", "inactive"}),
}

CounterAllowlistResolver = Callable[[str | None], Iterable[str]]
_EXTRA_COUNTER_RESOLVERS: list[CounterAllowlistResolver] = []


def register_counter_allowlist_resolver(resolver: CounterAllowlistResolver) -> None:
    """Register an authoritative clinical room/counter resolver (e.g. DoctorProfile)."""
    if resolver not in _EXTRA_COUNTER_RESOLVERS:
        _EXTRA_COUNTER_RESOLVERS.append(resolver)


def clear_counter_allowlist_resolvers() -> None:
    """Clear dynamically registered counter resolvers (intended for isolated tests)."""
    _EXTRA_COUNTER_RESOLVERS.clear()


class RealtimePayloadError(Exception):
    """Raised when an internal WS payload fails contract or privacy validation."""

    def __init__(self, reason_code: str):
        self.reason_code = reason_code
        super().__init__(reason_code)


def _require_uuid_str(value: Any, *, reason_code: str) -> str:
    if not isinstance(value, str):
        raise RealtimePayloadError(reason_code)
    try:
        return str(uuid.UUID(value))
    except (TypeError, ValueError) as exc:
        raise RealtimePayloadError(reason_code) from exc


def _require_positive_int(value: Any, *, reason_code: str) -> int:
    if type(value) is not int or value < 1:
        raise RealtimePayloadError(reason_code)
    return value


def get_approved_counters_for_department(department_id: str | None) -> set[str]:
    """Resolve department-scoped approved counter/room labels fail-closed.

    Reads SystemConfiguration("queue.approved_counters") first and merges any
    authoritative clinical resolvers registered by domain modules (e.g.,
    Developer B's DoctorProfile.consultation_room_label in P01-B-CP03/05).
    """
    allowed: set[str] = set()
    now = timezone.now()
    cfg = (
        SystemConfiguration.objects.filter(
            config_key="queue.approved_counters",
            is_active=True,
            effective_from__lte=now,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=now))
        .order_by("-effective_from")
        .first()
    )
    if cfg is not None and isinstance(cfg.config_value, dict):
        hospital_list = cfg.config_value.get("*")
        if isinstance(hospital_list, list):
            allowed.update(
                item for item in hospital_list if isinstance(item, str) and item.strip()
            )
        if department_id:
            dept = Department.objects.filter(id=department_id, is_active=True).first()
            for key in (department_id, getattr(dept, "code", None)):
                if key and isinstance(cfg.config_value.get(key), list):
                    allowed.update(
                        item
                        for item in cfg.config_value[key]
                        if isinstance(item, str) and item.strip()
                    )

    for resolver in _EXTRA_COUNTER_RESOLVERS:
        for label in resolver(department_id) or ():
            if isinstance(label, str) and label.strip():
                allowed.add(label)

    return allowed


def validate_realtime_envelope(raw_payload: Any) -> dict[str, Any]:
    """Validate an event strictly against contracts/events/realtime.envelope.v1.schema.json."""
    if not isinstance(raw_payload, dict):
        raise RealtimePayloadError("ENVELOPE_NOT_OBJECT")

    keys = set(raw_payload.keys())
    if keys - ALLOWED_ENVELOPE_KEYS:
        raise RealtimePayloadError("UNSUPPORTED_ENVELOPE_FIELDS")
    if not REQUIRED_ENVELOPE_KEYS.issubset(keys):
        raise RealtimePayloadError("MISSING_REQUIRED_FIELDS")

    event_id = _require_uuid_str(
        raw_payload["event_id"], reason_code="INVALID_EVENT_ID"
    )
    resource_id = _require_uuid_str(
        raw_payload["resource_id"], reason_code="INVALID_RESOURCE_ID"
    )
    correlation_id = _require_uuid_str(
        raw_payload["correlation_id"], reason_code="INVALID_CORRELATION_ID"
    )
    schema_version = _require_positive_int(
        raw_payload["schema_version"], reason_code="INVALID_SCHEMA_VERSION"
    )
    version = _require_positive_int(
        raw_payload["version"], reason_code="INVALID_VERSION"
    )

    event_type = raw_payload["event_type"]
    if (
        not isinstance(event_type, str)
        or len(event_type) > 120
        or event_type not in APPROVED_WS_EVENT_TYPES
    ):
        raise RealtimePayloadError("UNAPPROVED_EVENT_TYPE")

    resource_type = raw_payload["resource_type"]
    if not isinstance(resource_type, str) or len(resource_type) > 80:
        raise RealtimePayloadError("UNAPPROVED_RESOURCE_TYPE")
    canonical_resource = CANONICAL_RESOURCE_TYPES.get(resource_type)
    if canonical_resource is None:
        raise RealtimePayloadError("UNAPPROVED_RESOURCE_TYPE")
    if canonical_resource not in APPROVED_RESOURCE_BY_EVENT_TYPE[event_type]:
        raise RealtimePayloadError("RESOURCE_EVENT_MISMATCH")

    occurred_at = raw_payload["occurred_at"]
    if not isinstance(occurred_at, str):
        raise RealtimePayloadError("INVALID_OCCURRED_AT")
    parsed_dt = parse_datetime(occurred_at)
    if parsed_dt is None or timezone.is_naive(parsed_dt):
        raise RealtimePayloadError("INVALID_OCCURRED_AT")

    validated: dict[str, Any] = {
        "event_id": event_id,
        "event_type": event_type,
        "schema_version": schema_version,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "version": version,
        "occurred_at": occurred_at,
        "correlation_id": correlation_id,
    }

    dept_id = None
    if "department_id" in raw_payload:
        raw_dept = raw_payload["department_id"]
        if raw_dept is not None:
            dept_id = _require_uuid_str(raw_dept, reason_code="INVALID_DEPARTMENT_ID")
            if not Department.objects.filter(id=dept_id, is_active=True).exists():
                raise RealtimePayloadError("UNKNOWN_DEPARTMENT_ID")
        validated["department_id"] = dept_id

    if "display_token" in raw_payload:
        token = raw_payload["display_token"]
        if token is not None and (
            not isinstance(token, str)
            or not (1 <= len(token) <= 40)
            or not DISPLAY_TOKEN_RE.fullmatch(token)
            or not any(ch.isdigit() for ch in token)
        ):
            raise RealtimePayloadError("INVALID_DISPLAY_TOKEN")
        validated["display_token"] = token

    if "status" in raw_payload:
        status_val = raw_payload["status"]
        allowed_statuses = APPROVED_STATUSES_BY_RESOURCE_TYPE[canonical_resource]
        if status_val is not None and (
            not isinstance(status_val, str)
            or len(status_val) > 40
            or status_val not in allowed_statuses
        ):
            raise RealtimePayloadError("UNAPPROVED_STATUS")
        validated["status"] = status_val

    if "counter_label" in raw_payload:
        counter = raw_payload["counter_label"]
        if counter is not None:
            if (
                not isinstance(counter, str)
                or not (1 <= len(counter) <= 40)
                or not COUNTER_LABEL_RE.fullmatch(counter)
            ):
                raise RealtimePayloadError("UNAPPROVED_COUNTER_LABEL")
            approved_counters = get_approved_counters_for_department(dept_id)
            if counter not in approved_counters:
                raise RealtimePayloadError("UNAPPROVED_COUNTER_LABEL")
        validated["counter_label"] = counter

    return validated


@database_sync_to_async
def validate_realtime_envelope_async(raw_payload: Any) -> dict[str, Any]:
    return validate_realtime_envelope(raw_payload)


def emit_workspace_event(group_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate envelope against realtime.envelope.v1 before emitting to Channels."""
    validated = validate_realtime_envelope(payload)
    channel_layer = get_channel_layer()
    if channel_layer is not None:
        async_to_sync(channel_layer.group_send)(
            group_name,
            {"type": "workspace_event", "payload": validated},
        )
    return validated
