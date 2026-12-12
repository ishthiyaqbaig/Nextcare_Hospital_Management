import uuid
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import (
    Department,
    HospitalProfile,
    ServiceCatalog,
    Tariff,
)
from apps.audit.models import AuditEvent
from apps.billing.models import (
    BillingChargeRequest,
    BillingChargeStatus,
    Invoice,
    InvoiceItem,
)
from apps.billing.services import add_charge_to_draft_invoice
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


def _seed_invoice_item_context():
    """Build only the IAM and tariff records these endpoint tests need."""
    now = timezone.now()
    hospital, _ = HospitalProfile.objects.get_or_create(
        hospital_code="INV-ITEM-TEST",
        defaults={"hospital_name": "Invoice Item Test Hospital"},
    )
    department, _ = Department.objects.get_or_create(
        code="INV-ITEM-TEST",
        defaults={"hospital": hospital, "name": "Invoice Item Test", "is_clinical": False},
    )
    workspace, _ = Workspace.objects.get_or_create(
        slug="billing",
        defaults={"portal_index": 12, "name": "Billing", "is_enabled": True},
    )
    billing_role, _ = Role.objects.get_or_create(code="R-10", defaults={"name": "Billing"})
    finance_role, _ = Role.objects.get_or_create(code="R-11", defaults={"name": "Finance"})
    reception_role, _ = Role.objects.get_or_create(code="R-05", defaults={"name": "Reception"})
    required = [
        (billing_role, "charge", PermissionAction.CREATE),
        (billing_role, "invoice", PermissionAction.CREATE),
        (billing_role, "invoice", PermissionAction.VIEW),
        (billing_role, "invoice", PermissionAction.UPDATE),
        (finance_role, "invoice", PermissionAction.VIEW),
    ]
    for role, resource, action in required:
        permission, _ = Permission.objects.get_or_create(
            module_code="FR-BIL", resource_code=resource, action=action
        )
        RolePermission.objects.get_or_create(
            role=role, permission=permission, scope_type=ScopeType.DEPARTMENT
        )

    password = "Local-Test-Password-Only!"
    clients = {}
    users = {}
    for username, role in (
        ("invoice-item-billing", billing_role),
        ("invoice-item-finance", finance_role),
        ("invoice-item-reception", reception_role),
    ):
        user = User.objects.create_user(
            username=username,
            password=password,
            first_name="Invoice Item",
            last_name=username,
            identity_type=IdentityType.STAFF,
            account_state=AccountState.ACTIVE,
            is_active=True,
        )
        assignment = UserRole.objects.create(
            user=user, role=role, department=department, valid_from=now,
            assigned_by=user, is_active=True,
        )
        WorkspaceGrant.objects.create(
            user_role=assignment, workspace=workspace, valid_from=now, approved_by=user
        )
        users[username] = user
        client = APIClient()
        login = client.post(
            "/api/v1/auth/login/",
            {"username": username, "password": password, "workspace_slug": "billing"},
            format="json",
        )
        assert login.status_code == 200, login.content
        clients[username] = client

    service_code = f"ITEM-{uuid.uuid4().hex[:12].upper()}"
    service = ServiceCatalog.objects.create(
        service_code=service_code,
        name="Invoice Item Test Service",
        service_category="CONSULTATION",
        department=department,
        is_active=True,
    )
    Tariff.objects.create(
        service=service,
        payer_category="SELF_PAY",
        unit_price=Decimal("450.00"),
        effective_from=now - timezone.timedelta(days=1),
        is_active=True,
    )
    return password, clients, users, service_code


def _create_charge_and_draft(client, service_code):
    patient_id = uuid.uuid4()
    charge = _create_pending_charge(client, patient_id=patient_id, service_code=service_code)
    response = client.post(
        "/api/v1/billing/invoices/",
        data={"patient_id": str(patient_id), "invoice_type": "OPD", "charge_request_ids": [charge["id"]]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-draft-{uuid.uuid4()}",
    )
    assert response.status_code == 201, response.content
    return patient_id, response.json()["data"]


def _create_pending_charge(client, *, patient_id, service_code="A2-CONSULT"):
    response = client.post(
        "/api/v1/billing/charges/",
        data={
            "patient_id": str(patient_id),
            "source_module": "FR-BIL",
            "source_record_id": str(uuid.uuid4()),
            "charge_key": f"item-{uuid.uuid4().hex[:12]}",
            "service_code": service_code,
            "quantity": "2.000",
            "performed_at": timezone.now().isoformat(),
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-charge-{uuid.uuid4()}",
    )
    assert response.status_code == 201, response.content
    return response.json()["data"]


@pytest.mark.django_db
def test_invoice_item_list_and_create_authorization_and_totals():
    _, clients, _, service_code = _seed_invoice_item_context()
    billing_client = clients["invoice-item-billing"]
    finance_client = clients["invoice-item-finance"]
    reception_client = clients["invoice-item-reception"]
    anonymous = APIClient()

    patient_id, invoice = _create_charge_and_draft(billing_client, service_code)
    pending_charge = _create_pending_charge(billing_client, patient_id=patient_id, service_code=service_code)
    invoice_id = invoice["id"]
    items_url = f"/api/v1/billing/invoices/{invoice_id}/items/"

    assert anonymous.get(items_url).status_code == 401
    assert anonymous.post(items_url, data={}, format="json").status_code == 401
    assert finance_client.get(items_url).status_code == 200
    denied = finance_client.post(
        items_url,
        data={"charge_request_id": pending_charge["id"]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-denied-{uuid.uuid4()}",
    )
    assert denied.status_code == 403
    assert reception_client.get(items_url).status_code == 403

    before_count = InvoiceItem.objects.filter(invoice_id=invoice_id).count()
    missing_key = billing_client.post(
        items_url,
        data={"charge_request_id": pending_charge["id"]},
        format="json",
    )
    assert missing_key.status_code == 400
    assert (
        billing_client.post(
            items_url,
            data={"charge_request_id": "not-a-uuid"},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"item-invalid-{uuid.uuid4()}",
        ).status_code
        == 400
    )
    untrusted_amount = billing_client.post(
        items_url,
        data={"charge_request_id": pending_charge["id"], "unit_price": "0.01"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-untrusted-{uuid.uuid4()}",
    )
    assert untrusted_amount.status_code == 400
    assert InvoiceItem.objects.filter(invoice_id=invoice_id).count() == before_count

    request_key = f"item-add-{uuid.uuid4()}"
    created = billing_client.post(
        items_url,
        data={"charge_request_id": pending_charge["id"]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=request_key,
    )
    assert created.status_code == 201, created.content
    created_item = created.json()["data"]
    assert created_item["charge_request_id"] == pending_charge["id"]
    assert created_item["unit_price"] == "450.00"
    assert created_item["quantity"] == "2.000"
    assert created_item["net_amount"] == "900.00"

    invoice = Invoice.objects.get(id=invoice_id)
    assert invoice.gross_amount == Decimal("1800.00")
    assert invoice.discount_amount == Decimal("0.00")
    assert invoice.tax_amount == Decimal("0.00")
    assert invoice.net_amount == Decimal("1800.00")
    assert invoice.balance_due == Decimal("1800.00")
    assert BillingChargeRequest.objects.filter(id=pending_charge["id"]).count() == 1
    assert (
        BillingChargeRequest.objects.get(id=pending_charge["id"]).status
        == BillingChargeStatus.INVOICED
    )
    assert AuditEvent.objects.filter(
        action="billing.invoice_item.created", resource_id=created_item["id"]
    ).exists()

    replay = billing_client.post(
        items_url,
        data={"charge_request_id": pending_charge["id"]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=request_key,
    )
    assert replay.status_code == 200
    assert replay.json()["data"]["id"] == created_item["id"]
    duplicate = billing_client.post(
        items_url,
        data={"charge_request_id": pending_charge["id"]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-duplicate-{uuid.uuid4()}",
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "CHARGE_ALREADY_INVOICED"

    listed = billing_client.get(items_url)
    assert listed.status_code == 200
    assert len(listed.json()["data"]) == before_count + 1


@pytest.mark.django_db
def test_invoice_item_rejects_cross_patient_final_invoice_and_missing_tariff():
    _, clients, _, service_code = _seed_invoice_item_context()
    billing_client = clients["invoice-item-billing"]
    patient_id, draft = _create_charge_and_draft(billing_client, service_code)
    other_charge = _create_pending_charge(billing_client, patient_id=uuid.uuid4(), service_code=service_code)
    url = f"/api/v1/billing/invoices/{draft['id']}/items/"

    cross_patient = billing_client.post(
        url,
        data={"charge_request_id": other_charge["id"]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-cross-patient-{uuid.uuid4()}",
    )
    assert cross_patient.status_code == 400
    assert BillingChargeRequest.objects.get(id=other_charge["id"]).status == BillingChargeStatus.PENDING

    charge_without_tariff = _create_pending_charge(billing_client, patient_id=patient_id, service_code=service_code)
    BillingChargeRequest.objects.filter(id=charge_without_tariff["id"]).update(tariff=None)
    no_tariff = billing_client.post(
        url,
        data={"charge_request_id": charge_without_tariff["id"]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-no-tariff-{uuid.uuid4()}",
    )
    assert no_tariff.status_code == 422
    assert BillingChargeRequest.objects.get(id=charge_without_tariff["id"]).status == BillingChargeStatus.PENDING

    finalize = billing_client.post(
        f"/api/v1/billing/invoices/{draft['id']}/finalize/",
        data={},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-finalize-{uuid.uuid4()}",
    )
    assert finalize.status_code == 200, finalize.content
    finalized_add = billing_client.post(
        url,
        data={"charge_request_id": charge_without_tariff["id"]},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"item-after-final-{uuid.uuid4()}",
    )
    assert finalized_add.status_code == 409
    assert finalized_add.json()["error"]["code"] == "INVOICE_INVALID_TRANSITION"


@pytest.mark.django_db
def test_invoice_item_mutation_rolls_back_if_audit_recording_fails():
    _, clients, users, service_code = _seed_invoice_item_context()
    billing_client = clients["invoice-item-billing"]
    patient_id, invoice_data = _create_charge_and_draft(billing_client, service_code)
    charge = _create_pending_charge(billing_client, patient_id=patient_id, service_code=service_code)
    invoice = Invoice.objects.get(id=invoice_data["id"])
    initial_totals = (
        invoice.gross_amount,
        invoice.discount_amount,
        invoice.tax_amount,
        invoice.net_amount,
        invoice.balance_due,
    )
    initial_item_count = InvoiceItem.objects.filter(invoice=invoice).count()
    initial_audit_count = AuditEvent.objects.filter(
        action="billing.invoice_item.created"
    ).count()

    with patch(
        "apps.billing.services.record_audit_event",
        side_effect=RuntimeError("audit store unavailable"),
    ), pytest.raises(RuntimeError, match="audit store unavailable"):
        add_charge_to_draft_invoice(
            invoice_id=invoice.id,
            charge_request_id=uuid.UUID(charge["id"]),
            actor_user=users["invoice-item-billing"],
        )

    invoice.refresh_from_db()
    assert (
        invoice.gross_amount,
        invoice.discount_amount,
        invoice.tax_amount,
        invoice.net_amount,
        invoice.balance_due,
    ) == initial_totals
    assert InvoiceItem.objects.filter(invoice=invoice).count() == initial_item_count
    assert BillingChargeRequest.objects.get(id=charge["id"]).status == BillingChargeStatus.PENDING
    assert AuditEvent.objects.filter(action="billing.invoice_item.created").count() == initial_audit_count
