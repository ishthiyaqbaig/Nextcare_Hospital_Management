import logging
import re
import unicodedata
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
MAX_COUNTER_LABEL_LENGTH = 40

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
    "refund": "refund",
    "Refund": "refund",
    "department": "department",
    "Department": "department",
    "service_catalog": "service_catalog",
    "ServiceCatalog": "service_catalog",
    "tariff": "tariff",
    "Tariff": "tariff",
    "document_sequence": "document_sequence",
    "DocumentNumberSequence": "document_sequence",
    "nursing_assessment": "nursing_assessment",
    "NursingAssessment": "nursing_assessment",
    "prescription": "prescription",
    "Prescription": "prescription",
    "medicine": "medicine",
    "Medicine": "medicine",
    "notification": "notification",
    "Notification": "notification",
    "patient_allergy": "patient_allergy",
    "PatientAllergy": "patient_allergy",
    "clinical_diagnosis": "clinical_diagnosis",
    "ClinicalDiagnosis": "clinical_diagnosis",
    "clinical_note": "clinical_note",
    "ClinicalNote": "clinical_note",
    "bed": "bed",
    "Bed": "bed",
    "bed_allocation": "bed_allocation",
    "BedAllocation": "bed_allocation",
    "ipd_admission": "ipd_admission",
    "Admission": "ipd_admission",
    "nursing_care_plan": "nursing_care_plan",
    "mar_entry": "mar_entry",
    "shift_handover": "shift_handover",
    "senior_nursing_approval": "senior_nursing_approval",
    "emergency_visit": "emergency_visit",
    "EmergencyVisit": "emergency_visit",
    "emergency_triage": "emergency_triage",
    "EmergencyTriage": "emergency_triage",
    "emergency_stat_order": "emergency_stat_order",
    "EmergencyStatOrder": "emergency_stat_order",
    "ot_room": "ot_room",
    "OtRoom": "ot_room",
    "ot_surgery": "ot_surgery",
    "OtSurgery": "ot_surgery",
    "ot_safety_checklist": "ot_safety_checklist",
    "OtSafetyChecklist": "ot_safety_checklist",
    "icu_stay": "icu_stay",
    "IcuStay": "icu_stay",
    "icu_flowsheet": "icu_flowsheet",
    "IcuFlowsheetEntry": "icu_flowsheet",
    "icu_escalation": "icu_escalation",
    "IcuEscalationEvent": "icu_escalation",
    "maternity_episode": "maternity_episode",
    "MaternityEpisode": "maternity_episode",
    "maternity_labour": "maternity_labour",
    "LabourDeliveryRecord": "maternity_labour",
    "newborn_record": "newborn_record",
    "NewbornRecord": "newborn_record",
    "maternity_postnatal": "maternity_postnatal",
    "MaternityPostnatalCheck": "maternity_postnatal",
    "mrd_record": "mrd_record",
    "MedicalRecordIndex": "mrd_record",
    "mrd_record_request": "mrd_record_request",
    "MrdRecordRequest": "mrd_record_request",
    "mrd_mortuary_clearance": "mrd_mortuary_clearance",
    "MrdMortuaryClearance": "mrd_mortuary_clearance",
    "rural_camp": "rural_camp",
    "HealthCamp": "rural_camp",
    "rural_referral": "rural_referral",
    "RuralReferralTrack": "rural_referral",
    "rural_sync_batch": "rural_sync_batch",
    "DowntimeSyncBatch": "rural_sync_batch",
    "telemedicine_consultation": "telemedicine_consultation",
    "TelemedicineConsultation": "telemedicine_consultation",
    "insurance_preauth": "insurance_preauth",
    "InsurancePreAuthorization": "insurance_preauth",
    "insurance_claim": "insurance_claim",
    "InsuranceClaim": "insurance_claim",
    "insurance_settlement": "insurance_settlement",
    "InsuranceSettlement": "insurance_settlement",
    "gov_authorization": "gov_authorization",
    "GovSchemeAuthorization": "gov_authorization",
    "gov_claim": "gov_claim",
    "GovSchemeClaim": "gov_claim",
    "gov_settlement": "gov_settlement",
    "GovSchemeSettlement": "gov_settlement",
    "com_dispatch": "com_dispatch",
    "CommunicationDispatch": "com_dispatch",
    "com_announcement": "com_announcement",
    "HospitalAnnouncement": "com_announcement",
    "qlt_grievance": "qlt_grievance",
    "QualityGrievance": "qlt_grievance",
    "inventory_item": "inventory_item",
    "InventoryItem": "inventory_item",
    "stock_batch": "stock_batch",
    "StockBatch": "stock_batch",
    "stock_movement": "stock_movement",
    "StockMovement": "stock_movement",
    "stock_reservation": "stock_reservation",
    "StockReservation": "stock_reservation",
    "stock_transfer": "stock_transfer",
    "StockTransfer": "stock_transfer",
    "inventory_adjustment": "inventory_adjustment",
    "StockAdjustmentRequest": "inventory_adjustment",
    "qlt_incident": "qlt_incident",
    "QualityIncident": "qlt_incident",
    "qlt_infection_record": "qlt_infection_record",
    "InfectionControlRecord": "qlt_infection_record",
    "qlt_capa": "qlt_capa",
    "QualityCapaAction": "qlt_capa",
    "qlt_audit_run": "qlt_audit_run",
    "QualityAuditRun": "qlt_audit_run",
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
    "queue.token.cancelled": frozenset({"queue_token"}),
    "queue.token.priority_updated": frozenset({"queue_token"}),
    "appointment.status_changed": frozenset({"appointment"}),
    "billing.charge.accepted": frozenset({"billing_charge_request"}),
    "billing.charge.reconciliation_required": frozenset({"billing_charge_request"}),
    "billing.invoice.finalized": frozenset({"invoice"}),
    "billing.invoice.cancelled": frozenset({"invoice"}),
    "payment.recorded": frozenset({"payment"}),
    "refund.status_changed": frozenset({"refund"}),
    "administration.master.updated": frozenset(
        {"department", "service_catalog", "tariff", "document_sequence"}
    ),
    "nursing.assessment.updated": frozenset({"nursing_assessment"}),
    "nursing.assessment.completed": frozenset({"nursing_assessment"}),
    "prescription.created": frozenset({"prescription"}),
    "prescription.updated": frozenset({"prescription"}),
    "prescription.finalized": frozenset({"prescription"}),
    "prescription.cancelled": frozenset({"prescription"}),
    "notification.created": frozenset({"notification"}),
    "emr.allergy.recorded": frozenset({"patient_allergy"}),
    "emr.diagnosis.recorded": frozenset({"clinical_diagnosis"}),
    "emr.clinical_note.recorded": frozenset({"clinical_note"}),
    "emr.clinical_note.finalized": frozenset({"clinical_note"}),
    "emr.clinical_note.amended": frozenset({"clinical_note"}),
    "bed.status_changed": frozenset({"bed"}),
    "bed.allocation_changed": frozenset({"bed_allocation"}),
    "ipd.admission_changed": frozenset({"ipd_admission"}),
    "nursing.care_plan.updated": frozenset({"nursing_care_plan"}),
    "nursing.mar.updated": frozenset({"mar_entry"}),
    "nursing.handover.updated": frozenset({"shift_handover"}),
    "nursing.senior_approval.updated": frozenset({"senior_nursing_approval"}),
    "er.visit.updated": frozenset({"emergency_visit"}),
    "er.triage.recorded": frozenset({"emergency_triage"}),
    "er.stat_order.updated": frozenset({"emergency_stat_order"}),
    "ot.room.updated": frozenset({"ot_room"}),
    "ot.surgery.updated": frozenset({"ot_surgery"}),
    "ot.checklist.updated": frozenset({"ot_safety_checklist"}),
    "icu.stay.updated": frozenset({"icu_stay"}),
    "icu.flowsheet.recorded": frozenset({"icu_flowsheet"}),
    "icu.escalation.updated": frozenset({"icu_escalation"}),
    "maternity.episode.updated": frozenset({"maternity_episode"}),
    "maternity.labour.updated": frozenset({"maternity_labour"}),
    "maternity.newborn.updated": frozenset({"newborn_record"}),
    "maternity.postnatal.updated": frozenset({"maternity_postnatal"}),
    "mrd.record.updated": frozenset({"mrd_record"}),
    "mrd.request.updated": frozenset({"mrd_record_request"}),
    "mrd.mortuary_clearance.updated": frozenset({"mrd_mortuary_clearance"}),
    "rur.camp.updated": frozenset({"rural_camp"}),
    "rur.referral.updated": frozenset({"rural_referral"}),
    "rur.sync_batch.updated": frozenset({"rural_sync_batch"}),
    "tel.consultation.updated": frozenset({"telemedicine_consultation"}),
    "tel.session.updated": frozenset({"telemedicine_consultation"}),
    "ins.preauth.updated": frozenset({"insurance_preauth"}),
    "ins.claim.updated": frozenset({"insurance_claim"}),
    "ins.settlement.recorded": frozenset({"insurance_settlement"}),
    "gov.authorization.updated": frozenset({"gov_authorization"}),
    "gov.claim.updated": frozenset({"gov_claim"}),
    "gov.settlement.recorded": frozenset({"gov_settlement"}),
    "com.dispatch.updated": frozenset({"com_dispatch"}),
    "com.announcement.published": frozenset({"com_announcement"}),
    "qlt.grievance.updated": frozenset({"qlt_grievance"}),
    "qlt.incident.updated": frozenset({"qlt_incident"}),
    "qlt.infection.updated": frozenset({"qlt_infection_record"}),
    "qlt.capa.updated": frozenset({"qlt_capa"}),
    "qlt.audit_run.updated": frozenset({"qlt_audit_run"}),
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
    "refund": frozenset({"requested", "approved", "rejected", "completed"}),
    "department": frozenset({"active", "inactive"}),
    "service_catalog": frozenset({"active", "inactive"}),
    "tariff": frozenset({"active", "inactive"}),
    "document_sequence": frozenset({"active", "inactive"}),
    "nursing_assessment": frozenset({"draft", "completed"}),
    "prescription": frozenset({"draft", "finalized", "cancelled"}),
    "medicine": frozenset({"active", "inactive"}),
    "notification": frozenset({"unread", "read"}),
    "patient_allergy": frozenset({"active", "inactive", "unverified"}),
    "clinical_diagnosis": frozenset({"active", "resolved", "cancelled"}),
    "clinical_note": frozenset({"draft", "final", "amended", "superseded"}),
    "bed": frozenset(
        {
            "available",
            "reserved",
            "occupied",
            "cleaning_required",
            "cleaning_in_progress",
            "isolation_blocked",
            "out_of_service",
        }
    ),
    "bed_allocation": frozenset(
        {"reserved", "active", "transferred_out", "released", "cancelled"}
    ),
    "ipd_admission": frozenset(
        {"admitted", "transfer_pending", "discharge_initiated", "discharged", "cancelled"}
    ),
    "nursing_care_plan": frozenset({"active", "under_review", "completed", "discontinued"}),
    "mar_entry": frozenset(
        {"scheduled", "administered", "missed", "refused", "held", "exception_pending"}
    ),
    "shift_handover": frozenset(
        {"draft", "submitted", "acknowledged", "senior_approved", "rejected"}
    ),
    "senior_nursing_approval": frozenset({"pending", "approved", "rejected", "cancelled"}),
    "emergency_visit": frozenset(
        {
            "registered",
            "triaged",
            "in_treatment",
            "under_observation",
            "admitted_to_ipd",
            "referred_out",
            "discharged",
            "lama",
            "expired",
            "absconded",
        }
    ),
    "emergency_triage": frozenset({"red", "orange", "yellow", "green", "black"}),
    "emergency_stat_order": frozenset({"ordered", "in_progress", "completed", "cancelled"}),
    "ot_room": frozenset({"available", "in_use", "cleaning_required", "out_of_service"}),
    "ot_surgery": frozenset(
        {
            "scheduled",
            "preop_ready",
            "in_theatre",
            "recovery",
            "completed",
            "postponed",
            "cancelled",
        }
    ),
    "ot_safety_checklist": frozenset({"sign_in", "time_out", "sign_out"}),
    "icu_stay": frozenset(
        {
            "admitted",
            "stabilized",
            "step_down_planned",
            "transferred_to_ward",
            "discharged",
            "referred_out",
            "lama",
            "expired",
        }
    ),
    "icu_flowsheet": frozenset({"recorded", "alert_raised"}),
    "icu_escalation": frozenset({"open", "acknowledged", "resolved"}),
    "maternity_episode": frozenset(
        {
            "antenatal_admitted",
            "in_labour",
            "delivered_postnatal",
            "discharged",
            "referred_out",
            "cancelled",
        }
    ),
    "maternity_labour": frozenset({"in_labour", "delivered"}),
    "newborn_record": frozenset(
        {
            "rooming_in_stable",
            "observation_nursery",
            "nicu_admitted",
            "discharged",
            "referred_out",
            "expired",
        }
    ),
    "maternity_postnatal": frozenset({"recorded", "escalated"}),
    "mrd_record": frozenset(
        {
            "active_incomplete",
            "pending_verification",
            "verified_complete",
            "released",
            "archived",
            "retention_hold",
        }
    ),
    "mrd_record_request": frozenset(
        {"submitted", "approved", "rejected", "released", "cancelled"}
    ),
    "mrd_mortuary_clearance": frozenset(
        {"pending_review", "blocked", "cleared", "revoked"}
    ),
    "rural_camp": frozenset({"planned", "active", "completed", "cancelled"}),
    "rural_referral": frozenset(
        {
            "pending_arrival",
            "arrived_checked_in",
            "completed",
            "lost_to_followup",
            "cancelled",
        }
    ),
    "rural_sync_batch": frozenset(
        {"received", "reconciled", "partial_conflicts", "failed"}
    ),
    "telemedicine_consultation": frozenset(
        {
            "requested",
            "confirmed",
            "ready",
            "in_session",
            "completed",
            "cancelled",
            "no_show",
            "failed",
        }
    ),
    "insurance_preauth": frozenset(
        {
            "draft",
            "submitted",
            "query_raised",
            "approved",
            "partially_approved",
            "rejected",
            "cancelled",
        }
    ),
    "insurance_claim": frozenset(
        {
            "draft",
            "submitted",
            "under_review",
            "query_raised",
            "approved",
            "rejected",
            "resubmitted",
            "settled",
        }
    ),
    "insurance_settlement": frozenset(
        {"pending_fr_fin_posting", "posted"}
    ),
    "gov_authorization": frozenset(
        {
            "draft",
            "submitted",
            "query_raised",
            "approved",
            "partially_approved",
            "rejected",
            "cancelled",
        }
    ),
    "gov_claim": frozenset(
        {
            "draft",
            "submitted",
            "under_review",
            "query_raised",
            "approved",
            "rejected",
            "resubmitted",
            "settled",
        }
    ),
    "gov_settlement": frozenset(
        {"pending_fr_fin_posting", "posted"}
    ),
    "com_dispatch": frozenset(
        {
            "pending",
            "delivered",
            "failed",
            "suppressed_by_preference",
            "blocked_provider_unavailable",
            "blocked_phi_guard",
        }
    ),
    "com_announcement": frozenset({"published"}),
    "qlt_grievance": frozenset(
        {"registered", "assigned", "under_review", "resolved", "closed"}
    ),
    "qlt_incident": frozenset(
        {
            "reported",
            "assigned",
            "under_investigation",
            "investigation_reviewed",
            "capa_pending",
            "closed",
        }
    ),
    "qlt_infection_record": frozenset(
        {"detected", "under_surveillance", "contained", "closed"}
    ),
    "qlt_capa": frozenset(
        {"open", "in_progress", "implemented", "verified", "cancelled"}
    ),
    "qlt_audit_run": frozenset({"completed", "capa_required"}),
}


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


def is_valid_counter_label(value: Any) -> bool:
    """Validate counter label format cleanly for both configured and incoming labels.

    Permits printable Unicode letters/digits/symbols and internal ASCII spaces up
    to 40 chars while rejecting non-strings, empty values, leading/trailing spaces,
    tabs/newlines/null bytes, and non-printable/control characters without coercing.
    """
    if not isinstance(value, str):
        return False
    if not (1 <= len(value) <= MAX_COUNTER_LABEL_LENGTH):
        return False
    if value != value.strip():
        return False
    for ch in value:
        if ch.isspace() and ch != " ":
            return False
        category = unicodedata.category(ch)
        if category.startswith("C") or category in {"Zl", "Zp"} or not ch.isprintable():
            return False
    return True


def get_approved_counters_for_department(department_id: str | None) -> set[str]:
    """Resolve approved counter/room labels strictly for one active department.

    Note: Wildcard '*' and fallback global defaults are prohibited (DEF-05A-04).
    Future clinical DoctorProfile.consultation_room_label integration will be
    added directly when clinical models land in P01-B-CP03/P01-B-CP05.
    """
    if not isinstance(department_id, str) or not department_id:
        return set()
    try:
        dept_uuid = uuid.UUID(department_id)
    except (TypeError, ValueError):
        return set()

    dept = Department.objects.filter(id=dept_uuid, is_active=True).first()
    if dept is None:
        return set()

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
    for lookup_key in (str(dept.id), dept.code):
        if not lookup_key:
            continue
        container = cfg.config_value.get(lookup_key)
        # Reject bare str, bytes, dict, scalars; accept explicit collections only.
        if isinstance(container, (list, tuple, set)):
            for item in container:
                if is_valid_counter_label(item):
                    allowed.add(item)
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
            if dept_id is None:
                raise RealtimePayloadError("UNAPPROVED_COUNTER_LABEL")
            if not is_valid_counter_label(counter):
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
