import pytest
from django.apps import apps
from rest_framework.exceptions import PermissionDenied

from apps.administration.services import allocate_sequence_number
from apps.appointments.tests import seed_appointment_fixtures
from apps.emr.contracts import PENDING_SHARED_DEPENDENCIES, CanonicalEmrEncounterContext
from apps.emr.services import (
    assert_encounter_write_boundary,
    get_authorized_encounter_context_for_emr,
    list_patient_encounter_history_for_emr,
)
from apps.opd.models import (
    ConsultationServiceSnapshotStatus,
    Encounter,
    EncounterStatus,
)
from apps.opd.tests import _create_same_department_peer_doctor, _grant_opd_permissions


@pytest.mark.django_db
def test_b5_emr_uses_canonical_encounter_and_enforces_assigned_doctor_isolation():
    """Verify B5 EMR prep reuses opd.Encounter without duplicate Encounter models or auth relaxation."""
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    peer_user, _, peer_grant, peer_profile = _create_same_department_peer_doctor(fx)

    # Confirm zero duplicate Encounter models across registered Django apps
    encounter_models = [
        m for m in apps.get_models() if m.__name__ == "Encounter"
    ]
    assert encounter_models == [Encounter]
    assert len(PENDING_SHARED_DEPENDENCIES) >= 3

    num1, _, _ = allocate_sequence_number("ENCOUNTER", default_prefix="ENC", default_padding=6)
    enc1 = Encounter.objects.create(
        encounter_number=num1,
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        status=EncounterStatus.IN_PROGRESS,
        created_by=fx["rec_user"],
    )
    num2, _, _ = allocate_sequence_number("ENCOUNTER", default_prefix="ENC", default_padding=6)
    peer_enc = Encounter.objects.create(
        encounter_number=num2,
        patient=fx["patient_1"],
        doctor=peer_profile,
        department=fx["opd_dept"],
        status=EncounterStatus.DRAFT,
        created_by=fx["rec_user"],
    )

    ctx = get_authorized_encounter_context_for_emr(
        enc1.id, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
    )
    assert isinstance(ctx, CanonicalEmrEncounterContext)
    assert ctx.encounter_id == enc1.id
    assert ctx.consultation_service_snapshot_status == ConsultationServiceSnapshotStatus.LEGACY_UNKNOWN

    # Timeline for patient_1 includes ONLY assigned doc_user_1 encounter, NOT peer encounter
    timeline = list_patient_encounter_history_for_emr(
        patient_id=fx["patient_1"].id,
        actor_user=fx["doc_user_1"],
        actor_grant=fx["doc1_grant"],
    )
    assert [e.id for e in timeline] == [enc1.id]

    assert_encounter_write_boundary(
        enc1, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
    )

    with pytest.raises(PermissionDenied):
        get_authorized_encounter_context_for_emr(
            enc1.id, actor_user=peer_user, actor_grant=peer_grant
        )
    with pytest.raises(PermissionDenied):
        assert_encounter_write_boundary(
            peer_enc, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
        )
