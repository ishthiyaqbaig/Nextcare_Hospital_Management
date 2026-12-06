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
        "03_roles_and_workflows.md §3.3 & traceability_matrix.md mention scoped R-04 Nurse and R-09 Radiologist "
        "EMR access; until an FR-NUR/FR-RAD cross-role EMR read contract is jointly approved, B5 restricts "
        "/api/v1/emr/* strictly to R-03 Doctor inside workspace 'doctor' on assigned encounters/patients."
    ),
)

PENDING_SHARED_DEPENDENCIES = (
    "backend/config/settings/base.py: add 'apps.emr' to INSTALLED_APPS and register OpenAPI ENUM_NAME_OVERRIDES",
    "backend/config/urls.py: mount path('api/v1/emr/', include('apps.emr.urls')) once joint B5 gate is approved",
    "backend/apps/iam/management/commands/seed_demo.py: seed FR-EMR permission catalog and R-03 DEPARTMENT grants",
    "backend/apps/common/realtime.py: register EMR_REALTIME_RESOURCE_MAPPINGS, EMR_REALTIME_APPROVED_EVENTS, and EMR_REALTIME_APPROVED_STATUSES",
    "backend/apps/emr/migrations/0001_initial.py: joint A/B migration review (depends on opd/0002 & patients/0001)",
    "PR #19 (apps.nursing) & PR #20 (apps.prescriptions) branch integration onto DoctorWorkspace base when merged",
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
