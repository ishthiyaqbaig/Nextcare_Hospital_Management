import json
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import Department, ServiceCatalog, Tariff
from apps.audit.models import AuditEvent, AuditOutcome
from apps.billing.models import BillingChargeRequest, BillingChargeStatus, Invoice
from apps.billing.services import consume_billing_charge_requested_event
from apps.iam.management.commands.seed_demo import _resolve_dev_password
from apps.iam.models import (
    AccountState,
    IdentityType,
    PortalAudience,
    Role,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)
from apps.integration.models import InboxStatus, IntegrationInbox


def _seed_dev_users(settings_root):
    call_command("seed_demo")
    password = _resolve_dev_password(settings_root)
    admin_user = User.objects.get(username="demo.admin")
    now = timezone.now()

    fin_dept = Department.objects.filter(code="BIL").first()
    mgmt_dept = Department.objects.filter(code="ADM").first()

    # Ensure finance (R-11) & management (R-15) synthetic read users exist for RBAC matrix
    fin_ws, _ = Workspace.objects.get_or_create(
        slug="finance",
        defaults={
            "portal_index": 16,
            "name": "Finance",
            "audience": PortalAudience.STAFF,
            "is_enabled": True,
        },
    )
    mgmt_ws, _ = Workspace.objects.get_or_create(
        slug="management",
        defaults={
            "portal_index": 0,
            "name": "Management",
            "audience": PortalAudience.STAFF,
            "is_enabled": True,
        },
    )

    extra_specs = [
        ("test.cashier", "Test", "Cashier", "R-11", fin_dept, fin_ws),
        ("test.auditor", "Test", "Auditor", "R-15", mgmt_dept, mgmt_ws),
    ]
    for username, first_name, last_name, role_code, dept, ws in extra_specs:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "identity_type": IdentityType.STAFF,
                "account_state": AccountState.ACTIVE,
                "is_active": True,
            },
        )
        if created:
            user.set_password(password)
            user.save(update_fields=["password"])
        role = Role.objects.get(code=role_code)
        ur, _ = UserRole.objects.get_or_create(
            user=user,
            role=role,
            department=dept,
            defaults={"valid_from": now, "assigned_by": admin_user, "is_active": True},
        )
        if not WorkspaceGrant.objects.filter(
            user_role=ur, workspace=ws, revoked_at__isnull=True
        ).exists():
            WorkspaceGrant.objects.create(
                user_role=ur, workspace=ws, valid_from=now, approved_by=admin_user
            )
    return password


def _login_client(username: str, password: str, workspace_slug: str) -> APIClient:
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


def _json_post(
    client: APIClient,
    url: str,
    payload: dict,
    *,
    idempotency_key: str | None = None,
):
    headers = {}
    if idempotency_key is not None:
        headers["HTTP_IDEMPOTENCY_KEY"] = idempotency_key
    return client.post(
        url,
        data=json.dumps(payload),
        content_type="application/json",
        **headers,
    )


@override_settings(DEBUG=True)
@pytest.mark.django_db
def test_fr_bil_rbac_matrix_and_denial_audit(settings):
    password = _seed_dev_users(settings.REPO_ROOT)

    anon = APIClient()
    assert anon.get("/api/v1/billing/charges/").status_code == 401
    assert anon.get("/api/v1/billing/invoices/").status_code == 401

    billing_client = _login_client("demo.billing", password, "billing")
    cashier_client = _login_client("test.cashier", password, "finance")
    auditor_client = _login_client("test.auditor", password, "management")
    admin_client = _login_client("demo.admin", password, "administration")
    reception_client = _login_client("demo.reception", password, "reception")
    doctor_client = _login_client("demo.doctor", password, "doctor")
    patient_client = _login_client("demo.patient", password, "patient")

    # R-10, R-11, R-15 can read charges and invoices
    for read_client in (billing_client, cashier_client, auditor_client):
        assert read_client.get("/api/v1/billing/charges/").status_code == 200
        assert read_client.get("/api/v1/billing/invoices/").status_code == 200

    # R-10 and R-01 can read reconciliation rejected queue; R-11/R-15 denied
    assert billing_client.get("/api/v1/billing/reconciliation/rejected/").status_code == 200
    assert admin_client.get("/api/v1/billing/reconciliation/rejected/").status_code == 200
    assert cashier_client.get("/api/v1/billing/reconciliation/rejected/").status_code == 403
    assert auditor_client.get("/api/v1/billing/reconciliation/rejected/").status_code == 403

    # R-01 denied on billing charges/invoices workspace-scoped endpoints
    assert admin_client.get("/api/v1/billing/charges/").status_code == 403
    assert admin_client.get("/api/v1/billing/invoices/").status_code == 403

    # R-05, R-03, R-14 strictly denied everywhere with AUTH_PERMISSION_DENIED + AuditEvent
    for denied_client in (reception_client, doctor_client, patient_client):
        res_c = denied_client.get("/api/v1/billing/charges/")
        assert res_c.status_code == 403
        assert res_c.json()["error"]["code"] == "AUTH_PERMISSION_DENIED"
        assert denied_client.get("/api/v1/billing/invoices/").status_code == 403
        assert (
            denied_client.get("/api/v1/billing/reconciliation/rejected/").status_code
            == 403
        )

    assert (
        AuditEvent.objects.filter(
            module_code="FR-BIL",
            action="auth.permission_denied",
            outcome=AuditOutcome.DENIED,
        ).count()
        >= 9
    )

    # R-11 cashier cannot create charges or draft invoices (403)
    sample_charge_body = {
        "patient_id": str(uuid.uuid4()),
        "source_module": "FR-BIL",
        "source_record_id": str(uuid.uuid4()),
        "charge_key": "manual-test",
        "service_code": "CONS-OPD-GEN",
        "quantity": "1.000",
        "performed_at": timezone.now().isoformat(),
    }
    assert (
        _json_post(
            cashier_client,
            "/api/v1/billing/charges/",
            sample_charge_body,
            idempotency_key=f"cashier-{uuid.uuid4()}",
        ).status_code
        == 403
    )


@override_settings(DEBUG=True)
@pytest.mark.django_db
def test_manual_charge_idempotency_canonical_charge_key_and_tariffs(settings):
    password = _seed_dev_users(settings.REPO_ROOT)
    billing_client = _login_client("demo.billing", password, "billing")
    dept = Department.objects.get(code="BIL")

    # Seed explicit 0.00 free service, inactive service, and expired service tariff
    free_svc = ServiceCatalog.objects.create(
        service_code="FREE-VACC-COUNSEL",
        name="Free Counseling",
        service_category="CONSULTATION",
        department=dept,
        is_active=True,
    )
    Tariff.objects.create(
        service=free_svc,
        payer_category="SELF_PAY",
        unit_price=Decimal("0.00"),
        effective_from=timezone.now() - timedelta(days=1),
        is_active=True,
    )

    no_tariff_svc = ServiceCatalog.objects.create(
        service_code="NO-TARIFF-SVC",
        name="Unpriced Procedure",
        service_category="PROCEDURE",
        department=dept,
        is_active=True,
    )
    Tariff.objects.create(
        service=no_tariff_svc,
        payer_category="SELF_PAY",
        unit_price=Decimal("200.00"),
        effective_from=timezone.now() - timedelta(days=10),
        effective_to=timezone.now() - timedelta(days=2),
        is_active=True,
    )

    patient_id = str(uuid.uuid4())
    src_id = str(uuid.uuid4())
    now_iso = timezone.now().isoformat()

    # Missing & invalid Idempotency-Key
    base_payload = {
        "patient_id": patient_id,
        "source_module": "FR-BIL",
        "source_record_id": src_id,
        "charge_key": "opd-manual-1",
        "service_code": "CONS-OPD-GEN",
        "quantity": "1.000",
        "performed_at": now_iso,
        "unit_price": "1.00",  # Client price spoof MUST be ignored
    }
    no_key_res = _json_post(billing_client, "/api/v1/billing/charges/", base_payload)
    assert no_key_res.status_code == 400
    assert no_key_res.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"

    bad_key_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        base_payload,
        idempotency_key="   ",
    )
    assert bad_key_res.status_code == 400
    assert bad_key_res.json()["error"]["code"] == "IDEMPOTENCY_KEY_INVALID"

    # Noncanonical charge_key variants must be rejected without silent repair
    for bad_ck in ("", " opd-manual-1", "OPD-MANUAL-1", "opd/bad", "a" * 81):
        bad_payload = dict(base_payload, charge_key=bad_ck)
        r = _json_post(
            billing_client,
            "/api/v1/billing/charges/",
            bad_payload,
            idempotency_key=f"bad-ck-{uuid.uuid4()}",
        )
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    # Create charge -> 201, authoritative 500.00 unit price overrides spoofed "1.00"
    idem_key = f"chg-{uuid.uuid4()}"
    created_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        base_payload,
        idempotency_key=idem_key,
    )
    assert created_res.status_code == 201, created_res.content
    charge_data = created_res.json()["data"]
    assert charge_data["unit_price"] == "500.00"
    assert charge_data["net_amount"] == "500.00"
    assert charge_data["charge_key"] == "opd-manual-1"

    # Exact idempotent replay -> 200 and zero duplicate charge rows
    replay_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        base_payload,
        idempotency_key=idem_key,
    )
    assert replay_res.status_code == 200
    assert replay_res.json()["data"]["id"] == charge_data["id"]

    # Same Idempotency-Key + different payload -> 409 IDEMPOTENCY_PAYLOAD_CONFLICT
    conflict_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        dict(base_payload, quantity="2.000"),
        idempotency_key=idem_key,
    )
    assert conflict_res.status_code == 409
    assert conflict_res.json()["error"]["code"] == "IDEMPOTENCY_PAYLOAD_CONFLICT"

    # Distinct Idempotency-Key + same (source_module, source_record_id, charge_key) -> 409 DUPLICATE_SOURCE_CHARGE
    dup_source_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        base_payload,
        idempotency_key=f"dup-src-{uuid.uuid4()}",
    )
    assert dup_source_res.status_code == 409
    assert dup_source_res.json()["error"]["code"] == "DUPLICATE_SOURCE_CHARGE"

    # Free explicit 0.00 tariff -> 201 cleanly
    free_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        dict(
            base_payload,
            charge_key="free-counsel",
            service_code="FREE-VACC-COUNSEL",
        ),
        idempotency_key=f"free-{uuid.uuid4()}",
    )
    assert free_res.status_code == 201
    assert free_res.json()["data"]["unit_price"] == "0.00"

    # Expired / missing tariff -> 422 TARIFF_NOT_CONFIGURED (never silent 0.00)
    missing_tariff_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        dict(
            base_payload,
            charge_key="expired-proc",
            service_code="NO-TARIFF-SVC",
        ),
        idempotency_key=f"notariff-{uuid.uuid4()}",
    )
    assert missing_tariff_res.status_code == 422
    assert missing_tariff_res.json()["error"]["code"] == "TARIFF_NOT_CONFIGURED"

    assert AuditEvent.objects.filter(
        module_code="FR-BIL",
        action="billing.charge.created",
        outcome=AuditOutcome.SUCCESS,
    ).count() == 2


@override_settings(DEBUG=True)
@pytest.mark.django_db
def test_reconciliation_queue_and_api_replay_workflow(settings):
    password = _seed_dev_users(settings.REPO_ROOT)
    admin_client = _login_client("demo.admin", password, "administration")
    billing_client = _login_client("demo.billing", password, "billing")
    dept = Department.objects.get(code="REC")

    reg_svc = ServiceCatalog.objects.create(
        service_code="REG-OPD-CARD",
        name="Synthetic OPD Registration Card",
        service_category="REGISTRATION",
        department=dept,
        is_active=True,
    )

    src_id = uuid.uuid4()
    ev_id = uuid.uuid4()
    event_payload = {
        "event_id": str(ev_id),
        "source_module": "FR-PAT",
        "source_record_id": str(src_id),
        "charge_key": "reg-card",
        "patient_id": str(src_id),
        "encounter_id": None,
        "admission_id": None,
        "service_code": "REG-OPD-CARD",
        "description": "Synthetic Registration Fee",
        "quantity": "1.000",
        "unit_price": None,
        "discount_amount": "0.00",
        "tax_code": None,
        "performed_at": timezone.now().isoformat(),
        "ordered_by_user_id": str(uuid.uuid4()),
        "approved_by_user_id": None,
        "idempotency_key": f"pat-reg-{src_id}",
        "correlation_id": str(uuid.uuid4()),
    }
    rejected = consume_billing_charge_requested_event(event_payload)
    assert rejected.status == "rejected"
    assert rejected.reason_code == "TARIFF_NOT_CONFIGURED"

    # Rejected row appears on reconciliation endpoint
    list_res = admin_client.get(
        "/api/v1/billing/reconciliation/rejected/?source_module=FR-PAT"
    )
    assert list_res.status_code == 200
    rows = list_res.json()["data"]
    assert any(r["inbox_id"] == str(rejected.inbox.id) for r in rows)

    # Replay before tariff exists -> 422 TARIFF_NOT_CONFIGURED
    replay_url = f"/api/v1/billing/reconciliation/inbox/{rejected.inbox.id}/replay/"
    fail_replay = _json_post(
        admin_client,
        replay_url,
        {},
        idempotency_key=f"rep-fail-{uuid.uuid4()}",
    )
    assert fail_replay.status_code == 422
    assert fail_replay.json()["error"]["code"] == "TARIFF_NOT_CONFIGURED"

    # Configure tariff now, then replay as R-10 with fresh key -> 200
    Tariff.objects.create(
        service=reg_svc,
        payer_category="SELF_PAY",
        unit_price=Decimal("50.00"),
        effective_from=timezone.now() - timedelta(hours=1),
        is_active=True,
    )
    ok_key = f"rep-ok-{uuid.uuid4()}"
    ok_replay = _json_post(
        billing_client,
        replay_url,
        {},
        idempotency_key=ok_key,
    )
    assert ok_replay.status_code == 200, ok_replay.content
    rep_data = ok_replay.json()["data"]
    assert rep_data["replayed_from_inbox_id"] == str(rejected.inbox.id)
    assert rep_data["new_event_id"] != str(ev_id)
    assert rep_data["charge_request"]["unit_price"] == "50.00"

    # Second replay attempt with new key is blocked 409 INVALID_REPLAY_STATE
    dup_replay = _json_post(
        billing_client,
        replay_url,
        {},
        idempotency_key=f"rep-dup-{uuid.uuid4()}",
    )
    assert dup_replay.status_code == 409
    assert dup_replay.json()["error"]["code"] == "INVALID_REPLAY_STATE"

    # Exact idempotent replay with ok_key safely replays stored 200 response
    idem_replay = _json_post(
        billing_client,
        replay_url,
        {},
        idempotency_key=ok_key,
    )
    assert idem_replay.status_code == 200
    assert idem_replay.json()["data"]["new_event_id"] == rep_data["new_event_id"]

    # Override service_code replay test
    override_payload = dict(event_payload)
    override_payload["event_id"] = str(uuid.uuid4())
    override_payload["source_record_id"] = str(uuid.uuid4())
    override_payload["service_code"] = "NONEXISTENT-TEMP"
    override_payload["idempotency_key"] = f"pat-reg-ov-{override_payload['source_record_id']}"
    rej_ov = consume_billing_charge_requested_event(override_payload)
    assert rej_ov.status == "rejected"
    ov_res = _json_post(
        billing_client,
        f"/api/v1/billing/reconciliation/inbox/{rej_ov.inbox.id}/replay/",
        {"override_service_code": "CONS-OPD-GEN"},
        idempotency_key=f"ov-key-{uuid.uuid4()}",
    )
    assert ov_res.status_code == 200
    assert ov_res.json()["data"]["charge_request"]["service_code"] == "CONS-OPD-GEN"
    assert IntegrationInbox.objects.get(id=ov_res.json()["data"]["replayed_inbox_id"]).status == InboxStatus.PROCESSED


@override_settings(DEBUG=True)
@pytest.mark.django_db
def test_draft_invoice_assembly_filters_and_already_invoiced_guard(settings):
    password = _seed_dev_users(settings.REPO_ROOT)
    billing_client = _login_client("demo.billing", password, "billing")

    patient_a = str(uuid.uuid4())
    patient_b = str(uuid.uuid4())
    enc_id = str(uuid.uuid4())

    c1_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        {
            "patient_id": patient_a,
            "encounter_id": enc_id,
            "source_module": "FR-OPD",
            "source_record_id": enc_id,
            "charge_key": "consult",
            "service_code": "CONS-OPD-GEN",
            "quantity": "1.000",
            "performed_at": timezone.now().isoformat(),
        },
        idempotency_key=f"inv-c1-{uuid.uuid4()}",
    )
    c2_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        {
            "patient_id": patient_a,
            "encounter_id": enc_id,
            "source_module": "FR-LAB",
            "source_record_id": str(uuid.uuid4()),
            "charge_key": "lab-cbc",
            "service_code": "LAB-CBC",
            "quantity": "2.000",
            "discount_amount": "50.00",
            "performed_at": timezone.now().isoformat(),
        },
        idempotency_key=f"inv-c2-{uuid.uuid4()}",
    )
    other_patient_res = _json_post(
        billing_client,
        "/api/v1/billing/charges/",
        {
            "patient_id": patient_b,
            "source_module": "FR-OPD",
            "source_record_id": str(uuid.uuid4()),
            "charge_key": "consult-b",
            "service_code": "CONS-OPD-GEN",
            "quantity": "1.000",
            "performed_at": timezone.now().isoformat(),
        },
        idempotency_key=f"inv-c3-{uuid.uuid4()}",
    )
    assert c1_res.status_code == 201
    assert c2_res.status_code == 201
    assert other_patient_res.status_code == 201
    c1_id = c1_res.json()["data"]["id"]
    c2_id = c2_res.json()["data"]["id"]
    c3_id = other_patient_res.json()["data"]["id"]

    # Cross-patient charge selection rejected cleanly (400)
    bad_patient_inv = _json_post(
        billing_client,
        "/api/v1/billing/invoices/",
        {
            "patient_id": patient_a,
            "invoice_type": "OPD",
            "charge_request_ids": [c1_id, c3_id],
        },
        idempotency_key=f"inv-badp-{uuid.uuid4()}",
    )
    assert bad_patient_inv.status_code == 400

    # Assemble draft invoice for c1 (500.00) + c2 (2 * 350.00 - 50.00 = 650.00) -> net 1150.00
    inv_key = f"inv-create-{uuid.uuid4()}"
    inv_payload = {
        "patient_id": patient_a,
        "encounter_id": enc_id,
        "invoice_type": "OPD",
        "charge_request_ids": [c1_id, c2_id],
    }
    inv_res = _json_post(
        billing_client,
        "/api/v1/billing/invoices/",
        inv_payload,
        idempotency_key=inv_key,
    )
    assert inv_res.status_code == 201, inv_res.content
    inv = inv_res.json()["data"]
    assert inv["invoice_number"].startswith("INV-")
    assert inv["status"] == "draft"
    assert inv["gross_amount"] == "1200.00"
    assert inv["discount_amount"] == "50.00"
    assert inv["net_amount"] == "1150.00"
    assert inv["balance_due"] == "1150.00"
    assert len(inv["items"]) == 2
    assert inv["items"][0]["line_number"] == 1
    assert inv["items"][1]["line_number"] == 2

    # Charges transitioned pending -> invoiced
    assert (
        BillingChargeRequest.objects.get(id=c1_id).status
        == BillingChargeStatus.INVOICED
    )
    assert (
        BillingChargeRequest.objects.get(id=c2_id).status
        == BillingChargeStatus.INVOICED
    )

    # Same key + payload -> 200 idempotent replay
    inv_replay = _json_post(
        billing_client,
        "/api/v1/billing/invoices/",
        inv_payload,
        idempotency_key=inv_key,
    )
    assert inv_replay.status_code == 200
    assert inv_replay.json()["data"]["id"] == inv["id"]

    # New key selecting already-invoiced charge -> 409 CHARGE_ALREADY_INVOICED
    dup_inv = _json_post(
        billing_client,
        "/api/v1/billing/invoices/",
        {
            "patient_id": patient_a,
            "invoice_type": "OPD",
            "charge_request_ids": [c1_id],
        },
        idempotency_key=f"inv-dup-{uuid.uuid4()}",
    )
    assert dup_inv.status_code == 409
    assert dup_inv.json()["error"]["code"] == "CHARGE_ALREADY_INVOICED"

    # Filters & Detail read + 404
    list_inv = billing_client.get(
        f"/api/v1/billing/invoices/?patient_id={patient_a}&status=draft&invoice_type=OPD"
    )
    assert list_inv.status_code == 200
    assert len(list_inv.json()["data"]) == 1

    detail_res = billing_client.get(f"/api/v1/billing/invoices/{inv['id']}/")
    assert detail_res.status_code == 200
    assert len(detail_res.json()["data"]["items"]) == 2

    not_found = billing_client.get(f"/api/v1/billing/invoices/{uuid.uuid4()}/")
    assert not_found.status_code == 404
    assert Invoice.objects.count() == 1
