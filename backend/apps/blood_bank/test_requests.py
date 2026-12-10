import uuid

import pytest
from rest_framework.test import APIClient

from apps.appointments.tests import _attach_session, seed_appointment_fixtures
from apps.opd.models import Encounter, EncounterStatus
from apps.opd.tests import _grant_opd_permissions

from .models import BloodRequest
from .views import BloodRequestInput


def test_invalid_intake_rejects_nonpositive_quantity():
    serializer = BloodRequestInput(data={
        "component": "Requested component", "quantity": 0, "indication": "Synthetic referral",
        "priority": "routine", "submission_id": uuid.uuid4(),
    })
    assert not serializer.is_valid()
    assert "quantity" in serializer.errors


def test_anonymous_queue_access_denied():
    assert APIClient().get("/api/v1/blood-bank/requests/").status_code in (401, 403)


@pytest.mark.django_db
def test_assigned_doctor_intake_replay_and_peer_denial():
    fixtures = seed_appointment_fixtures()
    _grant_opd_permissions()
    encounter = Encounter.objects.create(
        encounter_number="ENC-BBK-TEST", patient=fixtures["patient_1"], doctor=fixtures["doc_profile_1"],
        department=fixtures["opd_dept"], created_by=fixtures["doc_user_1"], status=EncounterStatus.IN_PROGRESS,
    )
    doctor = APIClient()
    _attach_session(doctor, fixtures["doc_user_1"], fixtures["doc1_grant"])
    peer = APIClient()
    _attach_session(peer, fixtures["doc_user_2"], fixtures["doc2_grant"])
    path = f"/api/v1/blood-bank/encounters/{encounter.id}/requests/"
    data = {
        "component": "Requested component", "quantity": 1, "indication": "Synthetic referral",
        "priority": "routine", "submission_id": str(uuid.uuid4()),
    }
    assert peer.post(path, data, format="json").status_code in (403, 404)
    first = doctor.post(path, data, format="json")
    assert first.status_code == 201, first.data
    replay = doctor.post(path, data, format="json")
    assert replay.status_code == 200
    assert first.data["data"]["id"] == replay.data["data"]["id"]
    assert first.data["data"]["status"] == "pending_review"
    assert doctor.post(path, {**data, "quantity": 2}, format="json").status_code == 409
    assert BloodRequest.objects.count() == 1
