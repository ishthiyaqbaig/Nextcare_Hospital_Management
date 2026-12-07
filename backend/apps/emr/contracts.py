"""B5 EMR domain contract definitions & Developer A registration dependencies.

Uses the single canonical `apps.opd.models.Encounter` and `apps.patients.models.Patient`
entities and `docs/specifications/01_architecture_and_db.md` §§7.11-7.14 + §11.2 without
introducing a second Encounter/Patient model, duplicating OPD lifecycle logic, or
duplicating Nursing vitals (`apps.nursing`) or Prescriptions (`apps.prescriptions`).
"""

import uuid
from dataclasses import dataclass

CANONICAL_NOTE_TYPES = ("consultation", "progress", "discharge", "amendment")
CANONICAL_NOTE_STATUSES = ("draft", "final", "amended", "superseded")
CANONICAL_NOTE_APPROVAL_STATUSES = ("draft", "final", "approved")
CANONICAL_DIAGNOSIS_TYPES = ("provisional", "final")
CANONICAL_DIAGNOSIS_STATUSES = ("active", "resolved", "cancelled")
CANONICAL_ALLERGY_STATUSES = ("active", "inactive", "unverified")

EMR_REALTIME_RESOURCE_MAPPINGS = {
    "patient_allergy": "patient_allergy",
    "PatientAllergy": "patient_allergy",
    "clinical_diagnosis": "clinical_diagnosis",
    "ClinicalDiagnosis": "clinical_diagnosis",
    "clinical_note": "clinical_note",
    "ClinicalNote": "clinical_note",
}

EMR_REALTIME_APPROVED_EVENTS = {
    "emr.allergy.recorded": frozenset({"patient_allergy"}),
    "emr.diagnosis.recorded": frozenset({"clinical_diagnosis"}),
    "emr.clinical_note.recorded": frozenset({"clinical_note"}),
    "emr.clinical_note.amended": frozenset({"clinical_note"}),
}

EMR_REALTIME_APPROVED_STATUSES = {
    "patient_allergy": frozenset({"active", "inactive", "unverified"}),
    "clinical_diagnosis": frozenset({"active", "resolved", "cancelled"}),
    "clinical_note": frozenset({"draft", "final", "amended", "superseded"}),
}

CONTRACT_SPEC_DISCREPANCIES = (
    (
        "02_api_and_socket_specs.md §7 defines separate POST /clinical-notes/{id}/finalize/, "
        "GET /clinical-notes/{id}/versions/, POST /clinical-notes/{id}/amendments/, "
        "PATCH /diagnoses/{id}/, PATCH /allergies/{id}/, and POST /encounters/{id}/observations/, "
        "whereas Task NC-DEC8-V3-B5-EMR-001 locks the 5 B5 namespace routes under /api/v1/emr/ "
        "(GET /patients/{id}/timeline/, GET/POST /patients/{id}/allergies/, "
        "GET/POST /encounters/{id}/diagnoses/, GET/POST /encounters/{id}/notes/, "
        "POST /notes/{id}/amend/). B5 exposes full note version history inside GET /encounters/{id}/notes/ "
        "and atomic draft/final creation on POST /encounters/{id}/notes/; remaining §7 sub-routes await formal G2 sign-off."
    ),
    (
        "03_roles_and_workflows.md §3.3 & traceability_matrix.md define Doctor (R-03) and Nurse (R-04) EMR "
        "workflows: R-03 Doctor inside workspace 'doctor' holds scoped read/write access on assigned encounters/patients "
        "(including atomic draft-to-final ClinicalNote finalization upon OPD consultation completion), while R-04 Nurse "
        "inside workspace 'nursing' holds strictly department-scoped read-only GET access across patient timeline, "
        "allergies, diagnoses, and notes (all POST/amend writes remain strictly R-03 only). Scoped R-09 Radiologist "
        "EMR access remains outside B5 scope awaiting joint FR-RAD contract sign-off."
    ),
    (
        "Post-PR #20 (apps.prescriptions merged on integration/sprint-01 @333e347), patient timeline reads delegate "
        "to apps.prescriptions.services.list_prescriptions_queryset: callers holding department-scoped "
        "FR-RX:prescription:view (such as R-03 Doctor per seed_demo) receive prescription_integration.integration_status="
        "'integrated', whereas callers without FR-RX:prescription:view (such as R-04 Nurse) fail closed with "
        "'permission_restricted' and an empty items list."
    ),
)

PENDING_SHARED_DEPENDENCIES = (
    "backend/config/settings/base.py: add 'apps.emr' to INSTALLED_APPS and register OpenAPI ENUM_NAME_OVERRIDES",
    "backend/config/urls.py: mount path('api/v1/emr/', include('apps.emr.urls')) once joint B5 gate is approved",
    "backend/apps/iam/management/commands/seed_demo.py: seed FR-EMR permission catalog plus R-03 (read/write) and R-04 (VIEW read-only) DEPARTMENT grants",
    "backend/apps/common/realtime.py: register EMR_REALTIME_RESOURCE_MAPPINGS, EMR_REALTIME_APPROVED_EVENTS, and EMR_REALTIME_APPROVED_STATUSES",
    "backend/apps/emr/migrations/0001_initial.py: joint A/B migration review (depends on opd/0002 & patients/0001)",
    "PR #19 (apps.nursing) & PR #21 (feat/b-opd-consultation) predecessor integration onto integration/sprint-01 (PR #20 apps.prescriptions integrated at 333e347)",
)


@dataclass(frozen=True)
class CanonicalEmrEncounterContext:
    """Read-only EMR context projection anchored directly to opd.Encounter."""

    encounter_id: uuid.UUID
    encounter_number: str
    patient_id: uuid.UUID
    doctor_id: uuid.UUID | None
    department_id: uuid.UUID
    status: str
    visit_type: str
    consultation_service_code: str | None
    consultation_service_snapshot_status: str
