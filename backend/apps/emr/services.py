"""B5 EMR read-only service layer anchored on canonical `apps.opd.models.Encounter`."""

import uuid

from apps.iam.models import WorkspaceGrant
from apps.opd.models import Encounter
from apps.opd.services import (
    DEFAULT_OPD_READ_PERMISSIONS,
    authorize_doctor_encounter_access,
    filter_encounters_for_doctor,
    get_authorized_encounter_for_doctor,
)

from .contracts import CanonicalEmrEncounterContext


def get_authorized_encounter_context_for_emr(
    encounter_id: uuid.UUID | str,
    *,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
) -> CanonicalEmrEncounterContext:
    """Resolve authorized canonical Encounter anchor for downstream B5 EMR views/services."""
    encounter, _ = get_authorized_encounter_for_doctor(
        encounter_id,
        request=request,
        actor_user=actor_user,
        actor_grant=actor_grant,
        required_permissions=DEFAULT_OPD_READ_PERMISSIONS,
    )
    return CanonicalEmrEncounterContext(
        encounter_id=encounter.id,
        encounter_number=encounter.encounter_number,
        patient_id=encounter.patient_id,
        doctor_id=encounter.doctor_id,
        department_id=encounter.department_id,
        status=encounter.status,
        visit_type=encounter.visit_type,
        consultation_service_code=encounter.consultation_service_code,
        consultation_service_snapshot_status=encounter.consultation_service_snapshot_status,
    )


def list_patient_encounter_history_for_emr(
    *,
    patient_id: uuid.UUID | str,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
) -> list[Encounter]:
    """List strictly authorized assigned-doctor Encounter timeline rows for a patient."""
    pat_uuid = (
        patient_id if isinstance(patient_id, uuid.UUID) else uuid.UUID(str(patient_id))
    )
    qs = filter_encounters_for_doctor(
        request=request,
        actor_user=actor_user,
        actor_grant=actor_grant,
        required_permissions=DEFAULT_OPD_READ_PERMISSIONS,
    )
    return list(qs.filter(patient_id=pat_uuid).order_by("-created_at", "id"))


def assert_encounter_write_boundary(
    encounter: Encounter,
    *,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
    request=None,
) -> None:
    """Verify assigned-doctor clinical write boundary on canonical Encounter for EMR children."""
    authorize_doctor_encounter_access(
        encounter,
        request=request,
        actor_user=actor_user,
        actor_grant=actor_grant,
    )
