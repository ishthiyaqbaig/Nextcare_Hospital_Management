import asyncio
import json
from datetime import timedelta

import pytest
from asgiref.sync import async_to_sync
from django.conf import settings
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import Department, HospitalProfile
from apps.audit.models import AuditEvent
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
    UserSession,
    Workspace,
    WorkspaceGrant,
)
from apps.iam.services import has_scoped_permission
from config.asgi import application


@pytest.fixture
def iam_fixture(db):
    now = timezone.now()
    hospital = HospitalProfile.objects.create(
        hospital_code="LKSH-TEST",
        hospital_name="Test Hospital",
        currency_code="INR",
        timezone_name="Asia/Kolkata",
    )
    dept_rec = Department.objects.create(
        hospital=hospital, code="REC", name="Reception", is_clinical=False
    )
    dept_opd = Department.objects.create(
        hospital=hospital, code="OPD-GEN", name="General Medicine", is_clinical=True
    )

    role_rec = Role.objects.create(code="R-05", name="Receptionist")
    role_doc = Role.objects.create(code="R-03", name="Doctor")
    role_pat = Role.objects.create(code="R-14", name="Patient")

    perm_pat_create = Permission.objects.create(
        module_code="FR-PAT", resource_code="patient", action=PermissionAction.CREATE
    )
    RolePermission.objects.create(
        role=role_rec, permission=perm_pat_create, scope_type=ScopeType.DEPARTMENT
    )

    ws_rec = Workspace.objects.create(
        portal_index=2, slug="reception", name="Reception", audience="staff", requires_grant=True
    )
    ws_doc = Workspace.objects.create(
        portal_index=3, slug="doctor", name="Doctor", audience="staff", requires_grant=True
    )
    ws_pat = Workspace.objects.create(
        portal_index=22, slug="patient", name="Patient", audience="patient", requires_grant=True
    )
    ws_pub = Workspace.objects.create(
        portal_index=23,
        slug="public-website",
        name="Public Website",
        audience="public",
        requires_grant=False,
    )

    admin_user = User.objects.create_superuser(
        username="test.admin", password="TestAdmin!Password1", first_name="Admin"
    )
    rec_user = User.objects.create_user(
        username="test.reception",
        password="TestStaff!Password1",
        first_name="Rec",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    inactive_user = User.objects.create_user(
        username="test.inactive",
        password="TestStaff!Password1",
        first_name="Inactive",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.INVITED,
        is_active=False,
    )
    suspended_user = User.objects.create_user(
        username="test.suspended",
        password="TestStaff!Password1",
        first_name="Suspended",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.SUSPENDED,
        is_active=False,
    )
    patient_user = User.objects.create_user(
        username="test.patient",
        password="TestPatient!Password1",
        first_name="Patient",
        identity_type=IdentityType.PATIENT,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )

    ur_rec = UserRole.objects.create(
        user=rec_user,
        role=role_rec,
        department=dept_rec,
        valid_from=now - timedelta(hours=1),
        assigned_by=admin_user,
        is_active=True,
    )
    grant_rec = WorkspaceGrant.objects.create(
        user_role=ur_rec,
        workspace=ws_rec,
        valid_from=now - timedelta(hours=1),
        approved_by=admin_user,
    )

    # Extra doc role that is expired
    ur_doc_expired = UserRole.objects.create(
        user=rec_user,
        role=role_doc,
        department=dept_opd,
        valid_from=now - timedelta(days=5),
        valid_until=now - timedelta(days=1),
        assigned_by=admin_user,
        is_active=True,
    )
    grant_doc_expired = WorkspaceGrant.objects.create(
        user_role=ur_doc_expired,
        workspace=ws_doc,
        valid_from=now - timedelta(days=5),
        approved_by=admin_user,
    )

    # Patient grant
    ur_pat = UserRole.objects.create(
        user=patient_user,
        role=role_pat,
        department=None,
        valid_from=now - timedelta(hours=1),
        assigned_by=admin_user,
        is_active=True,
    )
    grant_pat = WorkspaceGrant.objects.create(
        user_role=ur_pat,
        workspace=ws_pat,
        valid_from=now - timedelta(hours=1),
        approved_by=admin_user,
    )

    return {
        "dept_rec": dept_rec,
        "dept_opd": dept_opd,
        "role_rec": role_rec,
        "ws_rec": ws_rec,
        "ws_doc": ws_doc,
        "ws_pat": ws_pat,
        "ws_pub": ws_pub,
        "admin_user": admin_user,
        "rec_user": rec_user,
        "inactive_user": inactive_user,
        "suspended_user": suspended_user,
        "patient_user": patient_user,
        "ur_rec": ur_rec,
        "grant_rec": grant_rec,
        "grant_doc_expired": grant_doc_expired,
        "grant_pat": grant_pat,
    }


@pytest.mark.db
def test_authorized_staff_login_session_restoration_and_logout(iam_fixture):
    client = APIClient()

    # Unauthenticated /me/ must return HTTP 401 (not 403)
    me_anon = client.get("/api/v1/auth/me/")
    assert me_anon.status_code == 401

    res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["user"]["username"] == "test.reception"
    assert body["active_workspace"]["slug"] == "reception"
    assert UserSession.objects.filter(user=iam_fixture["rec_user"], revoked_at__isnull=True).count() == 1
    assert AuditEvent.objects.filter(actor_user=iam_fixture["rec_user"], action="auth.login").exists()

    # Session restoration
    me_res = client.get("/api/v1/auth/me/")
    assert me_res.status_code == 200
    assert me_res.json()["data"]["active_workspace"]["slug"] == "reception"

    # Logout revokes session
    logout_res = client.post("/api/v1/auth/logout/")
    assert logout_res.status_code == 200
    assert UserSession.objects.filter(user=iam_fixture["rec_user"], revoked_at__isnull=True).count() == 0
    assert client.get("/api/v1/auth/me/").status_code == 401


@pytest.mark.db
def test_invalid_inactive_suspended_and_locked_rejections(iam_fixture):
    client = APIClient()

    # Invalid password (5 attempts trigger lockout)
    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login/",
            {
                "username": "test.reception",
                "password": "WrongPassword!",
                "workspace_slug": "reception",
            },
            format="json",
        )
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "INVALID_CREDENTIALS"

    iam_fixture["rec_user"].refresh_from_db()
    assert iam_fixture["rec_user"].failed_login_count == 5
    assert iam_fixture["rec_user"].locked_until is not None

    # Even correct password rejected while locked
    locked_res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert locked_res.status_code == 401

    # Inactive account rejected generically
    inact_res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.inactive",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert inact_res.status_code == 401

    # Suspended account rejected generically
    susp_res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.suspended",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert susp_res.status_code == 401


@pytest.mark.db
def test_unauthorized_portal_expired_role_revoked_grant_and_patient_isolation(iam_fixture):
    client = APIClient()

    # Expired role assignment cannot authorize doctor portal
    expired_res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "doctor",
        },
        format="json",
    )
    assert expired_res.status_code == 403
    assert expired_res.json()["error"]["code"] == "WORKSPACE_ACCESS_DENIED"

    # Patient identity cannot authenticate into staff workspace
    pat_to_staff = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.patient",
            "password": "TestPatient!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert pat_to_staff.status_code == 403

    # Staff identity cannot authenticate into patient portal
    staff_to_pat = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "patient",
        },
        format="json",
    )
    assert staff_to_pat.status_code == 403

    # Revoked workspace grant cannot authorize access
    iam_fixture["grant_rec"].revoked_at = timezone.now()
    iam_fixture["grant_rec"].save(update_fields=["revoked_at"])
    revoked_res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert revoked_res.status_code == 403


@pytest.mark.db
def test_workspace_switching_cross_department_and_nullable_department_scope(iam_fixture):
    # Cross-department check: REC grant cannot access OPD-GEN department scope
    assert has_scoped_permission(
        iam_fixture["rec_user"],
        iam_fixture["grant_rec"],
        module_code="FR-PAT",
        resource_code="patient",
        action=PermissionAction.CREATE,
        department_id=iam_fixture["dept_rec"].id,
    )
    assert not has_scoped_permission(
        iam_fixture["rec_user"],
        iam_fixture["grant_rec"],
        module_code="FR-PAT",
        resource_code="patient",
        action=PermissionAction.CREATE,
        department_id=iam_fixture["dept_opd"].id,
    )

    # Nullable department MUST NOT accidentally grant department-scoped access
    ur_null_dept = UserRole.objects.create(
        user=iam_fixture["rec_user"],
        role=iam_fixture["role_rec"],
        department=None,
        valid_from=timezone.now() - timedelta(hours=1),
        assigned_by=iam_fixture["admin_user"],
        is_active=True,
    )
    grant_null_dept = WorkspaceGrant.objects.create(
        user_role=ur_null_dept,
        workspace=iam_fixture["ws_doc"],
        valid_from=timezone.now() - timedelta(hours=1),
        approved_by=iam_fixture["admin_user"],
    )
    assert not has_scoped_permission(
        iam_fixture["rec_user"],
        grant_null_dept,
        module_code="FR-PAT",
        resource_code="patient",
        action=PermissionAction.CREATE,
        department_id=iam_fixture["dept_opd"].id,
    )

    # Authorized workspace switch vs unauthorized grant switch
    client = APIClient()
    login_res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert login_res.status_code == 200

    bad_switch = client.post(
        "/api/v1/auth/workspaces/select/",
        {"grant_id": str(iam_fixture["grant_pat"].id)},
        format="json",
    )
    assert bad_switch.status_code == 403

    ok_switch = client.post(
        "/api/v1/auth/workspaces/select/",
        {"grant_id": str(grant_null_dept.id)},
        format="json",
    )
    assert ok_switch.status_code == 200


@pytest.mark.db
def test_csrf_enforcement_and_public_portals_and_audit_immutability(iam_fixture):
    csrf_client = APIClient(enforce_csrf_checks=True)

    # Public portal catalog works anonymously without workspace grant and provides CSRF token
    portals_res = csrf_client.get("/api/v1/auth/portals/")
    assert portals_res.status_code == 200
    public_portals = [p for p in portals_res.json()["data"] if p["slug"] == "public-website"]
    assert len(public_portals) == 1
    assert public_portals[0]["requires_grant"] is False

    # POST login without CSRF token must be rejected (403)
    no_csrf_res = csrf_client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert no_csrf_res.status_code == 403

    # POST login with valid CSRF token succeeds
    csrf_token = csrf_client.cookies["csrftoken"].value
    with_csrf_res = csrf_client.post(
        "/api/v1/auth/login/",
        {
            "username": "test.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert with_csrf_res.status_code == 200

    # Audit events are strictly append-only
    audit_row = AuditEvent.objects.filter(actor_user=iam_fixture["rec_user"]).first()
    assert audit_row is not None
    with pytest.raises(PermissionError):
        audit_row.reason = "tampered"
        audit_row.save()
    with pytest.raises(PermissionError):
        audit_row.delete()
    with pytest.raises(PermissionError):
        AuditEvent.objects.filter(id=audit_row.id).update(reason="tampered")


@pytest.mark.db
@override_settings(DEBUG=True)
def test_seed_demo_idempotency(db):
    call_command("seed_demo")
    first_counts = (
        Role.objects.count(),
        Workspace.objects.count(),
        Department.objects.count(),
        User.objects.count(),
        WorkspaceGrant.objects.count(),
    )
    call_command("seed_demo")
    second_counts = (
        Role.objects.count(),
        Workspace.objects.count(),
        Department.objects.count(),
        User.objects.count(),
        WorkspaceGrant.objects.count(),
    )
    assert first_counts == second_counts
    assert first_counts[0] == 16
    assert first_counts[1] == 24


async def _ws_handshake_and_receive(
    path: str, *, headers: list[tuple[bytes, bytes]]
) -> tuple[bool, int | None, list[dict]]:
    """Drive Channels ASGI3 websocket protocol directly without requiring daphne."""
    incoming: asyncio.Queue = asyncio.Queue()
    await incoming.put({"type": "websocket.connect"})
    sent: list[dict] = []
    accepted = False
    close_code = None

    async def receive():
        return await incoming.get()

    async def send(message):
        nonlocal accepted, close_code
        if message["type"] == "websocket.accept":
            accepted = True
        elif message["type"] == "websocket.close":
            close_code = message.get("code")
        elif message["type"] == "websocket.send":
            sent.append(json.loads(message["text"]))

    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
        "subprotocols": [],
    }
    task = asyncio.create_task(application(scope, receive, send))
    await asyncio.sleep(0.15)
    await incoming.put({"type": "websocket.disconnect", "code": 1000})
    await asyncio.wait_for(task, timeout=2.0)
    return accepted, close_code, sent


@pytest.mark.django_db(transaction=True)
def test_websocket_health_origin_and_protected_workspace_auth(transactional_db):
    from django.db import connections

    now = timezone.now()
    hospital = HospitalProfile.objects.create(
        hospital_code="LKSH-WS",
        hospital_name="WS Test Hospital",
        currency_code="INR",
        timezone_name="Asia/Kolkata",
    )
    dept_rec = Department.objects.create(
        hospital=hospital, code="REC-WS", name="Reception WS", is_clinical=False
    )
    role_rec = Role.objects.create(code="R-05-WS", name="Receptionist WS")
    ws_rec = Workspace.objects.create(
        portal_index=2, slug="reception", name="Reception", audience="staff", requires_grant=True
    )
    ws_doc = Workspace.objects.create(
        portal_index=3, slug="doctor", name="Doctor", audience="staff", requires_grant=True
    )
    admin_user = User.objects.create_superuser(
        username="ws.admin", password="TestAdmin!Password1", first_name="Admin"
    )
    rec_user = User.objects.create_user(
        username="ws.reception",
        password="TestStaff!Password1",
        first_name="Rec",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_rec = UserRole.objects.create(
        user=rec_user,
        role=role_rec,
        department=dept_rec,
        valid_from=now - timedelta(hours=1),
        assigned_by=admin_user,
        is_active=True,
    )
    WorkspaceGrant.objects.create(
        user_role=ur_rec,
        workspace=ws_rec,
        valid_from=now - timedelta(hours=1),
        approved_by=admin_user,
    )

    client = APIClient()
    login_res = client.post(
        "/api/v1/auth/login/",
        {
            "username": "ws.reception",
            "password": "TestStaff!Password1",
            "workspace_slug": "reception",
        },
        format="json",
    )
    assert login_res.status_code == 200
    session_cookie = client.cookies[settings.SESSION_COOKIE_NAME].value
    cookie_header = f"{settings.SESSION_COOKIE_NAME}={session_cookie}".encode("ascii")
    assert ws_doc.slug == "doctor"
    connections.close_all()

    async def _run():
        # 1. Public /ws/v1/health/ accepts allowed host and sends zero PHI
        accepted, _, msgs = await _ws_handshake_and_receive(
            "/ws/v1/health/",
            headers=[(b"host", b"127.0.0.1:8000"), (b"origin", b"http://127.0.0.1:8000")],
        )
        assert accepted is True
        assert msgs[0]["event_type"] == "system.ws.connected"

        # 2. Invalid origin rejected by AllowedHostsOriginValidator
        bad_origin_ok, _, _ = await _ws_handshake_and_receive(
            "/ws/v1/health/",
            headers=[(b"host", b"127.0.0.1:8000"), (b"origin", b"https://evil.example")],
        )
        assert bad_origin_ok is False

        # 3. Unauthenticated protected channel rejected with 4401
        unauth_ok, unauth_code, _ = await _ws_handshake_and_receive(
            "/ws/v1/workspace/reception/",
            headers=[(b"host", b"127.0.0.1:8000"), (b"origin", b"http://127.0.0.1:8000")],
        )
        assert unauth_ok is False
        assert unauth_code == 4401

        # 4. Authenticated user authorized for reception connects cleanly
        auth_ok, _, ws_msgs = await _ws_handshake_and_receive(
            "/ws/v1/workspace/reception/",
            headers=[
                (b"host", b"127.0.0.1:8000"),
                (b"origin", b"http://127.0.0.1:8000"),
                (b"cookie", cookie_header),
            ],
        )
        assert auth_ok is True
        assert ws_msgs[0]["event_type"] == "workspace.ws.connected"

        # 5. Authenticated reception user rejected on unauthorized doctor channel (4403)
        wrong_ok, wrong_code, _ = await _ws_handshake_and_receive(
            "/ws/v1/workspace/doctor/",
            headers=[
                (b"host", b"127.0.0.1:8000"),
                (b"origin", b"http://127.0.0.1:8000"),
                (b"cookie", cookie_header),
            ],
        )
        assert wrong_ok is False
        assert wrong_code == 4403

    async_to_sync(_run)()
    connections.close_all()
