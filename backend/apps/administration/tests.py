import asyncio
import json
import re
import threading
from datetime import timedelta

import pytest
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.management import call_command
from django.db import connections, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import (
    Department,
    DocumentNumberSequence,
)
from apps.administration.services import allocate_uhid
from apps.audit.models import AuditEvent, AuditOutcome
from apps.iam.management.commands.seed_demo import _resolve_dev_password
from apps.iam.models import (
    AccountState,
    IdentityType,
    Role,
    RolePermission,
    ScopeType,
    User,
    UserRole,
    UserSession,
    Workspace,
    WorkspaceGrant,
)
from apps.iam.services import active_grants_for_user, has_scoped_permission
from config.asgi import application


def _login_client(username: str, workspace_slug: str, password: str = "NextCareDev!2026") -> APIClient:
    client = APIClient()
    res = client.post(
        "/api/v1/auth/login/",
        {
            "username": username,
            "password": password,
            "workspace_slug": workspace_slug,
        },
        format="json",
    )
    assert res.status_code == 200, res.content
    return client


@pytest.mark.django_db(transaction=True)
def test_concurrent_uhid_allocation_and_rollback_non_reuse():
    DocumentNumberSequence.objects.get_or_create(
        document_type="UHID",
        financial_year="2026-27",
        defaults={"prefix": "NC", "current_value": 1000, "padding_length": 6},
    )

    barrier = threading.Barrier(2)
    results_1: list[str] = []
    results_2: list[str] = []

    def worker(target_list: list[str]):
        connections.close_all()
        try:
            barrier.wait(timeout=5)
            for _ in range(5):
                target_list.append(allocate_uhid())
        finally:
            connections.close_all()

    t1 = threading.Thread(target=worker, args=(results_1,))
    t2 = threading.Thread(target=worker, args=(results_2,))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    all_uhids = results_1 + results_2
    assert len(all_uhids) == 10
    assert len(set(all_uhids)) == 10
    for uhid in all_uhids:
        assert re.fullmatch(r"NC-\d{4}-\d{6}", uhid), uhid

    seq_before = DocumentNumberSequence.objects.get(
        document_type="UHID", financial_year="2026-27"
    ).current_value
    assert seq_before == 1010

    # Rollback inside enclosing transaction must NOT permanently consume a sequence bump
    with pytest.raises(RuntimeError), transaction.atomic():
        allocate_uhid()
        raise RuntimeError("Simulated registration rollback")

    seq_after = DocumentNumberSequence.objects.get(
        document_type="UHID", financial_year="2026-27"
    ).current_value
    assert seq_after == 1010


@pytest.mark.db
@override_settings(DEBUG=True)
def test_fr_adm_and_fr_iam_17_endpoints_rbac_and_audit(db):
    call_command("seed_demo")

    # Add synthetic R-16 IT Admin, R-15 Auditor, R-12 HR, and R-11 Cashier accounts for negative/positive matrix checks
    admin_user = User.objects.get(username="demo.admin")
    roles = {r.code: r for r in Role.objects.all()}
    workspaces = {w.slug: w for w in Workspace.objects.all()}
    dept_adm = Department.objects.get(code="ADM")
    dept_opd = Department.objects.get(code="OPD-GEN")
    now = timezone.now()

    extra_users = []
    for uname, rcode, ws_slug, dept in [
        ("test.itadmin", "R-16", "administration", None),
        ("test.auditor", "R-15", "management", None),
        ("test.hr", "R-12", "hrms", None),
        ("test.cashier", "R-11", "finance", None),
    ]:
        u = User.objects.create_user(
            username=uname,
            password="NextCareDev!2026",
            identity_type=IdentityType.STAFF,
            account_state=AccountState.ACTIVE,
            is_active=True,
        )
        ur = UserRole.objects.create(
            user=u,
            role=roles[rcode],
            department=dept,
            valid_from=now - timedelta(hours=1),
            assigned_by=admin_user,
            is_active=True,
        )
        WorkspaceGrant.objects.create(
            user_role=ur,
            workspace=workspaces[ws_slug],
            valid_from=now - timedelta(hours=1),
            approved_by=admin_user,
        )
        extra_users.append(u)

    demo_pw = _resolve_dev_password(settings.REPO_ROOT)
    admin_client = _login_client("demo.admin", "administration", password=demo_pw)
    it_client = _login_client("test.itadmin", "administration")
    rec_client = _login_client("demo.reception", "reception", password=demo_pw)
    doc_client = _login_client("demo.doctor", "doctor", password=demo_pw)
    bil_client = _login_client("demo.billing", "billing", password=demo_pw)
    hr_client = _login_client("test.hr", "hrms")
    aud_client = _login_client("test.auditor", "management")
    cash_client = _login_client("test.cashier", "finance")
    pat_client = _login_client("demo.patient", "patient", password=demo_pw)

    # 1. Specializations: GET + POST + RBAC
    spec_res = it_client.post(
        "/api/v1/admin/specializations/",
        {"code": "CARDIO", "name": "Cardiology"},
        format="json",
    )
    assert spec_res.status_code == 201
    cardio_id = spec_res.data["data"]["id"]
    assert rec_client.get("/api/v1/admin/specializations/?search=CARDIO").status_code == 200
    assert rec_client.post(
        "/api/v1/admin/specializations/", {"code": "X", "name": "Nope"}, format="json"
    ).status_code == 403
    assert pat_client.get("/api/v1/admin/specializations/").status_code == 403

    # 2. Departments: GET (R-01, R-16, R-05, R-03, R-10, R-12 allowed; R-14 403) + POST + PATCH (code immutable)
    dept_post = admin_client.post(
        "/api/v1/admin/departments/",
        {
            "code": "CARD",
            "name": "Cardiology OPD",
            "is_clinical": True,
            "allows_appointments": True,
            "specialization_ids": [cardio_id],
        },
        format="json",
    )
    assert dept_post.status_code == 201
    card_id = dept_post.data["data"]["id"]
    assert dept_post.data["data"]["specializations"][0]["code"] == "CARDIO"
    assert (
        AuditEvent.objects.filter(
            module_code="FR-ADM", action="adm.department.created", resource_id=card_id
        ).count()
        == 1
    )

    # Duplicate code rejected 400
    assert (
        admin_client.post(
            "/api/v1/admin/departments/",
            {"code": "CARD", "name": "Duplicate"},
            format="json",
        ).status_code
        == 400
    )

    # PATCH with immutable `code` rejected 400; valid PATCH succeeds + records before/after snapshots
    assert (
        admin_client.patch(
            f"/api/v1/admin/departments/{card_id}/",
            {"code": "MUTATED"},
            format="json",
        ).status_code
        == 400
    )
    dept_patch = it_client.patch(
        f"/api/v1/admin/departments/{card_id}/",
        {"name": "Cardiology & Cath Clinic"},
        format="json",
    )
    assert dept_patch.status_code == 200
    assert dept_patch.data["data"]["name"] == "Cardiology & Cath Clinic"
    audit_upd = AuditEvent.objects.get(
        module_code="FR-ADM", action="adm.department.updated", resource_id=card_id
    )
    assert audit_upd.before_snapshot["name"] == "Cardiology OPD"
    assert audit_upd.after_snapshot["name"] == "Cardiology & Cath Clinic"

    for allowed_client in (rec_client, doc_client, bil_client, hr_client):
        r = allowed_client.get("/api/v1/admin/departments/?active_only=true&search=CARD")
        assert r.status_code == 200
        assert r.data["meta"]["pagination"]["count"] == 1
    assert pat_client.get("/api/v1/admin/departments/").status_code == 403
    assert hr_client.post("/api/v1/admin/departments/", {"code": "X", "name": "Y"}, format="json").status_code == 403

    # 3. Service Catalog: GET + POST + PATCH (service_code immutable)
    svc_post = admin_client.post(
        "/api/v1/admin/service-catalog/",
        {
            "service_code": "REG-OPD-CARD",
            "name": "OPD Card Registration",
            "service_category": "REGISTRATION",
            "department_id": dept_adm.id,
        },
        format="json",
    )
    assert svc_post.status_code == 201
    reg_svc_id = svc_post.data["data"]["id"]
    assert (
        admin_client.patch(
            f"/api/v1/admin/service-catalog/{reg_svc_id}/",
            {"service_code": "OTHER"},
            format="json",
        ).status_code
        == 400
    )
    assert (
        admin_client.patch(
            f"/api/v1/admin/service-catalog/{reg_svc_id}/",
            {"tax_code": "EXEMPT"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        bil_client.get(
            f"/api/v1/admin/service-catalog/?department_id={dept_opd.id}"
        ).status_code
        == 200
    )
    assert (
        bil_client.get("/api/v1/admin/service-catalog/?department_id=not-uuid").status_code
        == 400
    )
    assert pat_client.get("/api/v1/admin/service-catalog/").status_code == 403

    # 4. Tariffs: GET / POST (R-01 only, R-16 403!) / PATCH / resolve (0.00 free vs 422 missing)
    # R-16 cannot write tariffs (R-01 only)
    assert (
        it_client.post(
            "/api/v1/admin/tariffs/",
            {
                "service_id": reg_svc_id,
                "payer_category": "SELF_PAY",
                "unit_price": "50.00",
                "effective_from": now.isoformat(),
            },
            format="json",
        ).status_code
        == 403
    )

    # Unconfigured tariff returns 422 TARIFF_NOT_CONFIGURED (never defaults to 0.00)
    missing_tariff = bil_client.get(
        "/api/v1/admin/tariffs/resolve/?service_code=REG-OPD-CARD&payer_category=SELF_PAY"
    )
    assert missing_tariff.status_code == 422
    assert missing_tariff.data["error"]["code"] == "TARIFF_NOT_CONFIGURED"

    # Negative unit_price fails 400
    assert (
        admin_client.post(
            "/api/v1/admin/tariffs/",
            {
                "service_id": reg_svc_id,
                "payer_category": "SELF_PAY",
                "unit_price": "-10.00",
                "effective_from": now.isoformat(),
            },
            format="json",
        ).status_code
        == 400
    )

    # Create explicit 0.00 free tariff -> resolves cleanly as "0.00" INR
    free_tariff = admin_client.post(
        "/api/v1/admin/tariffs/",
        {
            "service_id": reg_svc_id,
            "payer_category": "SELF_PAY",
            "unit_price": "0.00",
            "effective_from": (now - timedelta(days=1)).isoformat(),
        },
        format="json",
    )
    assert free_tariff.status_code == 201
    tariff_id = free_tariff.data["data"]["id"]

    resolved_free = bil_client.get(
        "/api/v1/admin/tariffs/resolve/?service_code=REG-OPD-CARD&payer_category=SELF_PAY"
    )
    assert resolved_free.status_code == 200
    assert resolved_free.data["data"]["unit_price"] == "0.00"
    assert resolved_free.data["data"]["currency"] == "INR"
    assert cash_client.get(
        "/api/v1/admin/tariffs/resolve/?service_code=REG-OPD-CARD"
    ).status_code == 200
    # R-05 allowed on GET /tariffs/ preview but DENIED 403 on /tariffs/resolve/
    assert rec_client.get("/api/v1/admin/tariffs/").status_code == 200
    assert (
        rec_client.get(
            "/api/v1/admin/tariffs/resolve/?service_code=REG-OPD-CARD"
        ).status_code
        == 403
    )
    assert doc_client.get("/api/v1/admin/tariffs/").status_code == 403
    assert pat_client.get("/api/v1/admin/tariffs/").status_code == 403

    # Patch tariff price to 50.00
    tariff_patch = admin_client.patch(
        f"/api/v1/admin/tariffs/{tariff_id}/",
        {"unit_price": "50.00"},
        format="json",
    )
    assert tariff_patch.status_code == 200
    assert tariff_patch.data["data"]["unit_price"] == "50.00"

    # Unknown service code -> 404
    assert (
        bil_client.get("/api/v1/admin/tariffs/resolve/?service_code=DOES-NOT-EXIST").status_code
        == 404
    )

    # 5. Document Sequences: GET / POST / PATCH (decrement/rollback blocked)
    assert it_client.get("/api/v1/admin/document-sequences/").status_code == 200
    assert bil_client.get("/api/v1/admin/document-sequences/").status_code == 403
    seq_post = admin_client.post(
        "/api/v1/admin/document-sequences/",
        {
            "document_type": "OT_BOOKING",
            "prefix": "OT",
            "financial_year": "2026-27",
            "current_value": 100,
            "padding_length": 6,
        },
        format="json",
    )
    assert seq_post.status_code == 201
    seq_id = seq_post.data["data"]["id"]
    # Decrement / rollback MUST fail 400
    assert (
        admin_client.patch(
            f"/api/v1/admin/document-sequences/{seq_id}/",
            {"current_value": 5},
            format="json",
        ).status_code
        == 400
    )
    seq_patch = it_client.patch(
        f"/api/v1/admin/document-sequences/{seq_id}/",
        {"prefix": "OTB", "padding_length": 7},
        format="json",
    )
    assert seq_patch.status_code == 200
    assert seq_patch.data["data"]["prefix"] == "OTB"
    assert seq_patch.data["data"]["padding_length"] == 7

    # 6. FR-IAM Catalog: R-01, R-15, R-16 allowed; R-05/R-03/R-10/R-14 403 + denied AuditEvent
    for iam_client in (admin_client, aud_client, it_client):
        roles_res = iam_client.get("/api/v1/iam/roles/?page_size=20")
        assert roles_res.status_code == 200
        assert roles_res.data["meta"]["pagination"]["count"] == 16
        perms_res = iam_client.get("/api/v1/iam/permissions/?module_code=FR-ADM")
        assert perms_res.status_code == 200
        assert perms_res.data["meta"]["pagination"]["count"] >= 5

    denied_before = AuditEvent.objects.filter(outcome=AuditOutcome.DENIED).count()
    for denied_client in (rec_client, doc_client, bil_client, pat_client):
        res_403 = denied_client.get("/api/v1/iam/roles/")
        assert res_403.status_code == 403
        assert res_403.data["error"]["code"] == "AUTH_PERMISSION_DENIED"
    assert AuditEvent.objects.filter(outcome=AuditOutcome.DENIED).count() >= denied_before + 4


@pytest.mark.db
@override_settings(DEBUG=True)
def test_cr05_r05_hospital_scope_and_r03_department_isolation(db):
    call_command("seed_demo")

    # Zero legacy DEPARTMENT bindings should remain for R-05 on FR-PAT / FR-APT / FR-QUE / FR-ADM
    assert (
        RolePermission.objects.filter(
            role__code="R-05",
            permission__module_code__in=["FR-PAT", "FR-APT", "FR-QUE", "FR-ADM"],
            scope_type=ScopeType.DEPARTMENT,
        ).count()
        == 0
    )

    rec_user = User.objects.get(username="demo.reception")
    rec_grant = active_grants_for_user(rec_user).filter(workspace__slug="reception").first()
    doc_user = User.objects.get(username="demo.doctor")
    doc_grant = active_grants_for_user(doc_user).filter(workspace__slug="doctor").first()

    dept_opd = Department.objects.get(code="OPD-GEN")
    dept_emer = Department.objects.get(code="EMER")

    # R-05 has HOSPITAL scope on PAT / APT / QUE across departments (e.g. OPD-GEN),
    # while still DENIED on FR-OPD, FR-BIL, FR-IAM, FR-PAY
    for mod, res, act in [
        ("FR-PAT", "patient", "view"),
        ("FR-PAT", "patient", "create"),
        ("FR-PAT", "patient", "update"),
        ("FR-APT", "appointment", "create"),
        ("FR-APT", "appointment", "cancel"),
        ("FR-QUE", "queue_token", "create"),
        ("FR-ADM", "master_data", "view"),
    ]:
        assert has_scoped_permission(
            rec_user,
            rec_grant,
            module_code=mod,
            resource_code=res,
            action=act,
            department_id=dept_opd.id,
        )

    for forbidden in [
        ("FR-OPD", "encounter", "create"),
        ("FR-BIL", "invoice", "create"),
        ("FR-IAM", "users", "administer_access"),
        ("FR-PAY", "payment", "create"),
    ]:
        assert not has_scoped_permission(
            rec_user,
            rec_grant,
            module_code=forbidden[0],
            resource_code=forbidden[1],
            action=forbidden[2],
            department_id=dept_opd.id,
        )

    # R-03 remains strictly DEPARTMENT scoped (allowed on OPD-GEN, denied on EMER)
    assert has_scoped_permission(
        doc_user,
        doc_grant,
        module_code="FR-OPD",
        resource_code="encounter",
        action="create",
        department_id=dept_opd.id,
    )
    assert not has_scoped_permission(
        doc_user,
        doc_grant,
        module_code="FR-OPD",
        resource_code="encounter",
        action="create",
        department_id=dept_emer.id,
    )


async def _drive_ws_session(
    path: str,
    *,
    headers: list[tuple[bytes, bytes]],
    query_string: bytes = b"",
    on_connected=None,
) -> tuple[bool, int | None, list[dict]]:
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
        "query_string": query_string,
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
        "subprotocols": [],
    }
    task = asyncio.create_task(application(scope, receive, send))
    await asyncio.sleep(0.15)
    if on_connected is not None and accepted:
        await on_connected()
        await asyncio.sleep(0.25)
    await incoming.put({"type": "websocket.disconnect", "code": 1000})
    try:
        await asyncio.wait_for(task, timeout=2.5)
    except TimeoutError:
        task.cancel()
    return accepted, close_code, sent


@pytest.mark.django_db(transaction=True)
@override_settings(DEBUG=True)
def test_websocket_department_scope_zero_phi_and_mid_session_revocation():
    call_command("seed_demo")
    dept_opd = Department.objects.get(code="OPD-GEN")
    dept_emer = Department.objects.get(code="EMER")
    doc_user = User.objects.get(username="demo.doctor")

    demo_pw = _resolve_dev_password(settings.REPO_ROOT)
    client = _login_client("demo.doctor", "doctor", password=demo_pw)
    session_cookie = client.cookies[settings.SESSION_COOKIE_NAME].value
    cookie_header = f"{settings.SESSION_COOKIE_NAME}={session_cookie}".encode("ascii")
    headers = [
        (b"host", b"127.0.0.1:8000"),
        (b"origin", b"http://127.0.0.1:8000"),
        (b"cookie", cookie_header),
    ]
    connections.close_all()

    async def _run():
        # 1. Invalid or cross-department ?department_id= rejected with 4403
        acc_bad, code_bad, _ = await _drive_ws_session(
            "/ws/v1/workspace/doctor/",
            headers=headers,
            query_string=b"department_id=not-a-uuid",
        )
        assert not acc_bad and code_bad == 4403

        acc_wrong_dept, code_wrong_dept, _ = await _drive_ws_session(
            "/ws/v1/workspace/doctor/",
            headers=headers,
            query_string=f"department_id={dept_emer.id}".encode("ascii"),
        )
        assert not acc_wrong_dept and code_wrong_dept == 4403

        # 2. Authorized department connects + zero-PHI sanitization strips PHI keys
        layer = get_channel_layer()

        async def _send_events():
            await layer.group_send(
                "workspace_doctor",
                {
                    "type": "workspace_event",
                    "event_type": "queue.token.called",
                    "schema_version": 1,
                    "workspace_slug": "doctor",
                    "department_id": str(dept_opd.id),
                    "entity_type": "QueueToken",
                    "entity_id": "tok-123",
                    "patient_name": "MUST NEVER LEAK",
                    "phone": "9999999999",
                    "clinical_notes": "PRIVATE",
                },
            )
            await asyncio.sleep(0.15)
            # Revoke session mid-connection; next workspace_event must close with 4403
            await asyncio.to_thread(
                lambda: UserSession.objects.filter(
                    user=doc_user, revoked_at__isnull=True
                ).update(
                    revoked_at=timezone.now(), revoked_reason="security_revoke"
                )
            )
            await layer.group_send(
                "workspace_doctor",
                {
                    "type": "workspace_event",
                    "event_type": "queue.token.recalled",
                    "schema_version": 1,
                    "workspace_slug": "doctor",
                },
            )

        acc_ok, code_after_revoke, msgs = await _drive_ws_session(
            "/ws/v1/workspace/doctor/",
            headers=headers,
            query_string=f"department_id={dept_opd.id}".encode("ascii"),
            on_connected=_send_events,
        )
        assert acc_ok is True
        assert code_after_revoke == 4403
        assert len(msgs) == 2
        assert msgs[0]["event_type"] == "workspace.ws.connected"
        assert msgs[1]["event_type"] == "queue.token.called"
        for phi_key in ("patient_name", "phone", "clinical_notes"):
            assert phi_key not in msgs[1]

    async_to_sync(_run)()
    connections.close_all()
