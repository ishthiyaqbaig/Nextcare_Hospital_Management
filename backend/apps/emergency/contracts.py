"""Typed cross-module FR-ER contracts for IPD, OPD, EMR, Nursing, Billing, and Patient Identity."""

import uuid
from typing import Any

from .models import ACTIVE_ER_VISIT_STATUSES, EmergencyVisit


def get_active_er_visit_for_patient(
    *, hospital_id: uuid.UUID, patient_id: uuid.UUID
) -> EmergencyVisit | None:
    """Read-only active ER visit lookup for reception, IPD, billing, and bed orchestration."""
    return (
        EmergencyVisit.objects.select_related(
            "patient", "department", "encounter", "attending_doctor", "observation_bed"
        )
        .filter(
            hospital_id=hospital_id,
            patient_id=patient_id,
            status__in=list(ACTIVE_ER_VISIT_STATUSES),
        )
        .first()
    )


def get_er_visit_summary_for_admission(*, admission_id: uuid.UUID) -> dict[str, Any]:
    """Return ER clinical & billing-exception provenance summary for an ER-originated IPD admission."""
    visit = (
        EmergencyVisit.objects.select_related("department", "patient")
        .prefetch_related("triages", "billing_exceptions", "stat_orders")
        .filter(admitted_admission_id=admission_id)
        .first()
    )
    if visit is None:
        return {}
    return {
        "visit_id": str(visit.id),
        "visit_number": visit.visit_number,
        "patient_id": str(visit.patient_id),
        "encounter_id": str(visit.encounter_id),
        "is_temporary_identity": visit.is_temporary_identity,
        "reconciliation_status": visit.reconciliation_status,
        "triage_category": visit.current_triage_category,
        "priority_score": visit.current_priority_score,
        "active_billing_exceptions": visit.billing_exceptions.filter(status="active").count(),
        "stat_order_count": visit.stat_orders.count(),
    }


FR_ER_REALTIME_CONTRACT = {
    "events": ("er.visit.updated", "er.triage.recorded", "er.stat_order.updated"),
    "zero_phi_enforced": True,
}

FR_ER_PENDING_DEPENDENCY_GAPS = (
    "FR-AMB (Ambulance Dispatch / Pre-Hospital ETA feed): owned by Developer D, not yet implemented.",
    "FR-MOR backend is available and enforces MRD clearance, but ER expired-disposition handoff is not yet connected.",
    "FR-INS / FR-MRD standalone workflows: ER currently exposes explicit billing-exception tracking and PatientIdentityMerge provenance.",
)
