"""Typed cross-module FR-ICU contracts for IPD, Nursing, EMR, ER, OT, and Facilities."""

import uuid
from typing import Any

from .models import ACTIVE_ICU_STAY_STATUSES, IcuEscalationStatus, IcuStay


def get_active_icu_stay_for_admission(*, admission_id: uuid.UUID) -> IcuStay | None:
    """Read-only active ICU stay lookup anchored to an IPD Admission."""
    return (
        IcuStay.objects.select_related(
            "admission",
            "patient",
            "encounter",
            "department",
            "current_bed",
            "current_bed__ward",
            "current_bed__room",
            "attending_intensivist",
            "attending_intensivist__user",
        )
        .filter(admission_id=admission_id, status__in=list(ACTIVE_ICU_STAY_STATUSES))
        .first()
    )


def get_icu_stay_summary_for_admission(*, admission_id: uuid.UUID) -> dict[str, Any]:
    """Return read-only ICU stay & escalation summary for IPD, Nursing, and EMR."""
    stay = (
        IcuStay.objects.select_related("department", "current_bed", "attending_intensivist")
        .prefetch_related("flowsheet_entries", "escalations", "clinical_notes")
        .filter(admission_id=admission_id)
        .order_by("-admitted_at", "-created_at")
        .first()
    )
    if stay is None:
        return {}
    latest_flowsheet = stay.flowsheet_entries.order_by("-recorded_at", "-created_at").first()
    open_escalations = stay.escalations.filter(
        status__in=[IcuEscalationStatus.OPEN, IcuEscalationStatus.ACKNOWLEDGED]
    ).count()
    return {
        "icu_stay_id": str(stay.id),
        "stay_number": stay.stay_number,
        "status": stay.status,
        "acuity_level": stay.acuity_level,
        "ventilator_dependent": stay.ventilator_dependent,
        "isolation_required": stay.isolation_required,
        "department_id": str(stay.department_id),
        "current_bed_id": str(stay.current_bed_id) if stay.current_bed_id else None,
        "current_bed_code": stay.current_bed.bed_code if stay.current_bed else None,
        "latest_flowsheet_at": (
            latest_flowsheet.recorded_at.isoformat() if latest_flowsheet else None
        ),
        "open_escalation_count": open_escalations,
        "clinical_note_count": stay.clinical_notes.count(),
    }


FR_ICU_REALTIME_CONTRACT = {
    "events": ("icu.stay.updated", "icu.flowsheet.recorded", "icu.escalation.updated"),
    "zero_phi_enforced": True,
}

FR_ICU_PENDING_DEPENDENCY_GAPS = (
    "Approved Vendor Device Integration Specs (HL7/FHIR/serial bedside gateway): device readings default to manual_approved_fields until SystemConfiguration 'icu.device_integration_policy' explicitly enables approved vendor feeds.",
    "FR-HR / FR-ATT (ICU Nursing/Intensivist Roster Shift Assignment): owned by Developer D, not yet integrated.",
)
