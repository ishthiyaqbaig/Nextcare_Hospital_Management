import uuid
from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings as django_settings
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APIClient

from apps.administration.models import DocumentNumberSequence
from apps.administration.services import allocate_sequence_number
from apps.appointments.models import (
    Appointment,
    AppointmentStatus,
    DoctorProfile,
    DoctorSchedule,
    QueueToken,
    QueueTokenStatus,
)
from apps.billing.tests import _login_client
from apps.iam.management.commands.seed_demo import _resolve_dev_password
from apps.iam.models import RolePermission, ScopeType
from apps.opd.models import Encounter, EncounterStatus

IST_ZONE = ZoneInfo("Asia/Kolkata")


@pytest.mark.django_db(transaction=True)
def test_im02_shared_registrations_seed_idempotency_and_e2e_clinical_flow():
    # SR-01 / SR-02: Standard settings include B apps and OpenAPI enum overrides
    assert "apps.appointments" in django_settings.INSTALLED_APPS
    assert "apps.opd" in django_settings.INSTALLED_APPS
    overrides = django_settings.SPECTACULAR_SETTINGS["ENUM_NAME_OVERRIDES"]
    for key in (
        "BillingChargeStatusEnum",
        "BillingInvoiceStatusEnum",
        "AppointmentStatusEnum",
        "AppointmentVisitTypeEnum",
        "AppointmentBookingSourceEnum",
        "EncounterStatusEnum",
        "ConsultationServiceSnapshotStatusEnum",
        "QueueTokenStatusEnum",
    ):
        assert key in overrides

    # SR-04 / SR-05 / SR-06: Run seed_demo twice without duplicate rows or counter resets
    with override_settings(DEBUG=True):
        call_command("seed_demo")
        seq_before = DocumentNumberSequence.objects.get(
            document_type="ENCOUNTER", financial_year="2026-27"
        )
        assert seq_before.prefix == "ENC"
        seq_before.current_value = 1005
        seq_before.save(update_fields=["current_value"])

        # Simulate admin customizing Monday's end_time to ensure re-seed stays non-destructive
        doc_profile = DoctorProfile.objects.get(user__username="demo.doctor")
        mon_sched = DoctorSchedule.objects.get(doctor=doc_profile, weekday=1)
        mon_sched.end_time = time(16, 30)
        mon_sched.save(update_fields=["end_time", "updated_at"])

        call_command("seed_demo")

    seq_after = DocumentNumberSequence.objects.get(
        document_type="ENCOUNTER", financial_year="2026-27"
    )
    assert seq_after.current_value == 1005
    enc_num, _, _ = allocate_sequence_number("ENCOUNTER")
    assert enc_num == "ENC-2026-001006"

    assert DoctorProfile.objects.filter(user__username="demo.doctor").count() == 1
    assert DoctorSchedule.objects.filter(doctor=doc_profile).count() == 6
    assert list(
        DoctorSchedule.objects.filter(doctor=doc_profile)
        .order_by("weekday")
        .values_list("weekday", flat=True)
    ) == [1, 2, 3, 4, 5, 6]
    mon_sched.refresh_from_db()
    assert mon_sched.end_time == time(16, 30)
    assert doc_profile.consultation_room_label == "OPD Room 1"
    assert doc_profile.default_service.service_code == "CONS-OPD-GEN"

    r03_perms = set(
        RolePermission.objects.filter(role__code="R-03").values_list(
            "permission__module_code",
            "permission__resource_code",
            "permission__action",
            "scope_type",
        )
    )
    assert ("FR-APT", "appointment", "view", ScopeType.DEPARTMENT) in r03_perms
    assert ("FR-QUE", "queue_token", "view", ScopeType.DEPARTMENT) in r03_perms
    assert ("FR-QUE", "queue_token", "update", ScopeType.DEPARTMENT) in r03_perms
    assert ("FR-OPD", "encounter", "view", ScopeType.DEPARTMENT) in r03_perms
    assert ("FR-OPD", "encounter", "create", ScopeType.DEPARTMENT) in r03_perms
    assert ("FR-OPD", "encounter", "update", ScopeType.DEPARTMENT) in r03_perms
    assert all(scope == ScopeType.DEPARTMENT for _, _, _, scope in r03_perms)

    password = _resolve_dev_password(django_settings.REPO_ROOT)
    rec_client = _login_client("demo.reception", password, "reception")
    doc_client = _login_client("demo.doctor", password, "doctor")
    bil_client = _login_client("demo.billing", password, "billing")

    # SR-03: Doctors + Mon/Sat vs Sunday availability (2026-12-07 Mon, 2026-12-06 Sun)
    docs_res = rec_client.get("/api/v1/appointments/doctors/")
    assert docs_res.status_code == 200
    assert docs_res.json()["data"][0]["id"] == str(doc_profile.id)

    avail_mon = rec_client.get(
        f"/api/v1/appointments/availability/?doctor_id={doc_profile.id}&date=2026-12-07"
    )
    assert avail_mon.status_code == 200
    assert len(avail_mon.json()["data"]["slots"]) > 0

    avail_sun = rec_client.get(
        f"/api/v1/appointments/availability/?doctor_id={doc_profile.id}&date=2026-12-06"
    )
    assert avail_sun.status_code == 200
    assert avail_sun.json()["data"]["slots"] == []

    # Reception patient registration -> booking -> atomic check-in -> single Encounter & Token
    pat_res = rec_client.post(
        "/api/v1/patients/",
        data={"first_name": "IM02Smoke", "last_name": "Synthetic", "approximate_age": 31},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"im02-pat-{uuid.uuid4()}",
    )
    assert pat_res.status_code == 201
    patient_id = pat_res.json()["data"]["id"]

    slot_start = datetime(2026, 12, 7, 9, 0, tzinfo=IST_ZONE).isoformat()
    appt_res = rec_client.post(
        "/api/v1/appointments/",
        data={
            "patient_id": patient_id,
            "doctor_id": str(doc_profile.id),
            "department_id": str(doc_profile.department_id),
            "start_at": slot_start,
            "visit_type": "new",
            "booking_source": "counter",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"im02-appt-{uuid.uuid4()}",
    )
    assert appt_res.status_code == 201
    appt_id = appt_res.json()["data"]["id"]

    ci_key = f"im02-ci-{uuid.uuid4()}"
    ci_res = rec_client.post(
        f"/api/v1/appointments/{appt_id}/check-in/",
        data={"allocate_token": True},
        format="json",
        HTTP_IDEMPOTENCY_KEY=ci_key,
    )
    assert ci_res.status_code == 200
    ci_data = ci_res.json()["data"]
    enc_id = ci_data["encounter_id"]
    token_id = ci_data["token_id"]
    assert Encounter.objects.filter(appointment_id=appt_id).count() == 1
    assert QueueToken.objects.filter(appointment_id=appt_id).count() == 1

    # Idempotent replay vs different-key duplicate check-in protection
    assert (
        rec_client.post(
            f"/api/v1/appointments/{appt_id}/check-in/",
            data={"allocate_token": True},
            format="json",
            HTTP_IDEMPOTENCY_KEY=ci_key,
        ).status_code
        == 200
    )
    assert (
        rec_client.post(
            f"/api/v1/appointments/{appt_id}/check-in/",
            data={"allocate_token": True},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"im02-ci-dup-{uuid.uuid4()}",
        ).status_code
        == 409
    )

    # Zero-PHI display board & unauthorized rejection
    board = doc_client.get(f"/api/v1/queue/boards/{doc_profile.department_id}/display/")
    assert board.status_code == 200
    board_text = str(board.json())
    assert "IM02Smoke" not in board_text
    assert pat_res.json()["data"]["uhid"] not in board_text

    assert (
        APIClient().get(f"/api/v1/appointments/{appt_id}/").status_code == 401
    )
    assert bil_client.get("/api/v1/appointments/doctors/").status_code == 403
    assert rec_client.post(f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json").status_code == 403

    # Root /api/v1/opd/ endpoints without testing_urls override (IM05)
    assert rec_client.get("/api/v1/opd/worklist/").status_code == 403
    assert doc_client.post("/api/v1/opd/encounters/", data={}, format="json").status_code == 405
    wl_res = doc_client.get("/api/v1/opd/worklist/")
    assert wl_res.status_code == 200
    assert any(row["id"] == enc_id for row in wl_res.json()["data"])
    enc_list_res = doc_client.get("/api/v1/opd/encounters/")
    assert enc_list_res.status_code == 200
    enc_det_res = doc_client.get(f"/api/v1/opd/encounters/{enc_id}/")
    assert enc_det_res.status_code == 200
    enc_patch_res = doc_client.patch(
        f"/api/v1/opd/encounters/{enc_id}/",
        data={"follow_up": "Hydration and review in 3 days"},
        format="json",
    )
    assert enc_patch_res.status_code == 200
    assert enc_patch_res.json()["data"]["follow_up"] == "Hydration and review in 3 days"

    # Doctor R-03 call -> skip -> recall -> start -> complete lifecycle
    assert rec_client.post(f"/api/v1/queue/tokens/{token_id}/call/", data={}, format="json").status_code == 200
    assert (
        rec_client.post(
            f"/api/v1/queue/tokens/{token_id}/skip/",
            data={"reason": "Patient in vitals room"},
            format="json",
        ).status_code
        == 200
    )
    assert doc_client.post(f"/api/v1/queue/tokens/{token_id}/recall/", data={}, format="json").status_code == 200
    assert doc_client.post(f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json").status_code == 200
    enc = Encounter.objects.get(id=enc_id)
    assert enc.status == EncounterStatus.IN_PROGRESS
    assert doc_client.post(f"/api/v1/queue/tokens/{token_id}/complete/", data={}, format="json").status_code == 200

    enc.refresh_from_db()
    appt = Appointment.objects.get(id=appt_id)
    tok = QueueToken.objects.get(id=token_id)
    assert enc.status == EncounterStatus.COMPLETED
    assert appt.status == AppointmentStatus.COMPLETED
    assert tok.status == QueueTokenStatus.COMPLETED
