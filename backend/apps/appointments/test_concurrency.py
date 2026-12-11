from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from django.db import IntegrityError, close_old_connections, connections
from rest_framework.test import APIClient

from apps.appointments.models import Appointment, AppointmentStatus
from apps.appointments.tests import (
    IST_ZONE,
    _attach_session,
    _ist_iso,
    seed_appointment_fixtures,
)


@pytest.mark.django_db(transaction=True)
def test_concurrent_same_slot_booking_allows_single_winner_under_pg():
    """Real multi-threaded PostgreSQL concurrency test for double-booking same slot."""
    fx = seed_appointment_fixtures()
    mon = date(2026, 12, 7)

    def attempt_book(idx: int):
        close_old_connections()
        try:
            client = APIClient()
            _attach_session(client, fx["rec_user"], fx["rec_grant"])
            patient = fx["patient_1"] if idx == 1 else fx["patient_2"]
            return client.post(
                "/api/v1/appointments/",
                data={
                    "patient_id": str(patient.id),
                    "doctor_id": str(fx["doc_profile_1"].id),
                    "department_id": str(fx["opd_dept"].id),
                    "start_at": _ist_iso(mon, 10, 0),
                    "end_at": _ist_iso(mon, 10, 15),
                    "visit_type": "new",
                    "booking_source": "counter",
                    "service_code": "CONS-OPD-GEN",
                },
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"pg-conc-slot-{idx}",
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(attempt_book, [1, 2]))

    statuses = sorted(r.status_code for r in responses)
    assert statuses == [201, 409]
    loser = next(r for r in responses if r.status_code == 409)
    assert loser.json()["error"]["code"] == "APPOINTMENT_SLOT_UNAVAILABLE"
    assert Appointment.objects.filter(doctor=fx["doc_profile_1"]).count() == 1


@pytest.mark.django_db(transaction=True)
def test_postgresql_btree_gist_exclusion_constraint_blocks_direct_overlap():
    """Verify PostgreSQL GIST exclusion constraint fires (23P01) even on raw ORM inserts."""
    fx = seed_appointment_fixtures()
    from datetime import datetime

    start_1 = datetime(2026, 12, 7, 10, 15, tzinfo=IST_ZONE)
    end_1 = datetime(2026, 12, 7, 10, 30, tzinfo=IST_ZONE)

    first = Appointment.objects.create(
        appointment_number="APT-2026-990001",
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        schedule=fx["sched_1"],
        service=fx["svc_gen"],
        service_code="CONS-OPD-GEN",
        appointment_date=date(2026, 12, 7),
        start_at=start_1,
        end_at=end_1,
        status=AppointmentStatus.CONFIRMED,
    )

    # Partial overlap (10:20..10:35) for same active doctor violates excl_appointment_active_doctor_slot
    with pytest.raises(IntegrityError) as exc_info:
        Appointment.objects.create(
            appointment_number="APT-2026-990002",
            patient=fx["patient_2"],
            doctor=fx["doc_profile_1"],
            department=fx["opd_dept"],
            schedule=fx["sched_1"],
            service=fx["svc_gen"],
            service_code="CONS-OPD-GEN",
            appointment_date=date(2026, 12, 7),
            start_at=datetime(2026, 12, 7, 10, 20, tzinfo=IST_ZONE),
            end_at=datetime(2026, 12, 7, 10, 35, tzinfo=IST_ZONE),
            status=AppointmentStatus.CONFIRMED,
        )
    cause = exc_info.value.__cause__
    assert (getattr(cause, "sqlstate", None) or getattr(cause, "pgcode", None)) == "23P01"

    # Cancelling first releases the GIST exclusion slot cleanly
    first.status = AppointmentStatus.CANCELLED
    first.cancel_reason = "Constraint release test"
    first.save(update_fields=["status", "cancel_reason", "updated_at"])

    rebooked = Appointment.objects.create(
        appointment_number="APT-2026-990003",
        patient=fx["patient_2"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        schedule=fx["sched_1"],
        service=fx["svc_gen"],
        service_code="CONS-OPD-GEN",
        appointment_date=date(2026, 12, 7),
        start_at=start_1,
        end_at=end_1,
        status=AppointmentStatus.CONFIRMED,
    )
    assert rebooked.status == AppointmentStatus.CONFIRMED


@pytest.mark.django_db(transaction=True)
def test_concurrent_same_idempotency_key_booking_produces_one_record():
    """Two simultaneous identical-key booking requests must mint exactly one appointment."""
    fx = seed_appointment_fixtures()
    mon = date(2026, 12, 7)
    payload = {
        "patient_id": str(fx["patient_1"].id),
        "doctor_id": str(fx["doc_profile_1"].id),
        "department_id": str(fx["opd_dept"].id),
        "start_at": _ist_iso(mon, 10, 30),
        "end_at": _ist_iso(mon, 10, 45),
        "visit_type": "new",
        "booking_source": "counter",
        "service_code": "CONS-OPD-GEN",
    }

    def attempt_replay(_idx: int):
        close_old_connections()
        try:
            client = APIClient()
            _attach_session(client, fx["rec_user"], fx["rec_grant"])
            return client.post(
                "/api/v1/appointments/",
                data=payload,
                format="json",
                HTTP_IDEMPOTENCY_KEY="pg-conc-same-key-1",
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(attempt_replay, [1, 2]))

    statuses = sorted(r.status_code for r in responses)
    assert statuses in ([200, 201], [201, 409])
    assert Appointment.objects.filter(doctor=fx["doc_profile_1"]).count() == 1
