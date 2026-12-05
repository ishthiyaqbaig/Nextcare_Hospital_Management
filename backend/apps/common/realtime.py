import logging
import re
import uuid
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

APPROVED_WS_EVENT_TYPES = frozenset(
    {
        "queue.token.created",
        "queue.token.called",
        "queue.token.recalled",
        "queue.token.completed",
        "queue.token.cancelled",
        "appointment.created",
        "appointment.checked_in",
        "appointment.cancelled",
        "patient.registered",
        "billing.charge.created",
        "billing.invoice.created",
        "administration.master.updated",
    }
)

APPROVED_WS_RESOURCE_TYPES = frozenset(
    {
        "QueueToken",
        "Appointment",
        "Patient",
        "BillingChargeRequest",
        "Invoice",
        "Department",
        "ServiceCatalog",
        "Tariff",
        "DocumentNumberSequence",
    }
)

APPROVED_WS_STATUSES = frozenset(
    {
        "waiting",
        "called",
        "in_consultation",
        "completed",
        "cancelled",
        "no_show",
        "pending",
        "invoiced",
        "reversed",
        "on_hold_tariff",
        "draft",
        "final",
        "part_paid",
        "paid",
        "active",
        "inactive",
    }
)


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


def _approved_counters_for_department(department_id: str | None) -> set[str]:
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
    if cfg is None or not isinstance(cfg.config_value, dict):
        return set()

    allowed: set[str] = set()
    hospital_list = cfg.config_value.get("*")
    if isinstance(hospital_list, list):
        allowed.update(item for item in hospital_list if isinstance(item, str))

    if department_id:
        dept = Department.objects.filter(id=department_id, is_active=True).first()
        for key in (department_id, getattr(dept, "code", None)):
            if key and isinstance(cfg.config_value.get(key), list):
                allowed.update(
                    item for item in cfg.config_value[key] if isinstance(item, str)
                )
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
    if (
        not isinstance(resource_type, str)
        or len(resource_type) > 80
        or resource_type not in APPROVED_WS_RESOURCE_TYPES
    ):
        raise RealtimePayloadError("UNAPPROVED_RESOURCE_TYPE")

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
        if status_val is not None and (
            not isinstance(status_val, str)
            or len(status_val) > 40
            or status_val not in APPROVED_WS_STATUSES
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
            approved_counters = _approved_counters_for_department(dept_id)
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
