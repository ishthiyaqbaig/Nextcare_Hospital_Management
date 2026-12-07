import uuid
from decimal import Decimal

import pytest
from django.contrib import admin as django_admin
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.appointments.test_queue_checkin import (
    _grant_que_permissions,
    _seed_approved_counters,
)
from apps.appointments.tests import _attach_session, seed_appointment_fixtures
from apps.audit.models import AuditEvent
from apps.billing.models import Invoice
from apps.billing.services import consume_billing_charge_requested_event
from apps.billing.tests import _login_client
from apps.iam.models import (
    AccountState,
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
from apps.iam.services import admin_save_workspace_grant
from apps.notifications.models import Notification
from apps.nursing.tests import (
    _checked_in_encounter as _checked_in_nursing_encounter,
)
from apps.nursing.tests import _seed_nursing_staff
from apps.payments.tests import _create_finalized_invoice, _seed_pay_fixtures
from apps.prescriptions.tests import _checked_in_encounter, _seed_rx_fixtures


def _ensure_pharmacy_user_if_needed(rx_fx):
    assert rx_fx["phm_user"] is not None
    assert Workspace.objects.filter(slug="pharmacy").exists()
    assert Role.objects.filter(code="R-06").exists()


@override_settings(DEBUG=True)
@pytest.mark.django_db
def test_bil_charge_ready_and_reconciliation_required_notifications():
    _seed_pay_fixtures()
    bil_user = User.objects.get(username="demo.billing")

    # 1) Valid tariff -> bil.charge_ready
    ready_payload = {
        "event_id": str(uuid.uuid4()),
        "patient_id": str(uuid.uuid4()),
        "encounter_id": None,
        "admission_id": None,
        "source_module": "FR-PAT",
        "source_record_id": str(uuid.uuid4()),
        "charge_key": "cons-opd-gen-ready",
        "service_code": "PAY-PROC-1",
        "description": "SensitivePatient Confidential Diagnosis Fee",
        "quantity": "1.000",
        "unit_price": None,
        "discount_amount": "0.00",
        "tax_code": None,
        "performed_at": timezone.now().isoformat(),
        "ordered_by_user_id": str(uuid.uuid4()),
        "approved_by_user_id": None,
        "idempotency_key": f"bil-chg-ready-{uuid.uuid4()}",
        "correlation_id": str(uuid.uuid4()),
    }
    res_ok = consume_billing_charge_requested_event(ready_payload)
    assert res_ok.status == "processed"

    n_ready = Notification.objects.get(
        recipient_user=bil_user,
        event_type="bil.charge_ready",
        resource_id=res_ok.charge_request.id,
    )
    assert n_ready.workspace_slug == "billing"
    assert "SensitivePatient" not in n_ready.title + n_ready.message
    assert "Confidential Diagnosis" not in n_ready.title + n_ready.message

    # 2) Missing active tariff -> bil.charge_reconciliation_required (HIGH)
    recon_payload = dict(
        ready_payload,
        event_id=str(uuid.uuid4()),
        source_record_id=str(uuid.uuid4()),
        charge_key="missing-tariff-notif",
        service_code="NO-TARIFF-XYZ",
        idempotency_key=f"bil-recon-{uuid.uuid4()}",
    )
    res_rej = consume_billing_charge_requested_event(recon_payload)
    assert res_rej.status == "rejected"

    n_recon = Notification.objects.get(
        recipient_user=bil_user,
        event_type="bil.charge_reconciliation_required",
        resource_id=res_rej.inbox.id,
    )
    assert n_recon.priority == "high"
    assert n_recon.workspace_slug == "billing"


@override_settings(DEBUG=True)
@pytest.mark.django_db
def test_pay_payment_and_refund_lifecycle_notifications_sod_and_zero_phi():
    password = _seed_pay_fixtures()
    bil_client = _login_client("demo.billing", password, "billing")
    fin_client = _login_client("demo.finance", password, "finance")
    bil_user = User.objects.get(username="demo.billing")
    fin_user = User.objects.get(username="demo.finance")

    _, inv, _ = _create_finalized_invoice(bil_client)
    pay_res = bil_client.post(
        "/api/v1/payments/",
        data={
            "invoice_id": inv["id"],
            "amount": "500.00",
            "payment_method": "upi",
            "transaction_reference": "PRIVATE-UPI-REF-7788",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"pay-notif-{uuid.uuid4()}",
    )
    assert pay_res.status_code == 201
    pay_id = uuid.UUID(pay_res.json()["data"]["id"])

    n_pay = Notification.objects.get(
        recipient_user=fin_user,
        event_type="pay.payment_recorded",
        resource_id=pay_id,
    )
    assert n_pay.workspace_slug == "finance"
    assert "PRIVATE-UPI-REF-7788" not in n_pay.title + n_pay.message

    # Refund 1: request -> approve -> complete
    req1 = bil_client.post(
        "/api/v1/payments/refunds/",
        data={
            "payment_id": str(pay_id),
            "amount": "150.00",
            "reason": "Private patient allergy complaint",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"ref-req-1-{uuid.uuid4()}",
    )
    assert req1.status_code == 201
    ref1_id = uuid.UUID(req1.json()["data"]["id"])

    n_req = Notification.objects.get(
        recipient_user=fin_user,
        event_type="pay.refund_requested",
        resource_id=ref1_id,
    )
    assert n_req.priority == "high"
    assert "Private patient allergy" not in n_req.title + n_req.message
    assert not Notification.objects.filter(
        recipient_user=bil_user,
        event_type="pay.refund_requested",
        resource_id=ref1_id,
    ).exists()

    app1 = fin_client.post(
        f"/api/v1/payments/refunds/{ref1_id}/approve/",
        data={},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"ref-app-1-{uuid.uuid4()}",
    )
    assert app1.status_code == 200
    assert Notification.objects.filter(
        recipient_user=bil_user,
        event_type="pay.refund_approved",
        resource_id=ref1_id,
    ).exists()

    comp1 = bil_client.post(
        f"/api/v1/payments/refunds/{ref1_id}/complete/",
        data={"completion_confirmed": True, "refund_method": "cash"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"ref-comp-1-{uuid.uuid4()}",
    )
    assert comp1.status_code == 200
    assert Notification.objects.filter(
        recipient_user=fin_user,
        event_type="pay.refund_completed",
        resource_id=ref1_id,
    ).exists()

    # Refund 2: request -> reject (notifies requestor only)
    req2 = bil_client.post(
        "/api/v1/payments/refunds/",
        data={
            "payment_id": str(pay_id),
            "amount": "100.00",
            "reason": "Duplicate billing inquiry",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"ref-req-2-{uuid.uuid4()}",
    )
    assert req2.status_code == 201
    ref2_id = uuid.UUID(req2.json()["data"]["id"])

    rej2 = fin_client.post(
        f"/api/v1/payments/refunds/{ref2_id}/reject/",
        data={"rejection_reason": "Sensitive dispute detail"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"ref-rej-2-{uuid.uuid4()}",
    )
    assert rej2.status_code == 200
    n_rej = Notification.objects.get(
        recipient_user=bil_user,
        event_type="pay.refund_rejected",
        resource_id=ref2_id,
    )
    assert "Sensitive dispute detail" not in n_rej.title + n_rej.message
    assert not Notification.objects.filter(
        recipient_user=fin_user,
        event_type="pay.refund_rejected",
        resource_id=ref2_id,
    ).exists()
    assert Invoice.objects.get(id=inv["id"]).balance_due == Decimal("150.00")


@pytest.mark.django_db
def test_rx_finalized_notification_targets_pharmacy_zero_phi():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    rx_fx = _seed_rx_fixtures(fx)
    _ensure_pharmacy_user_if_needed(rx_fx)
    _, enc = _checked_in_encounter(fx, hour=10, minute=15, key_suffix="rx-notif")

    doc1 = APIClient()
    _attach_session(doc1, fx["doc_user_1"], fx["doc1_grant"])
    draft = doc1.post(
        "/api/v1/prescriptions/",
        data={
            "encounter_id": str(enc.id),
            "clinical_instructions": "Take with food confidential instruction",
            "items": [
                {
                    "medicine_id": str(rx_fx["med_para"].id),
                    "dose": "500",
                    "dose_unit": "mg",
                    "route": "oral",
                    "frequency": "TID",
                    "duration": 3,
                    "duration_unit": "days",
                }
            ],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"rx-notif-draft-{uuid.uuid4()}",
    )
    assert draft.status_code == 201
    rx_id = uuid.UUID(draft.json()["data"]["id"])

    fin = doc1.post(
        f"/api/v1/prescriptions/{rx_id}/finalize/",
        data={},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"rx-notif-fin-{uuid.uuid4()}",
    )
    assert fin.status_code == 200

    n_rx = Notification.objects.get(
        recipient_user=rx_fx["phm_user"],
        event_type="rx.finalized",
        resource_id=rx_id,
    )
    assert n_rx.workspace_slug == "pharmacy"
    combined = f"{n_rx.title} {n_rx.message}"
    assert fx["patient_1"].first_name not in combined
    assert fx["patient_1"].uhid not in combined
    assert "Paracetamol" not in combined
    assert "Take with food confidential instruction" not in combined
    assert not Notification.objects.filter(
        recipient_user=fx["doc_user_1"],
        event_type="rx.finalized",
        resource_id=rx_id,
    ).exists()


@pytest.mark.django_db
def test_nur_completed_notification_targets_assigned_doctor_zero_phi():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    staff = _seed_nursing_staff(fx)
    _, enc, _ = _checked_in_nursing_encounter(fx, hour=11, minute=15, key_suffix="nur-notif")

    nurse_opd = APIClient()
    _attach_session(nurse_opd, staff["nurse_opd_user"], staff["grant_opd"])
    draft = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={
            "encounter_id": str(enc.id),
            "temperature_c": "38.20",
            "pulse_bpm": 102,
            "escalation_flag": True,
            "observations": "Confidential patient allergy & fever history",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"nur-notif-draft-{uuid.uuid4()}",
    )
    assert draft.status_code == 201
    assmt_id = uuid.UUID(draft.json()["data"]["id"])

    comp = nurse_opd.post(
        f"/api/v1/nursing/assessments/{assmt_id}/complete/",
        data={"handoff_confirmed": True, "handoff_note": "Confidential doctor handoff PHI"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"nur-notif-comp-{uuid.uuid4()}",
    )
    assert comp.status_code == 200

    n_nur = Notification.objects.get(
        recipient_user=fx["doc_user_1"],
        event_type="nur.completed",
        resource_id=assmt_id,
    )
    assert n_nur.workspace_slug == "doctor"
    assert n_nur.priority == "high"
    combined = f"{n_nur.title} {n_nur.message}"
    assert fx["patient_1"].first_name not in combined
    assert fx["patient_1"].uhid not in combined
    assert "38.20" not in combined
    assert "Confidential" not in combined
    assert not Notification.objects.filter(
        recipient_user=staff["peer_doc_user"],
        event_type="nur.completed",
        resource_id=assmt_id,
    ).exists()
    assert not Notification.objects.filter(
        recipient_user=fx["doc_user_2"],
        event_type="nur.completed",
        resource_id=assmt_id,
    ).exists()


@pytest.mark.django_db
def test_iam_grant_changed_authorized_admin_mutation_and_zero_secret_copy():
    fx = seed_appointment_fixtures()
    admin_user = User.objects.create_superuser(
        username="iam.admin.test",
        password="TestPassword123!",
        first_name="IAM",
        last_name="Admin",
    )
    phm_ws, _ = Workspace.objects.get_or_create(
        slug="pharmacy",
        defaults={"portal_index": 8, "name": "Pharmacy", "audience": "staff", "requires_grant": True},
    )
    doc_role = Role.objects.get(code="R-03")
    doc_ur = UserRole.objects.filter(user=fx["doc_user_1"], role=doc_role, is_active=True).first()
    assert doc_ur is not None

    new_grant = WorkspaceGrant(
        user_role=doc_ur,
        workspace=phm_ws,
        valid_from=timezone.now(),
        approved_by=admin_user,
    )

    # Unauthorized non-admin staff cannot invoke authorized IAM mutation path
    with pytest.raises(PermissionDenied):
        admin_save_workspace_grant(
            actor_user=fx["doc_user_1"],
            grant=new_grant,
            change=False,
            active_grant=fx["doc1_grant"],
        )

    # Read-only IAM catalog viewer (R-16 holding FR-IAM:roles:VIEW only) MUST be rejected
    r16_role, _ = Role.objects.get_or_create(
        code="R-16",
        defaults={"name": "IT Administrator"},
    )
    perm_roles_view, _ = Permission.objects.get_or_create(
        module_code="FR-IAM",
        resource_code="roles",
        action=PermissionAction.VIEW,
    )
    RolePermission.objects.get_or_create(
        role=r16_role,
        permission=perm_roles_view,
        scope_type=ScopeType.HOSPITAL,
    )
    adm_ws, _ = Workspace.objects.get_or_create(
        slug="administration",
        defaults={
            "portal_index": 0,
            "name": "Administration",
            "audience": "staff",
            "requires_grant": True,
        },
    )
    it_user = User.objects.create_user(
        username="iam.it.readonly",
        password="TestPassword123!",
        first_name="IT",
        last_name="ReadOnly",
        account_state=AccountState.ACTIVE,
        is_active=True,
        is_staff=True,
    )
    it_ur = UserRole.objects.create(
        user=it_user,
        role=r16_role,
        department=None,
        valid_from=timezone.now(),
        assigned_by=admin_user,
        is_active=True,
    )
    it_grant = WorkspaceGrant.objects.create(
        user_role=it_ur,
        workspace=adm_ws,
        valid_from=timezone.now(),
        approved_by=admin_user,
    )
    with pytest.raises(PermissionDenied):
        admin_save_workspace_grant(
            actor_user=it_user,
            grant=new_grant,
            change=False,
            active_grant=it_grant,
        )
    assert not WorkspaceGrant.objects.filter(user_role=doc_ur, workspace=phm_ws).exists()

    # Non-superuser R-01 holding FR-IAM:users:ADMINISTER_ACCESS can authorize mutations
    r01_role, _ = Role.objects.get_or_create(
        code="R-01",
        defaults={"name": "Hospital Administrator"},
    )
    perm_admin_access, _ = Permission.objects.get_or_create(
        module_code="FR-IAM",
        resource_code="users",
        action=PermissionAction.ADMINISTER_ACCESS,
    )
    RolePermission.objects.get_or_create(
        role=r01_role,
        permission=perm_admin_access,
        scope_type=ScopeType.HOSPITAL,
    )
    r01_user = User.objects.create_user(
        username="iam.r01.delegated",
        password="TestPassword123!",
        first_name="Hospital",
        last_name="Admin",
        account_state=AccountState.ACTIVE,
        is_active=True,
        is_staff=True,
    )
    r01_ur = UserRole.objects.create(
        user=r01_user,
        role=r01_role,
        department=None,
        valid_from=timezone.now(),
        assigned_by=admin_user,
        is_active=True,
    )
    r01_grant = WorkspaceGrant.objects.create(
        user_role=r01_ur,
        workspace=adm_ws,
        valid_from=timezone.now(),
        approved_by=admin_user,
    )
    doc2_ur = UserRole.objects.filter(user=fx["doc_user_2"], role=doc_role, is_active=True).first()
    assert doc2_ur is not None
    r01_created_grant = admin_save_workspace_grant(
        actor_user=r01_user,
        grant=WorkspaceGrant(
            user_role=doc2_ur,
            workspace=phm_ws,
            valid_from=timezone.now(),
            approved_by=r01_user,
        ),
        change=False,
        active_grant=r01_grant,
        version_key="r01-create-1",
    )
    assert Notification.objects.filter(
        recipient_user=fx["doc_user_2"],
        event_type="iam.grant_changed",
        resource_id=r01_created_grant.id,
    ).exists()

    # Authorized Django ModelAdmin save_model creates grant -> emits iam.grant_changed (workspace_slug="")
    rf = RequestFactory()
    admin_req = rf.post("/admin/iam/workspacegrant/add/")
    admin_req.user = admin_user
    admin_req.META["HTTP_USER_AGENT"] = "pytest"
    grant_admin = django_admin.site._registry[WorkspaceGrant]
    grant_admin.save_model(admin_req, new_grant, form=None, change=False)

    created_notif = Notification.objects.get(
        recipient_user=fx["doc_user_1"],
        event_type="iam.grant_changed",
        resource_id=new_grant.id,
    )
    assert created_notif.workspace_slug == ""
    assert created_notif.title == "Workspace access updated"
    lowered = f"{created_notif.title} {created_notif.message}".lower()
    for secret_word in ("password", "secret", "csrf", "nc_session_token"):
        assert secret_word not in lowered
    assert AuditEvent.objects.filter(
        action="iam.grant_granted",
        resource_type="WorkspaceGrant",
        resource_id=new_grant.id,
    ).exists()

    # Revoking the secondary grant while doctor stays ACTIVE emits revocation notification
    admin_save_workspace_grant(
        actor_user=admin_user,
        grant=new_grant,
        change=True,
        revoke=True,
        version_key="revoke-v1",
    )
    assert Notification.objects.filter(
        recipient_user=fx["doc_user_1"],
        event_type="iam.grant_changed",
        resource_id=new_grant.id,
    ).count() == 2

    # Replay with exact same version_key stays idempotent
    admin_save_workspace_grant(
        actor_user=admin_user,
        grant=new_grant,
        change=True,
        revoke=True,
        version_key="revoke-v1",
    )
    assert Notification.objects.filter(
        recipient_user=fx["doc_user_1"],
        event_type="iam.grant_changed",
        resource_id=new_grant.id,
    ).count() == 2

    # UserAdmin state transition safely audits and skips delivery when account becomes SUSPENDED
    user_admin = django_admin.site._registry[User]
    fx["doc_user_2"].account_state = AccountState.SUSPENDED
    user_admin.save_model(admin_req, fx["doc_user_2"], form=None, change=True)
    assert AuditEvent.objects.filter(
        action="iam.user_state_changed",
        resource_type="User",
        resource_id=fx["doc_user_2"].id,
    ).exists()
    assert not Notification.objects.filter(
        recipient_user=fx["doc_user_2"],
        event_type="iam.grant_changed",
        resource_id=fx["doc_user_2"].id,
    ).exists()
