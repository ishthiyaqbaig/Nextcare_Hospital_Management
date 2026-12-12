from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError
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
    Workspace,
    WorkspaceGrant,
)
from apps.procurement.models import (
    GoodsReceipt,
    GoodsReceiptLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseOrderStatus,
    PurchaseRequisition,
    PurchaseRequisitionLine,
    ReceiptInspectionStatus,
    RequisitionStatus,
    Supplier,
    SupplierInvoice,
    SupplierInvoiceLine,
    SupplierQuotation,
    SupplierQuotationLine,
)
from apps.procurement.services import (
    ProcurementPolicyPending,
    _format_amount,
    approve_record,
    compare_quotations,
    compare_supplier_invoice,
    create_goods_receipt,
    create_purchase_order,
    create_requisition,
    inspect_goods_receipt,
    submit_purchase_order,
    submit_requisition,
)


@pytest.fixture
def procurement_records(db):
    hospital = HospitalProfile.objects.create(hospital_code="TEST", hospital_name="Test")
    department = Department.objects.create(hospital=hospital, code="PROC", name="Procurement")
    user = User.objects.create_user(
        "procurement-test",
        first_name="Procurement",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    request = SimpleNamespace(user=user, active_grant=SimpleNamespace(user_role=SimpleNamespace(role=SimpleNamespace(code="R-13"))))
    return SimpleNamespace(user=user, department=department, request=request)


def _procurement_api_client(
    *,
    username,
    workspace_slug,
    permissions=(),
    department=None,
    permission_scope=ScopeType.HOSPITAL,
    role_code="R-13",
):
    password = "ProcurementTest!2026"
    user = User.objects.create_user(
        username,
        password=password,
        first_name="Procurement",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    role, _ = Role.objects.get_or_create(
        code=role_code, defaults={"name": "Procurement User", "is_active": True}
    )
    now = timezone.now()
    user_role = UserRole.objects.create(
        user=user,
        role=role,
        department=department,
        valid_from=now,
        assigned_by=user,
        is_active=True,
    )
    portal_indices = {"supply-chain": 18, "pharmacy": 13}
    workspace, _ = Workspace.objects.get_or_create(
        slug=workspace_slug,
        defaults={
            "portal_index": portal_indices[workspace_slug],
            "name": workspace_slug.replace("-", " ").title(),
            "audience": "staff",
            "requires_grant": True,
            "is_enabled": True,
        },
    )
    WorkspaceGrant.objects.create(
        user_role=user_role, workspace=workspace, valid_from=now, approved_by=user
    )
    for resource, action in permissions:
        permission, _ = Permission.objects.get_or_create(
            module_code="FR-PRO", resource_code=resource, action=action
        )
        RolePermission.objects.get_or_create(
            role=role, permission=permission, scope_type=permission_scope
        )
    client = APIClient()
    login = client.post(
        "/api/v1/auth/login/",
        {"username": username, "password": password, "workspace_slug": workspace_slug},
        format="json",
    )
    assert login.status_code == 200, login.content
    return client, user


@pytest.fixture
def department_requisition_context(db):
    hospital = HospitalProfile.objects.create(
        hospital_code="REQ-SCOPE", hospital_name="Requisition Scope Test"
    )
    authorized_department = Department.objects.create(
        hospital=hospital, code="REQ-AUTH", name="Authorized Department"
    )
    other_department = Department.objects.create(
        hospital=hospital, code="REQ-OTHER", name="Other Department"
    )
    client, user = _procurement_api_client(
        username="department-procurement-user",
        workspace_slug="supply-chain",
        permissions=(
            ("requisitions", PermissionAction.VIEW),
            ("requisitions", PermissionAction.CREATE),
            ("quotations", PermissionAction.VIEW),
            ("quotations", PermissionAction.CREATE),
            ("purchase_orders", PermissionAction.VIEW),
            ("purchase_orders", PermissionAction.CREATE),
        ),
        department=authorized_department,
        permission_scope=ScopeType.DEPARTMENT,
    )
    own_requisition = PurchaseRequisition.objects.create(
        department=authorized_department,
        requested_by=user,
        justification="Authorized department request",
    )
    other_requisition = PurchaseRequisition.objects.create(
        department=other_department,
        requested_by=user,
        justification="Other department request",
    )
    return SimpleNamespace(
        client=client,
        user=user,
        authorized_department=authorized_department,
        other_department=other_department,
        own_requisition=own_requisition,
        other_requisition=other_requisition,
    )


@pytest.fixture
def related_department_procurement_context(department_requisition_context):
    context = department_requisition_context
    role = context.user.user_roles.get().role
    permission_bindings = (
        ("quotations", PermissionAction.VIEW),
        ("quotations", PermissionAction.CREATE),
        ("purchase_orders", PermissionAction.VIEW),
        ("purchase_orders", PermissionAction.CREATE),
        ("suppliers", PermissionAction.VIEW),
        ("suppliers", PermissionAction.CREATE),
        ("goods_receipts", PermissionAction.VIEW),
        ("goods_receipts", PermissionAction.CREATE),
        ("inspections", PermissionAction.CREATE),
        ("supplier_invoices", PermissionAction.VIEW),
        ("supplier_invoices", PermissionAction.CREATE),
    )
    for resource, action in permission_bindings:
        permission, _ = Permission.objects.get_or_create(
            module_code="FR-PRO", resource_code=resource, action=action
        )
        RolePermission.objects.get_or_create(
            role=role, permission=permission, scope_type=ScopeType.DEPARTMENT
        )

    own_line = PurchaseRequisitionLine.objects.create(
        requisition=context.own_requisition,
        description="Authorized gloves",
        quantity=Decimal("2.000"),
        unit_of_measure="box",
    )
    other_line = PurchaseRequisitionLine.objects.create(
        requisition=context.other_requisition,
        description="Other department masks",
        quantity=Decimal("3.000"),
        unit_of_measure="box",
    )
    supplier = Supplier.objects.create(supplier_code="SCOPE-SUP", name="Scope Supplier")
    own_quotation = SupplierQuotation.objects.create(
        requisition=context.own_requisition,
        supplier=supplier,
        quotation_reference="SCOPE-OWN",
        quoted_at=timezone.now(),
    )
    other_quotation = SupplierQuotation.objects.create(
        requisition=context.other_requisition,
        supplier=supplier,
        quotation_reference="SCOPE-OTHER",
        quoted_at=timezone.now(),
    )
    for quotation, line in ((own_quotation, own_line), (other_quotation, other_line)):
        SupplierQuotationLine.objects.create(
            quotation=quotation,
            requisition_line=line,
            quantity=line.quantity,
            unit_price=Decimal("2.50"),
        )
    own_order = PurchaseOrder.objects.create(
        supplier=supplier,
        requisition=context.own_requisition,
        quotation=own_quotation,
        created_by=context.user,
        status=PurchaseOrderStatus.APPROVED,
    )
    other_order = PurchaseOrder.objects.create(
        supplier=supplier,
        requisition=context.other_requisition,
        quotation=other_quotation,
        created_by=context.user,
        status=PurchaseOrderStatus.APPROVED,
    )
    own_order_line = PurchaseOrderLine.objects.create(
        purchase_order=own_order,
        requisition_line=own_line,
        description=own_line.description,
        quantity=Decimal("10.000"),
        unit_of_measure=own_line.unit_of_measure,
        unit_price=Decimal("2.50"),
    )
    other_order_line = PurchaseOrderLine.objects.create(
        purchase_order=other_order,
        requisition_line=other_line,
        description=other_line.description,
        quantity=Decimal("10.000"),
        unit_of_measure=other_line.unit_of_measure,
        unit_price=Decimal("2.50"),
    )
    own_receipt = GoodsReceipt.objects.create(
        purchase_order=own_order,
        delivery_reference="OWN-DELIVERY",
        received_at=timezone.now(),
        received_by=context.user,
    )
    other_receipt = GoodsReceipt.objects.create(
        purchase_order=other_order,
        delivery_reference="OTHER-DELIVERY",
        received_at=timezone.now(),
        received_by=context.user,
    )
    own_receipt_line = GoodsReceiptLine.objects.create(
        goods_receipt=own_receipt,
        purchase_order_line=own_order_line,
        quantity_received=Decimal("2.000"),
    )
    other_receipt_line = GoodsReceiptLine.objects.create(
        goods_receipt=other_receipt,
        purchase_order_line=other_order_line,
        quantity_received=Decimal("2.000"),
    )
    own_invoice = SupplierInvoice.objects.create(
        supplier=supplier,
        purchase_order=own_order,
        invoice_number="OWN-INVOICE",
        invoice_date=date(2026, 12, 12),
        submitted_amount=Decimal("5.00"),
        recorded_by=context.user,
    )
    other_invoice = SupplierInvoice.objects.create(
        supplier=supplier,
        purchase_order=other_order,
        invoice_number="OTHER-INVOICE",
        invoice_date=date(2026, 12, 12),
        submitted_amount=Decimal("5.00"),
        recorded_by=context.user,
    )
    for invoice, order_line in ((own_invoice, own_order_line), (other_invoice, other_order_line)):
        SupplierInvoiceLine.objects.create(
            invoice=invoice,
            purchase_order_line=order_line,
            invoiced_quantity=Decimal("2.000"),
            unit_price=Decimal("2.50"),
        )
    return SimpleNamespace(
        **vars(context),
        own_line=own_line,
        other_line=other_line,
        supplier=supplier,
        own_quotation=own_quotation,
        other_quotation=other_quotation,
        own_order=own_order,
        other_order=other_order,
        own_order_line=own_order_line,
        other_order_line=other_order_line,
        own_receipt=own_receipt,
        other_receipt=other_receipt,
        own_receipt_line=own_receipt_line,
        other_receipt_line=other_receipt_line,
        own_invoice=own_invoice,
        other_invoice=other_invoice,
    )


@pytest.mark.django_db
def test_requisition_quotation_comparison_and_po_approval_fail_closed(procurement_records):
    context = procurement_records
    with patch("apps.procurement.services._audit"):
        requisition = create_requisition(
            request=context.request,
            data={
                "department_id": context.department.id,
                "needed_by": date(2026, 12, 31),
                "justification": "Clinical supplies",
                "lines": [{"description": "Gloves", "quantity": Decimal("10"), "unit_of_measure": "box"}],
            },
        )
        requisition = submit_requisition(request=context.request, requisition=requisition)
        supplier = Supplier.objects.create(supplier_code="SUP-1", name="Supplier One")
        quotation = SupplierQuotation.objects.create(
            requisition=requisition,
            supplier=supplier,
            quotation_reference="Q-1",
            quoted_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
        req_line = requisition.lines.get()
        SupplierQuotationLine.objects.create(
            quotation=quotation,
            requisition_line=req_line,
            quantity=Decimal("10"),
            unit_price=Decimal("2.50"),
        )
        comparison = compare_quotations(requisition)
        assert comparison["quotations"][0]["quoted_total"] == "25.00"
        assert comparison["quotations"][0]["lines"][0]["extended_amount"] == "25.00"
        assert _format_amount(Decimal("0.83250")) == "0.8325"
        assert "no automatic award" in comparison["comparison_basis"]

        order = create_purchase_order(
            request=context.request,
            data={
                "supplier_id": supplier.id,
                "requisition_id": requisition.id,
                "quotation_id": quotation.id,
                "lines": [{
                    "requisition_line_id": req_line.id,
                    "description": "Gloves",
                    "quantity": Decimal("10"),
                    "unit_of_measure": "box",
                    "unit_price": Decimal("2.50"),
                }],
            },
        )
        order = submit_purchase_order(request=context.request, order=order)
        assert order.status == PurchaseOrderStatus.PENDING_APPROVAL
        with pytest.raises(ProcurementPolicyPending):
            approve_record(request=context.request, record=order, record_type="Purchase order")
        order.refresh_from_db()
        assert order.status == PurchaseOrderStatus.PENDING_APPROVAL


@pytest.mark.django_db
def test_submission_state_rolls_back_when_audit_recording_fails(procurement_records):
    context = procurement_records
    requisition = PurchaseRequisition.objects.create(
        department=context.department,
        requested_by=context.user,
        justification="Audit rollback regression",
    )
    supplier = Supplier.objects.create(supplier_code="SUP-AUDIT", name="Audit Supplier")
    order = PurchaseOrder.objects.create(supplier=supplier, created_by=context.user)

    with patch("apps.procurement.services._audit", side_effect=RuntimeError("audit unavailable")):
        with pytest.raises(RuntimeError, match="audit unavailable"):
            submit_requisition(request=context.request, requisition=requisition)
        with pytest.raises(RuntimeError, match="audit unavailable"):
            submit_purchase_order(request=context.request, order=order)

    requisition.refresh_from_db()
    order.refresh_from_db()
    assert requisition.status == RequisitionStatus.DRAFT
    assert requisition.submitted_at is None
    assert order.status == PurchaseOrderStatus.DRAFT


@pytest.mark.django_db
def test_procurement_api_rbac_denials_and_authorized_supplier_audit():
    payload = {"supplier_code": "API-SUP-1", "name": "API Supplier"}
    supplier_url = "/api/v1/procurement/suppliers/"

    anonymous = APIClient()
    assert anonymous.post(supplier_url, payload, format="json").status_code == 401
    assert Supplier.objects.count() == 0

    wrong_workspace, _ = _procurement_api_client(
        username="proc-wrong-workspace", workspace_slug="pharmacy"
    )
    denied_workspace = wrong_workspace.post(supplier_url, payload, format="json")
    assert denied_workspace.status_code == 403
    assert Supplier.objects.count() == 0

    missing_permission, _ = _procurement_api_client(
        username="proc-no-create-permission", workspace_slug="supply-chain"
    )
    denied_permission = missing_permission.post(supplier_url, payload, format="json")
    assert denied_permission.status_code == 403
    assert Supplier.objects.count() == 0

    authorized, actor = _procurement_api_client(
        username="proc-authorized",
        workspace_slug="supply-chain",
        permissions=(("suppliers", PermissionAction.CREATE),),
    )
    created = authorized.post(supplier_url, payload, format="json")
    assert created.status_code == 201, created.content
    assert Supplier.objects.filter(supplier_code="API-SUP-1").count() == 1
    assert AuditEvent.objects.filter(
        actor_user=actor,
        module_code="FR-PRO",
        action="procurement.supplier.created",
        resource_type="Supplier",
    ).count() == 1


@pytest.mark.django_db
def test_requisition_list_is_limited_to_the_authorized_department(
    department_requisition_context,
):
    context = department_requisition_context
    url = "/api/v1/procurement/requisitions/"

    own_department_response = context.client.get(url)
    assert own_department_response.status_code == 200
    assert [item["id"] for item in own_department_response.data["data"]] == [
        str(context.own_requisition.id)
    ]

    other_department_response = context.client.get(
        url, {"department_id": str(context.other_department.id)}
    )
    assert other_department_response.status_code == 403


@pytest.mark.django_db
def test_requisition_detail_hides_another_departments_requisition(
    department_requisition_context,
):
    context = department_requisition_context
    response = context.client.get(
        f"/api/v1/procurement/requisitions/{context.other_requisition.id}/"
    )
    assert response.status_code == 403
    assert b"Other department request" not in response.content


@pytest.mark.django_db
def test_requisition_creation_is_limited_to_the_authorized_department(
    department_requisition_context,
):
    context = department_requisition_context
    url = "/api/v1/procurement/requisitions/"
    payload = {
        "department_id": str(context.authorized_department.id),
        "justification": "Authorized department request",
        "lines": [
            {"description": "Gloves", "quantity": "1", "unit_of_measure": "box"}
        ],
    }
    authorized = context.client.post(url, payload, format="json")
    assert authorized.status_code == 201, authorized.content
    assert authorized.data["data"]["department_id"] == str(context.authorized_department.id)

    payload["department_id"] = str(context.other_department.id)
    payload["justification"] = "Attempted cross-department request"
    initial_count = PurchaseRequisition.objects.count()

    denied = context.client.post(url, payload, format="json")

    assert denied.status_code == 403
    assert PurchaseRequisition.objects.count() == initial_count


@pytest.mark.django_db
def test_quotation_comparison_and_listing_are_department_scoped(
    related_department_procurement_context,
):
    context = related_department_procurement_context
    list_url = "/api/v1/procurement/quotations/"

    listed = context.client.get(list_url)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.data["data"]] == [
        str(context.own_quotation.id)
    ]
    assert context.client.get(
        list_url, {"requisition_id": str(context.other_requisition.id)}
    ).status_code == 403

    own_comparison = context.client.get(
        f"/api/v1/procurement/quotations/compare/{context.own_requisition.id}/"
    )
    assert own_comparison.status_code == 200
    foreign_comparison = context.client.get(
        f"/api/v1/procurement/quotations/compare/{context.other_requisition.id}/"
    )
    assert foreign_comparison.status_code == 403


@pytest.mark.django_db
def test_quotation_creation_is_limited_to_the_authorized_department(
    related_department_procurement_context,
):
    context = related_department_procurement_context
    context.own_requisition.status = RequisitionStatus.SUBMITTED
    context.own_requisition.save(update_fields=["status"])
    context.other_requisition.status = RequisitionStatus.SUBMITTED
    context.other_requisition.save(update_fields=["status"])
    url = "/api/v1/procurement/quotations/"
    payload = {
        "requisition_id": str(context.own_requisition.id),
        "supplier_id": str(context.supplier.id),
        "quotation_reference": "API-AUTHORIZED",
        "quoted_at": timezone.now().isoformat(),
        "lines": [
            {
                "requisition_line_id": str(context.own_line.id),
                "quantity": "2.000",
                "unit_price": "2.50",
            }
        ],
    }
    own_quote_response = context.client.post(url, payload, format="json")
    assert own_quote_response.status_code == 201, own_quote_response.content

    payload["requisition_id"] = str(context.other_requisition.id)
    payload["quotation_reference"] = "API-FOREIGN"
    payload["lines"] = [
        {
            "requisition_line_id": str(context.other_line.id),
            "quantity": "3.000",
            "unit_price": "2.50",
        }
    ]
    initial_count = SupplierQuotation.objects.count()
    denied = context.client.post(url, payload, format="json")
    assert denied.status_code == 403
    assert SupplierQuotation.objects.count() == initial_count


@pytest.mark.django_db
def test_purchase_order_listing_and_detail_are_department_scoped(
    related_department_procurement_context,
):
    context = related_department_procurement_context
    list_url = "/api/v1/procurement/orders/"

    listed = context.client.get(list_url)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.data["data"]] == [str(context.own_order.id)]
    assert context.client.get(f"{list_url}{context.own_order.id}/").status_code == 200
    foreign_detail = context.client.get(f"{list_url}{context.other_order.id}/")
    assert foreign_detail.status_code == 403
    assert b"Other department request" not in foreign_detail.content

    payload = {
        "supplier_id": str(context.supplier.id),
        "requisition_id": str(context.other_requisition.id),
        "quotation_id": str(context.other_quotation.id),
        "lines": [
            {
                "requisition_line_id": str(context.other_line.id),
                "description": context.other_line.description,
                "quantity": "3.000",
                "unit_of_measure": context.other_line.unit_of_measure,
                "unit_price": "2.50",
            }
        ],
    }
    count_before = PurchaseOrder.objects.count()
    denied_create = context.client.post(list_url, payload, format="json")
    assert denied_create.status_code == 403
    assert PurchaseOrder.objects.count() == count_before


@pytest.mark.django_db
def test_department_scope_cannot_access_global_supplier_records(
    related_department_procurement_context,
):
    context = related_department_procurement_context
    url = "/api/v1/procurement/suppliers/"
    initial_count = Supplier.objects.count()

    listed = context.client.get(url)
    denied_create = context.client.post(
        url,
        {"supplier_code": "DEPT-SUPPLIER", "name": "Department Supplier"},
        format="json",
    )

    assert listed.status_code == 403
    assert denied_create.status_code == 403
    assert Supplier.objects.count() == initial_count


@pytest.mark.django_db
def test_goods_receipt_routes_are_department_scoped(
    related_department_procurement_context,
):
    context = related_department_procurement_context
    list_url = "/api/v1/procurement/goods-receipts/"

    listed = context.client.get(list_url)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.data["data"]] == [str(context.own_receipt.id)]
    assert context.client.get(
        list_url, {"purchase_order_id": str(context.other_order.id)}
    ).status_code == 403
    assert context.client.get(f"{list_url}{context.own_receipt.id}/").status_code == 200
    assert context.client.get(f"{list_url}{context.other_receipt.id}/").status_code == 403

    receipt_payload = {
        "purchase_order_id": str(context.own_order.id),
        "delivery_reference": "API-OWN-RECEIPT",
        "received_at": timezone.now().isoformat(),
        "lines": [
            {
                "purchase_order_line_id": str(context.own_order_line.id),
                "quantity_received": "1.000",
            }
        ],
    }
    created = context.client.post(list_url, receipt_payload, format="json")
    assert created.status_code == 201, created.content

    receipt_payload["purchase_order_id"] = str(context.other_order.id)
    receipt_payload["delivery_reference"] = "API-FOREIGN-RECEIPT"
    receipt_payload["lines"] = [
        {
            "purchase_order_line_id": str(context.other_order_line.id),
            "quantity_received": "1.000",
        }
    ]
    count_before = GoodsReceipt.objects.count()
    denied_create = context.client.post(list_url, receipt_payload, format="json")
    assert denied_create.status_code == 403
    assert GoodsReceipt.objects.count() == count_before

    inspect_url = f"{list_url}{context.own_receipt.id}/inspect/"
    own_inspection = context.client.post(
        inspect_url,
        {"lines": [{"receipt_line_id": str(context.own_receipt_line.id), "result": "passed"}]},
        format="json",
    )
    assert own_inspection.status_code == 200, own_inspection.content
    foreign_inspection = context.client.post(
        f"{list_url}{context.other_receipt.id}/inspect/",
        {"lines": [{"receipt_line_id": str(context.other_receipt_line.id), "result": "passed"}]},
        format="json",
    )
    assert foreign_inspection.status_code == 403
    context.other_receipt_line.refresh_from_db()
    assert context.other_receipt_line.inspection_status == ReceiptInspectionStatus.PENDING


@pytest.mark.django_db
def test_supplier_invoice_routes_are_department_scoped(
    related_department_procurement_context,
):
    context = related_department_procurement_context
    list_url = "/api/v1/procurement/supplier-invoices/"

    listed = context.client.get(list_url)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.data["data"]] == [str(context.own_invoice.id)]
    assert context.client.get(
        list_url, {"purchase_order_id": str(context.other_order.id)}
    ).status_code == 403
    assert context.client.get(
        f"{list_url}{context.own_invoice.id}/match/"
    ).status_code == 200
    assert context.client.get(
        f"{list_url}{context.other_invoice.id}/match/"
    ).status_code == 403

    invoice_payload = {
        "purchase_order_id": str(context.own_order.id),
        "invoice_number": "API-OWN-INVOICE",
        "invoice_date": "2026-12-12",
        "submitted_amount": "5.00",
        "lines": [
            {
                "purchase_order_line_id": str(context.own_order_line.id),
                "invoiced_quantity": "2.000",
                "unit_price": "2.50",
            }
        ],
    }
    created = context.client.post(list_url, invoice_payload, format="json")
    assert created.status_code == 201, created.content

    invoice_payload["purchase_order_id"] = str(context.other_order.id)
    invoice_payload["invoice_number"] = "API-FOREIGN-INVOICE"
    invoice_payload["lines"] = [
        {
            "purchase_order_line_id": str(context.other_order_line.id),
            "invoiced_quantity": "2.000",
            "unit_price": "2.50",
        }
    ]
    count_before = SupplierInvoice.objects.count()
    denied_create = context.client.post(list_url, invoice_payload, format="json")
    assert denied_create.status_code == 403
    assert SupplierInvoice.objects.count() == count_before


@pytest.mark.django_db
def test_explicit_hospital_scope_retains_cross_department_procurement_access(
    related_department_procurement_context,
):
    context = related_department_procurement_context
    hospital_client, _ = _procurement_api_client(
        username="hospital-procurement-user",
        workspace_slug="supply-chain",
        role_code="R-01",
        permission_scope=ScopeType.HOSPITAL,
        permissions=(
            ("requisitions", PermissionAction.VIEW),
            ("quotations", PermissionAction.VIEW),
            ("purchase_orders", PermissionAction.VIEW),
            ("suppliers", PermissionAction.VIEW),
            ("suppliers", PermissionAction.CREATE),
            ("goods_receipts", PermissionAction.VIEW),
            ("goods_receipts", PermissionAction.CREATE),
            ("inspections", PermissionAction.CREATE),
            ("supplier_invoices", PermissionAction.VIEW),
            ("supplier_invoices", PermissionAction.CREATE),
        ),
    )

    requisitions = hospital_client.get("/api/v1/procurement/requisitions/")
    assert requisitions.status_code == 200
    assert len(requisitions.data["data"]) == 2
    quotations = hospital_client.get("/api/v1/procurement/quotations/")
    assert quotations.status_code == 200
    assert len(quotations.data["data"]) == 2
    comparison = hospital_client.get(
        f"/api/v1/procurement/quotations/compare/{context.other_requisition.id}/"
    )
    assert comparison.status_code == 200
    orders = hospital_client.get("/api/v1/procurement/orders/")
    assert orders.status_code == 200
    assert len(orders.data["data"]) == 2
    foreign_order = hospital_client.get(
        f"/api/v1/procurement/orders/{context.other_order.id}/"
    )
    assert foreign_order.status_code == 200

    suppliers_url = "/api/v1/procurement/suppliers/"
    assert hospital_client.get(suppliers_url).status_code == 200
    supplier_create = hospital_client.post(
        suppliers_url,
        {"supplier_code": "HOSPITAL-SCOPE-SUP", "name": "Hospital Scope Supplier"},
        format="json",
    )
    assert supplier_create.status_code == 201, supplier_create.content

    receipts_url = "/api/v1/procurement/goods-receipts/"
    receipt_list = hospital_client.get(receipts_url)
    assert receipt_list.status_code == 200
    assert len(receipt_list.data["data"]) == 2
    assert hospital_client.get(f"{receipts_url}{context.other_receipt.id}/").status_code == 200
    receipt_inspection = hospital_client.post(
        f"{receipts_url}{context.other_receipt.id}/inspect/",
        {"lines": [{"receipt_line_id": str(context.other_receipt_line.id), "result": "passed"}]},
        format="json",
    )
    assert receipt_inspection.status_code == 200, receipt_inspection.content
    hospital_receipt = hospital_client.post(
        receipts_url,
        {
            "purchase_order_id": str(context.other_order.id),
            "delivery_reference": "HOSPITAL-SCOPE-RECEIPT",
            "received_at": timezone.now().isoformat(),
            "lines": [
                {
                    "purchase_order_line_id": str(context.other_order_line.id),
                    "quantity_received": "1.000",
                }
            ],
        },
        format="json",
    )
    assert hospital_receipt.status_code == 201, hospital_receipt.content

    invoices_url = "/api/v1/procurement/supplier-invoices/"
    invoice_list = hospital_client.get(invoices_url)
    assert invoice_list.status_code == 200
    assert len(invoice_list.data["data"]) == 2
    assert hospital_client.get(
        f"{invoices_url}{context.other_invoice.id}/match/"
    ).status_code == 200
    hospital_invoice = hospital_client.post(
        invoices_url,
        {
            "purchase_order_id": str(context.other_order.id),
            "invoice_number": "HOSPITAL-SCOPE-INVOICE",
            "invoice_date": "2026-12-12",
            "submitted_amount": "5.00",
            "lines": [
                {
                    "purchase_order_line_id": str(context.other_order_line.id),
                    "invoiced_quantity": "2.000",
                    "unit_price": "2.50",
                }
            ],
        },
        format="json",
    )
    assert hospital_invoice.status_code == 201, hospital_invoice.content


@pytest.mark.django_db
def test_receipt_requires_approved_po_and_enforces_quantity_without_stock_posting(procurement_records):
    context = procurement_records
    supplier = Supplier.objects.create(supplier_code="SUP-2", name="Supplier Two")
    order = PurchaseOrder.objects.create(supplier=supplier, created_by=context.user)
    line = PurchaseOrderLine.objects.create(
        purchase_order=order,
        description="Masks",
        quantity=Decimal("5"),
        unit_of_measure="box",
        unit_price=Decimal("1.00"),
    )
    data = {
        "delivery_reference": "DEL-1",
        "received_at": datetime(2026, 12, 1, tzinfo=UTC),
        "purchase_order_id": order.id,
        "lines": [{"purchase_order_line_id": line.id, "quantity_received": Decimal("5")}],
    }
    with patch("apps.procurement.services._audit") as audit_mock:
        with pytest.raises(ValidationError, match="approved purchase order"):
            create_goods_receipt(request=context.request, data={**data, "lines": [dict(data["lines"][0])]})
        order.status = PurchaseOrderStatus.APPROVED
        order.save(update_fields=["status"])
        receipt = create_goods_receipt(
            request=context.request,
            data={**data, "lines": [dict(data["lines"][0])]},
        )
        receipt_line = receipt.lines.get()
        audit_mock.reset_mock()
        with pytest.raises(ValidationError, match="inspected once per request"):
            inspect_goods_receipt(
                request=context.request,
                receipt=receipt,
                lines_data=[
                    {"receipt_line_id": receipt_line.id, "result": "passed"},
                    {"receipt_line_id": receipt_line.id, "result": "quarantined"},
                ],
            )
        receipt_line.refresh_from_db()
        assert receipt_line.inspection_status == ReceiptInspectionStatus.PENDING
        audit_mock.assert_not_called()
        inspect_goods_receipt(
            request=context.request,
            receipt=receipt,
            lines_data=[{"receipt_line_id": receipt_line.id, "result": "passed"}],
        )
        receipt_line.refresh_from_db()
        assert receipt_line.inspection_status == ReceiptInspectionStatus.PASSED
        with pytest.raises(ValidationError, match="cannot exceed the ordered quantity"):
            create_goods_receipt(
                request=context.request,
                data={**data, "delivery_reference": "DEL-2", "lines": [dict(data["lines"][0])]},
            )
    assert GoodsReceiptLine.objects.count() == 1
    assert not hasattr(order, "inventory_transactions")


@pytest.mark.django_db
def test_invoice_matching_reports_exact_variances_without_tolerance_or_posting(procurement_records):
    context = procurement_records
    supplier = Supplier.objects.create(supplier_code="SUP-3", name="Supplier Three")
    order = PurchaseOrder.objects.create(supplier=supplier, created_by=context.user)
    po_line = PurchaseOrderLine.objects.create(
        purchase_order=order,
        description="Gauze",
        quantity=Decimal("2"),
        unit_of_measure="pack",
        unit_price=Decimal("3.00"),
    )
    invoice = SupplierInvoice.objects.create(
        supplier=supplier,
        purchase_order=order,
        invoice_number="INV-1",
        invoice_date=date(2026, 12, 1),
        submitted_amount=Decimal("6.00"),
        recorded_by=context.user,
    )
    SupplierInvoiceLine.objects.create(
        invoice=invoice,
        purchase_order_line=po_line,
        invoiced_quantity=Decimal("2"),
        unit_price=Decimal("3.00"),
    )
    with patch("apps.procurement.services._audit"):
        goods_receipt = GoodsReceipt.objects.create(
            id="7f24d93d-810c-4f8a-a8e1-08d547e69df1",
            purchase_order=order,
            received_at=datetime(2026, 12, 1, tzinfo=UTC),
            received_by=context.user,
        )
    GoodsReceiptLine.objects.create(
        goods_receipt=goods_receipt,
        purchase_order_line=po_line,
        quantity_received=Decimal("2"),
        inspection_status=ReceiptInspectionStatus.PASSED,
    )
    comparison = compare_supplier_invoice(invoice)
    assert comparison["comparison_result"] == "exact_match"
    assert comparison["variance_tolerance_applied"] is False
    assert comparison["posting_status"] == "not_posted"
