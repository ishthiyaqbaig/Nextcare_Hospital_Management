"""B5 EMR domain contract definitions & Developer A registration dependencies.

Uses the single canonical `apps.opd.models.Encounter` entity and existing
`01_architecture_and_db.md` §§7.11-7.15 specifications without introducing a second
Encounter model or duplicating OPD lifecycle logic.

Django ORM models for `clinical_notes`, `clinical_note_versions`, `clinical_diagnoses`,
`patient_allergies`, and `vital_signs` are intentionally deferred until Developer A
jointly approves `apps.emr` in `config.settings.base.INSTALLED_APPS`, `config/urls.py`,
`seed_demo.py` (`FR-EMR` permissions), and the joint `emr/0001_initial` migration gate.
"""

import uuid
from dataclasses import dataclass

CANONICAL_NOTE_TYPES = ("consultation", "progress", "discharge", "amendment")
CANONICAL_NOTE_STATUSES = ("draft", "final", "amended", "superseded")
CANONICAL_DIAGNOSIS_TYPES = ("provisional", "final")
CANONICAL_DIAGNOSIS_STATUSES = ("active", "resolved", "cancelled")
CANONICAL_ALLERGY_STATUSES = ("active", "inactive", "unverified")

PENDING_SHARED_DEPENDENCIES = (
    "backend/config/settings/base.py: add 'apps.emr' to INSTALLED_APPS",
    "backend/config/urls.py: mount /api/v1/emr/ routes once contracts approved",
    "backend/apps/iam/management/commands/seed_demo.py: seed FR-EMR permissions cleanly",
    "emr/migrations/0001_initial.py: joint A/B schema review before clinical_notes/diagnoses/allergies/vitals",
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
