"""Typed FR-MRD contracts for Patient, EMR, IPD, Developer A DocumentFile, and Developer D Mortuary."""

import uuid
from typing import Any

from .models import MrdMortuaryClearance, MrdMortuaryClearanceStatus

FR_MRD_OUTBOX_EVENTS = (
    "mrd.record.indexed.v1",
    "mrd.completeness.evaluated.v1",
    "mrd.record.amended.v1",
    "mrd.request.submitted.v1",
    "mrd.request.decided.v1",
    "mrd.record.released.v1",
    "mrd.record.exported.v1",
    "mrd.retention.assigned.v1",
    "mrd.mortuary_clearance.updated.v1",
)

FR_MRD_REALTIME_CONTRACT = {
    "events": (
        "mrd.record.updated",
        "mrd.request.updated",
        "mrd.mortuary_clearance.updated",
    ),
    "zero_phi_enforced": True,
}

FR_MRD_PENDING_DEPENDENCY_GAPS = (
    "Developer A Secure Document Service (DocumentFile): apps.documents / DocumentFile storage and signed download service is not yet present in the repository; MRD scanned file binary uploads and non-null external document_file_id attachments fail closed with HTTP 424 DOCUMENT_SERVICE_UNAVAILABLE while metadata classification and validation remain enforced.",
    "Developer D Mortuary Management (FR-MOR): apps.mortuary is owned by Developer D and not yet implemented; FR-MRD provides the pre-mortuary medical record & death-documentation clearance contract (MrdMortuaryClearance + get_mrd_clearance_for_patient_or_encounter) without implementing mortuary body receipt, cold-storage, or release workflows.",
    "Patient Identity Merge Execution (FR-PAT / FR-MRD): PatientIdentityMerge schema exists on FR-PAT; FR-MRD surfaces active merge lineage on patient dossiers while segregated-duty merge execution workflows remain deferred pending joint A/B FR-MRD operational policy.",
    "FR-MRD Integration Outbox Consumers: mrd.* events persist in IntegrationOutbox reliably inside the originating transaction; asynchronous Celery consumers for external DocumentFile/COM/FR-MOR subscribers remain deferred, so schedule_outbox_dispatch logs a non-fatal warning for unregistered mrd.* dispatchers without rolling back committed MRD state.",
)


def get_mrd_clearance_for_patient_or_encounter(
    *,
    patient_id: uuid.UUID,
    encounter_id: uuid.UUID | None = None,
    admission_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """Read-only MRD clearance contract consumed by Developer D's future FR-MOR module.

    Always fails closed when no cleared MrdMortuaryClearance record exists so mortuary
    release/handover never proceeds without verified MRD death documentation & identity checks.
    """
    qs = MrdMortuaryClearance.objects.select_related("record", "patient").filter(
        patient_id=patient_id
    )
    if admission_id is not None:
        qs = qs.filter(admission_id=admission_id)
    elif encounter_id is not None:
        qs = qs.filter(encounter_id=encounter_id)

    clearance = qs.exclude(
        clearance_status=MrdMortuaryClearanceStatus.REVOKED
    ).order_by("-created_at").first()
    if clearance is None:
        return {
            "has_clearance_record": False,
            "is_cleared": False,
            "clearance_status": MrdMortuaryClearanceStatus.PENDING_REVIEW,
            "blocking_reasons": ["NO_MRD_MORTUARY_CLEARANCE_EVALUATED"],
        }

    return {
        "has_clearance_record": True,
        "clearance_id": str(clearance.id),
        "clearance_number": clearance.clearance_number,
        "record_id": str(clearance.record_id),
        "patient_id": str(clearance.patient_id),
        "encounter_id": str(clearance.encounter_id) if clearance.encounter_id else None,
        "admission_id": str(clearance.admission_id) if clearance.admission_id else None,
        "clearance_status": clearance.clearance_status,
        "is_cleared": clearance.clearance_status == MrdMortuaryClearanceStatus.CLEARED,
        "death_documentation_verified": clearance.death_documentation_verified,
        "identity_verified": clearance.identity_verified,
        "mlc_clearance_verified": clearance.mlc_clearance_verified,
        "blocking_reasons": list(clearance.blocking_reasons or []),
        "cleared_at": clearance.cleared_at.isoformat() if clearance.cleared_at else None,
    }
