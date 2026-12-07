import uuid
from datetime import date, datetime, timedelta
from unittest.mock import patch

import pytest
from django.apps import apps as django_apps
from django.db import connections
from django.utils import timezone
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework.test import APIClient

from apps.appointments.test_queue_checkin import (
    _grant_que_permissions,
    _seed_approved_counters,
)
from apps.appointments.tests import IST_ZONE, _attach_session, seed_appointment_fixtures
from apps.iam.models import (
    AccountState,
    IdentityType,
    Permission,
    PermissionAction,
    Role,
    RolePermission,
    ScopeType,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)
from apps.notifications.models import Notification, NotificationPriority
from apps.opd.tests import _grant_opd_permissions


def _ist_iso(d: date, h: int, m: int) -> str:
    return datetime(d.year, d.month, d.day, h, m, tzinfo=IST_ZONE).isoformat()


def _create_nurse_in_department(fx, department):
    now = timezone.now()
    admin_actor = fx["doc1_grant"].approved_by
    r04, _ = Role.objects.get_or_create(
        code="R-04",
        defaults={"name": "Nurse", "is_system_role": True},
    )
    ws_nurse, _ = Workspace.objects.get_or_create(
        slug="nursing",
        defaults={"portal_index": 94, "name": "Nursing Workspace"},
    )
    user = User.objects.create_user(
        username=f"nurse_{uuid.uuid4().hex[:6]}",
        password="synthetic-dev-password-only",
        first_name="Kiran",
        last_name="Nurse",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur = UserRole.objects.create(
        user=user,
        role=r04,
        department=department,
        valid_from=now - timedelta(hours=1),
        assigned_by=admin_actor,
        is_active=True,
    )
    grant = WorkspaceGrant.objects.create(
        user_role=ur,
        workspace=ws_nurse,
        valid_from=now - timedelta(hours=1),
        approved_by=admin_actor,
    )
    return user, grant


def _grant_pat_permissions():
    r05 = Role.objects.get(code="R-05")
    for act in (PermissionAction.CREATE, PermissionAction.VIEW):
        perm, _ = Permission.objects.get_or_create(
            module_code="FR-PAT",
            resource_code="patient",
            action=act,
        )
        RolePermission.objects.get_or_create(
            role=r05,
            permission=perm,
            scope_type=ScopeType.HOSPITAL,
        )


@pytest.mark.django_db
def test_b_owned_notification_producers_end_to_end_and_zero_phi():
    fx = seed_appointment_fixtures()
    _grant_pat_permissions()
    _grant_que_permissions()
    _grant_opd_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])

    nurse_opd, nurse_opd_grant = _create_nurse_in_department(fx, fx["opd_dept"])
    nurse_cardio, nurse_cardio_grant = _create_nurse_in_department(fx, fx["cardio_dept"])

    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])

    doc_client = APIClient()
    _attach_session(doc_client, fx["doc_user_1"], fx["doc1_grant"])

    bil_client = APIClient()
    _attach_session(bil_client, fx["bil_user"], fx["bil_grant"])

    nur_client = APIClient()
    _attach_session(nur_client, nurse_opd, nurse_opd_grant)

    nur_cardio_client = APIClient()
    _attach_session(nur_cardio_client, nurse_cardio, nurse_cardio_grant)

    # 1. pat.registered producer (FR-PAT)
    pat_resp = rec_client.post(
        "/api/v1/patients/",
        data={
            "first_name": "Meenakshi",
            "last_name": "Subramanian",
            "approximate_age": 34,
            "sex": "female",
            "phone": "9876501234",
            "email": "meenakshi.synth@example.invalid",
            "village": "Madhapur",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-pat-{uuid.uuid4()}",
    )
    assert pat_resp.status_code == 201
    pat_data = pat_resp.json()["data"]
    pat_id = pat_data["id"]

    pat_notifs = rec_client.get("/api/v1/notifications/?event_type=pat.registered")
    assert pat_notifs.status_code == 200
    pat_items = [
        item for item in pat_notifs.json()["data"] if item["resource_id"] == pat_id
    ]
    assert len(pat_items) == 1
    assert pat_items[0]["module_code"] == "FR-PAT"
    assert pat_items[0]["action_path"] == "/portal/reception"
    assert "Meenakshi" not in pat_items[0]["title"] + pat_items[0]["message"]
    assert "9876501234" not in pat_items[0]["title"] + pat_items[0]["message"]
    assert "meenakshi" not in (pat_items[0]["title"] + pat_items[0]["message"]).lower()
    assert [
        item
        for item in bil_client.get("/api/v1/notifications/?event_type=pat.registered").json()["data"]
        if item["resource_id"] == pat_id
    ] == []

    # 2. apt.confirmed and apt.cancelled producers (FR-APT)
    mon = date(2026, 12, 7)
    book_1 = rec_client.post(
        "/api/v1/appointments/",
        data={
            "patient_id": pat_id,
            "doctor_id": str(fx["doc_profile_1"].id),
            "department_id": str(fx["opd_dept"].id),
            "start_at": _ist_iso(mon, 10, 0),
            "end_at": _ist_iso(mon, 10, 15),
            "service_code": "CONS-OPD-GEN",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-apt1-{uuid.uuid4()}",
    )
    assert book_1.status_code == 201
    appt_1_id = book_1.json()["data"]["id"]

    doc_conf = [
        n
        for n in doc_client.get("/api/v1/notifications/?event_type=apt.confirmed").json()["data"]
        if n["resource_id"] == appt_1_id
    ]
    rec_conf = [
        n
        for n in rec_client.get("/api/v1/notifications/?event_type=apt.confirmed").json()["data"]
        if n["resource_id"] == appt_1_id
    ]
    assert len(doc_conf) == 1
    assert doc_conf[0]["action_path"] == "/portal/doctor"
    assert len(rec_conf) == 1
    assert rec_conf[0]["action_path"] == "/portal/reception"

    cancel_resp = rec_client.post(
        f"/api/v1/appointments/{appt_1_id}/cancel/",
        data={"reason": "Secret fever symptom must not leak"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-apt1-cancel-{uuid.uuid4()}",
    )
    assert cancel_resp.status_code == 200
    doc_canc = [
        n
        for n in doc_client.get("/api/v1/notifications/?event_type=apt.cancelled").json()["data"]
        if n["resource_id"] == appt_1_id
    ]
    assert len(doc_canc) == 1
    assert doc_canc[0]["priority"] == NotificationPriority.HIGH
    assert "Secret fever" not in doc_canc[0]["title"] + doc_canc[0]["message"]

    # 3. que.checked_in, que.called, and opd.completed producers (FR-QUE + FR-OPD)
    book_2 = rec_client.post(
        "/api/v1/appointments/",
        data={
            "patient_id": pat_id,
            "doctor_id": str(fx["doc_profile_1"].id),
            "department_id": str(fx["opd_dept"].id),
            "start_at": _ist_iso(mon, 10, 15),
            "end_at": _ist_iso(mon, 10, 30),
            "service_code": "CONS-OPD-GEN",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-apt2-{uuid.uuid4()}",
    )
    assert book_2.status_code == 201
    appt_2_id = book_2.json()["data"]["id"]

    checkin_resp = rec_client.post(
        f"/api/v1/appointments/{appt_2_id}/check-in/",
        data={"counter_label": "OPD Room 1"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-checkin-{uuid.uuid4()}",
    )
    assert checkin_resp.status_code == 200
    tok_id = checkin_resp.json()["data"]["token_id"]
    enc_id = checkin_resp.json()["data"]["encounter_id"]

    doc_checkin = [
        n
        for n in doc_client.get("/api/v1/notifications/?event_type=que.checked_in").json()["data"]
        if n["resource_id"] == tok_id
    ]
    rec_checkin = [
        n
        for n in rec_client.get("/api/v1/notifications/?event_type=que.checked_in").json()["data"]
        if n["resource_id"] == tok_id
    ]
    assert len(doc_checkin) == 1
    assert len(rec_checkin) == 1
    assert "Meenakshi" not in doc_checkin[0]["title"] + doc_checkin[0]["message"]

    call_resp = rec_client.post(
        f"/api/v1/queue/tokens/{tok_id}/call/",
        data={"counter_label": "OPD Room 1"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-call-{uuid.uuid4()}",
    )
    assert call_resp.status_code == 200
    doc_called = [
        n
        for n in doc_client.get("/api/v1/notifications/?event_type=que.called").json()["data"]
        if n["resource_id"] == tok_id
    ]
    assert len(doc_called) == 1
    assert doc_called[0]["priority"] == NotificationPriority.HIGH

    start_resp = doc_client.post(
        f"/api/v1/opd/encounters/{enc_id}/start/",
        data={},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-opd-start-{uuid.uuid4()}",
    )
    assert start_resp.status_code == 200

    complete_resp = doc_client.post(
        f"/api/v1/opd/encounters/{enc_id}/complete/",
        data={},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"b-notif-opd-complete-{uuid.uuid4()}",
    )
    assert complete_resp.status_code == 200

    rec_done = [
        n
        for n in rec_client.get("/api/v1/notifications/?event_type=opd.completed").json()["data"]
        if n["resource_id"] == enc_id
    ]
    nur_same_dept = [
        n
        for n in nur_client.get("/api/v1/notifications/?event_type=opd.completed").json()["data"]
        if n["resource_id"] == enc_id
    ]
    nur_other_dept = [
        n
        for n in nur_cardio_client.get("/api/v1/notifications/?event_type=opd.completed").json()["data"]
        if n["resource_id"] == enc_id
    ]
    assert len(rec_done) == 1
    assert rec_done[0]["module_code"] == "FR-OPD"
    assert len(nur_same_dept) == 1
    assert nur_other_dept == []

    # Verify zero PHI markers across all notifications generated during this flow
    for row in Notification.objects.all():
        combined = f"{row.title}\n{row.message}".lower()
        assert "meenakshi" not in combined
        assert "subramanian" not in combined
        assert "secret fever" not in combined


@pytest.mark.django_db
def test_b_producers_replay_idempotency_and_unregistered_guard():
    from apps.notifications.services import try_notify_scoped_recipients
    from apps.patients.models import Patient

    fx = seed_appointment_fixtures()
    _grant_pat_permissions()

    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])

    idem_key = f"b-notif-replay-{uuid.uuid4()}"
    payload = {
        "first_name": "Ananya",
        "last_name": "Rao",
        "approximate_age": 29,
        "sex": "female",
    }
    r1 = rec_client.post(
        "/api/v1/patients/",
        data=payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY=idem_key,
    )
    assert r1.status_code == 201
    pat_id = r1.json()["data"]["id"]

    # Replay via HTTP Idempotency-Key returns 200 with same patient and preserves single notification
    r2 = rec_client.post(
        "/api/v1/patients/",
        data=payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY=idem_key,
    )
    assert r2.status_code == 200
    assert r2.json()["data"]["id"] == pat_id

    notifs = Notification.objects.filter(
        recipient_user=fx["rec_user"],
        event_key=f"pat-reg-{pat_id}",
    )
    assert notifs.count() == 1
    first_notif = notifs.first()
    assert first_notif is not None
    assert first_notif.event_type == "pat.registered"
    assert str(first_notif.resource_id) == pat_id

    # Duplicate event delivery with same (recipient_user, event_key) must not create duplicates
    dup_rows = try_notify_scoped_recipients(
        workspace_slug="reception",
        required_permission=("FR-PAT", "patient", PermissionAction.VIEW),
        event_type="pat.registered",
        event_key=f"pat-reg-{pat_id}",
        title="Duplicate registration replay",
        message="Must preserve original notification row.",
        resource_type="patient",
        resource_id=pat_id,
        module_code="FR-PAT",
        action_path="/portal/reception",
    )
    assert len(dup_rows) == 1
    assert dup_rows[0].id == first_notif.id
    assert Notification.objects.filter(recipient_user=fx["rec_user"], event_key=f"pat-reg-{pat_id}").count() == 1

    # Unregistered apps.notifications guard fails safely without blocking registration
    orig_is_installed = django_apps.is_installed
    with patch(
        "apps.patients.services.django_apps.is_installed",
        side_effect=lambda app_label: False if app_label == "apps.notifications" else orig_is_installed(app_label),
    ):
        r_unreg = rec_client.post(
            "/api/v1/patients/",
            data={
                "first_name": "Vikram",
                "last_name": "Desai",
                "approximate_age": 41,
                "sex": "male",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"b-notif-unreg-{uuid.uuid4()}",
        )
    assert r_unreg.status_code == 201
    pat_unreg_id = r_unreg.json()["data"]["id"]
    assert Patient.objects.filter(id=pat_unreg_id).exists()
    assert not Notification.objects.filter(resource_id=pat_unreg_id).exists()


@pytest.mark.django_db(transaction=True)
def test_b_producers_rollback_and_savepoint_failure_isolation():
    from apps.patients.dependencies import SharedRequestIdempotencyCoordinator
    from apps.patients.models import Patient

    fx = seed_appointment_fixtures()
    _grant_pat_permissions()

    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])

    # 1. Outer business TX rollback leaves 0 notifications and emits 0 WS events
    before_notif_count = Notification.objects.count()
    before_patient_count = Patient.objects.count()
    with (
        patch("apps.notifications.services.emit_workspace_event") as mocked_ws,
        patch.object(
            SharedRequestIdempotencyCoordinator,
            "complete_in_tx",
            side_effect=RuntimeError("abort_after_notify"),
        ),
    ):
        r_rb = rec_client.post(
            "/api/v1/patients/",
            data={
                "first_name": "Rollback",
                "last_name": "Patient",
                "approximate_age": 30,
                "sex": "other",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"b-notif-rb-{uuid.uuid4()}",
        )
    assert r_rb.status_code == 500
    assert Patient.objects.count() == before_patient_count
    assert Notification.objects.count() == before_notif_count
    assert mocked_ws.call_count == 0

    # 2. DB error inside savepoint-wrapped try_notify preserves primary registration commit
    def _failing_resolver(**_kwargs):
        with connections["default"].cursor() as cur:
            cur.execute("SELECT 1 / 0")
        return []

    with patch(
        "apps.notifications.services.resolve_scoped_recipients",
        side_effect=_failing_resolver,
    ):
        r_sp = rec_client.post(
            "/api/v1/patients/",
            data={
                "first_name": "Savepoint",
                "last_name": "Patient",
                "approximate_age": 35,
                "sex": "female",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"b-notif-sp-{uuid.uuid4()}",
        )
    assert r_sp.status_code == 201
    pat_sp_id = r_sp.json()["data"]["id"]
    assert Patient.objects.filter(id=pat_sp_id).exists()
    assert not Notification.objects.filter(resource_id=pat_sp_id).exists()

    # 3. WS dispatch failure after commit leaves primary registration & durable notification intact
    with patch(
        "apps.notifications.services.emit_workspace_event",
        side_effect=RedisConnectionError("redis down"),
    ):
        r_ws_err = rec_client.post(
            "/api/v1/patients/",
            data={
                "first_name": "WsResilient",
                "last_name": "Patient",
                "approximate_age": 36,
                "sex": "male",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"b-notif-wsdown-{uuid.uuid4()}",
        )
    assert r_ws_err.status_code == 201
    pat_ws_id = r_ws_err.json()["data"]["id"]
    assert Patient.objects.filter(id=pat_ws_id).exists()
    assert Notification.objects.filter(
        recipient_user=fx["rec_user"],
        event_key=f"pat-reg-{pat_ws_id}",
    ).exists()
