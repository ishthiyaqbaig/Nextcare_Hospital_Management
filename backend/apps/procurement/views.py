from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.views import APIView

from apps.common.exceptions import api_error
from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction, RolePermission, ScopeType
from apps.iam.permissions import PortalPermission
from apps.iam.services import active_grants_for_user

from .models import (
    GoodsReceipt,
    PurchaseOrder,
    PurchaseRequisition,
    Supplier,
    SupplierInvoice,
    SupplierQuotation,
)
from .serializers import (
    GoodsReceiptCreateSerializer,
    GoodsReceiptInspectionSerializer,
    GoodsReceiptSerializer,
    PurchaseOrderCreateSerializer,
    PurchaseOrderSerializer,
    PurchaseRequisitionCreateSerializer,
    PurchaseRequisitionSerializer,
    QuotationComparisonSerializer,
    SupplierCreateSerializer,
    SupplierInvoiceCreateSerializer,
    SupplierInvoiceMatchSerializer,
    SupplierInvoiceSerializer,
    SupplierQuotationCreateSerializer,
    SupplierQuotationSerializer,
    SupplierSerializer,
)
from .services import (
    ProcurementPolicyPending,
    approve_record,
    compare_quotations,
    compare_supplier_invoice,
    create_goods_receipt,
    create_purchase_order,
    create_quotation,
    create_requisition,
    create_supplier,
    create_supplier_invoice,
    inspect_goods_receipt,
    submit_purchase_order,
    submit_requisition,
)

ROLES = ("R-01", "R-13", "R-16")
WORKSPACE = ("supply-chain",)


def _policy_pending_response(request, exc):
    return api_error(
        code="PROCUREMENT_POLICY_PENDING",
        message=str(exc),
        status_code=status.HTTP_409_CONFLICT,
        request=request,
    )


def _authorized_department_id(request, resource_code, action):
    grant = getattr(request, "active_grant", None)
    if grant is None:
        raise PermissionDenied("An active workspace grant is required.")
    scope_types = set(
        RolePermission.objects.filter(
            role=grant.user_role.role,
            permission__module_code="FR-PRO",
            permission__resource_code=resource_code,
            permission__action=action,
        ).values_list("scope_type", flat=True)
    )
    if ScopeType.HOSPITAL in scope_types:
        return None
    if ScopeType.DEPARTMENT in scope_types:
        department_id = grant.user_role.department_id
        if department_id is not None:
            return department_id
    raise PermissionDenied("An authorized department assignment is required.")


def _require_hospital_scope(request, resource_code, action):
    if _authorized_department_id(request, resource_code, action) is not None:
        raise PermissionDenied("This shared resource requires hospital-scoped permission.")


def _grant_department_for_permission(request):
    grant_id = getattr(request.auth, "active_grant_id", None)
    if not grant_id or not request.user.is_authenticated:
        return None
    grant = active_grants_for_user(request.user).filter(id=grant_id).first()
    return grant.user_role.department_id if grant else None


class RequisitionDepartmentScopeMixin:
    def get_permission_department_id(self, request):
        if request.method == "POST" and request.data.get("department_id"):
            return request.data["department_id"]

        requisition_id = getattr(self, "kwargs", {}).get("requisition_id")
        if requisition_id:
            return PurchaseRequisition.objects.filter(id=requisition_id).values_list(
                "department_id", flat=True
            ).first()

        requested_department_id = request.query_params.get("department_id")
        if requested_department_id:
            return requested_department_id

        return _grant_department_for_permission(request)


class RequisitionReferenceScopeMixin:
    def get_permission_department_id(self, request):
        requisition_id = (
            request.data.get("requisition_id")
            if request.method == "POST"
            else request.query_params.get("requisition_id")
        )
        requisition_id = requisition_id or getattr(self, "kwargs", {}).get("requisition_id")
        if requisition_id:
            return PurchaseRequisition.objects.filter(id=requisition_id).values_list(
                "department_id", flat=True
            ).first()
        return _grant_department_for_permission(request)


class PurchaseOrderReferenceScopeMixin:
    def get_permission_department_id(self, request):
        order_id = getattr(self, "kwargs", {}).get("order_id")
        if order_id:
            return PurchaseOrder.objects.filter(id=order_id).values_list(
                "requisition__department_id", flat=True
            ).first()
        if request.method == "POST":
            requisition_id = request.data.get("requisition_id")
            if requisition_id:
                return PurchaseRequisition.objects.filter(id=requisition_id).values_list(
                    "department_id", flat=True
                ).first()
            quotation_id = request.data.get("quotation_id")
            if quotation_id:
                return SupplierQuotation.objects.filter(id=quotation_id).values_list(
                    "requisition__department_id", flat=True
                ).first()
        return _grant_department_for_permission(request)


class GoodsReceiptDepartmentScopeMixin:
    def get_permission_department_id(self, request):
        receipt_id = getattr(self, "kwargs", {}).get("receipt_id")
        if receipt_id:
            return GoodsReceipt.objects.filter(id=receipt_id).values_list(
                "purchase_order__requisition__department_id", flat=True
            ).first()

        purchase_order_id = (
            request.data.get("purchase_order_id")
            if request.method == "POST"
            else request.query_params.get("purchase_order_id")
        )
        if purchase_order_id:
            return PurchaseOrder.objects.filter(id=purchase_order_id).values_list(
                "requisition__department_id", flat=True
            ).first()
        return _grant_department_for_permission(request)


class SupplierInvoiceDepartmentScopeMixin:
    def get_permission_department_id(self, request):
        invoice_id = getattr(self, "kwargs", {}).get("invoice_id")
        if invoice_id:
            return SupplierInvoice.objects.filter(id=invoice_id).values_list(
                "purchase_order__requisition__department_id", flat=True
            ).first()

        purchase_order_id = (
            request.data.get("purchase_order_id")
            if request.method == "POST"
            else request.query_params.get("purchase_order_id")
        )
        if purchase_order_id:
            return PurchaseOrder.objects.filter(id=purchase_order_id).values_list(
                "requisition__department_id", flat=True
            ).first()
        return _grant_department_for_permission(request)


class SupplierListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    permission_map = {
        "GET": [("FR-PRO", "suppliers", PermissionAction.VIEW)],
        "POST": [("FR-PRO", "suppliers", PermissionAction.CREATE)],
    }
    audit_module_code = "FR-PRO"
    audit_resource_type = "Supplier"

    @extend_schema(
        operation_id="api_v1_procurement_suppliers_list",
        summary="List and search procurement suppliers",
        parameters=[
            OpenApiParameter("search", OpenApiTypes.STR, OpenApiParameter.QUERY),
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
        ],
        responses={200: SupplierSerializer(many=True), 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def get(self, request):
        _require_hospital_scope(request, "suppliers", PermissionAction.VIEW)
        queryset = Supplier.objects.all()
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(supplier_code__icontains=search)
                | Q(name__icontains=search)
                | Q(contact_name__icontains=search)
            )
        return paginate_queryset(queryset, request, SupplierSerializer)

    @extend_schema(
        operation_id="api_v1_procurement_suppliers_create",
        summary="Create a procurement supplier record",
        request=SupplierCreateSerializer,
        responses={201: SupplierSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request):
        _require_hospital_scope(request, "suppliers", PermissionAction.CREATE)
        serializer = SupplierCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        supplier = create_supplier(request=request, data=dict(serializer.validated_data))
        return api_success(
            SupplierSerializer(supplier).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class PurchaseRequisitionListCreateView(RequisitionDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    permission_map = {
        "GET": [("FR-PRO", "requisitions", PermissionAction.VIEW)],
        "POST": [("FR-PRO", "requisitions", PermissionAction.CREATE)],
    }
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseRequisition"

    @extend_schema(
        operation_id="api_v1_procurement_requisitions_list",
        summary="List purchase requisitions",
        parameters=[
            OpenApiParameter("department_id", OpenApiTypes.UUID, OpenApiParameter.QUERY),
            OpenApiParameter("status", OpenApiTypes.STR, OpenApiParameter.QUERY),
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
        ],
        responses={200: PurchaseRequisitionSerializer(many=True), 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def get(self, request):
        authorized_department_id = _authorized_department_id(
            request, "requisitions", PermissionAction.VIEW
        )
        queryset = PurchaseRequisition.objects.select_related(
            "department", "requested_by"
        ).prefetch_related("lines")
        requested_department_id = request.query_params.get("department_id")
        if (
            authorized_department_id is not None
            and requested_department_id
            and str(requested_department_id) != str(authorized_department_id)
        ):
            raise PermissionDenied("Requisitions are limited to your authorized department.")
        if authorized_department_id is not None:
            queryset = queryset.filter(department_id=authorized_department_id)
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return paginate_queryset(queryset, request, PurchaseRequisitionSerializer)

    @extend_schema(
        operation_id="api_v1_procurement_requisitions_create",
        summary="Create a purchase requisition",
        request=PurchaseRequisitionCreateSerializer,
        responses={201: PurchaseRequisitionSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request):
        serializer = PurchaseRequisitionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        authorized_department_id = _authorized_department_id(
            request, "requisitions", PermissionAction.CREATE
        )
        if (
            authorized_department_id is not None
            and str(serializer.validated_data["department_id"]) != str(authorized_department_id)
        ):
            raise PermissionDenied("Requisitions can only be created for your authorized department.")
        requisition = create_requisition(
            request=request, data=dict(serializer.validated_data)
        )
        return api_success(
            PurchaseRequisitionSerializer(requisition).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class PurchaseRequisitionDetailView(RequisitionDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "requisitions", PermissionAction.VIEW)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseRequisition"

    @extend_schema(
        operation_id="api_v1_procurement_requisitions_retrieve",
        summary="Retrieve a purchase requisition",
        responses={200: PurchaseRequisitionSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Procurement"],
    )
    def get(self, request, requisition_id):
        authorized_department_id = _authorized_department_id(
            request, "requisitions", PermissionAction.VIEW
        )
        queryset = PurchaseRequisition.objects.select_related(
            "department", "requested_by"
        ).prefetch_related("lines")
        if authorized_department_id is not None:
            queryset = queryset.filter(department_id=authorized_department_id)
        requisition = get_object_or_404(queryset, id=requisition_id)
        return api_success(PurchaseRequisitionSerializer(requisition).data, request=request)


class PurchaseRequisitionSubmitView(RequisitionDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "requisitions", PermissionAction.UPDATE)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseRequisition"

    @extend_schema(
        operation_id="api_v1_procurement_requisitions_submit_create",
        summary="Submit a requisition into the approval workflow",
        request=None,
        responses={200: PurchaseRequisitionSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request, requisition_id):
        authorized_department_id = _authorized_department_id(
            request, "requisitions", PermissionAction.UPDATE
        )
        queryset = PurchaseRequisition.objects.all()
        if authorized_department_id is not None:
            queryset = queryset.filter(department_id=authorized_department_id)
        requisition = get_object_or_404(queryset, id=requisition_id)
        try:
            requisition = submit_requisition(request=request, requisition=requisition)
        except ProcurementPolicyPending as exc:
            return _policy_pending_response(request, exc)
        return api_success(PurchaseRequisitionSerializer(requisition).data, request=request)


class PurchaseRequisitionApproveView(RequisitionDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "requisitions", PermissionAction.APPROVE)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseRequisition"

    @extend_schema(
        operation_id="api_v1_procurement_requisitions_approve_create",
        summary="Approve a purchase requisition when approved policy is available",
        description="Currently returns 409 because the PO limits and maker/checker policy are not approved.",
        request=None,
        responses={200: PurchaseRequisitionSerializer, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Procurement"],
    )
    def post(self, request, requisition_id):
        authorized_department_id = _authorized_department_id(
            request, "requisitions", PermissionAction.APPROVE
        )
        queryset = PurchaseRequisition.objects.all()
        if authorized_department_id is not None:
            queryset = queryset.filter(department_id=authorized_department_id)
        requisition = get_object_or_404(queryset, id=requisition_id)
        try:
            approve_record(request=request, record=requisition, record_type="Requisition")
        except ProcurementPolicyPending as exc:
            return _policy_pending_response(request, exc)
        raise ValidationError("Approval policy unexpectedly allowed no state transition.")


class SupplierQuotationListCreateView(RequisitionReferenceScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    permission_map = {
        "GET": [("FR-PRO", "quotations", PermissionAction.VIEW)],
        "POST": [("FR-PRO", "quotations", PermissionAction.CREATE)],
    }
    audit_module_code = "FR-PRO"
    audit_resource_type = "SupplierQuotation"

    @extend_schema(
        operation_id="api_v1_procurement_quotations_list",
        summary="List supplier quotations",
        parameters=[
            OpenApiParameter("requisition_id", OpenApiTypes.UUID, OpenApiParameter.QUERY),
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
        ],
        responses={200: SupplierQuotationSerializer(many=True), 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def get(self, request):
        authorized_department_id = _authorized_department_id(
            request, "quotations", PermissionAction.VIEW
        )
        queryset = SupplierQuotation.objects.select_related(
            "supplier", "requisition"
        ).prefetch_related("lines__requisition_line")
        requisition_id = request.query_params.get("requisition_id")
        if requisition_id:
            if authorized_department_id is not None and not PurchaseRequisition.objects.filter(
                id=requisition_id, department_id=authorized_department_id
            ).exists():
                raise PermissionDenied("Quotations are limited to your authorized department.")
            queryset = queryset.filter(requisition_id=requisition_id)
        elif authorized_department_id is not None:
            queryset = queryset.filter(requisition__department_id=authorized_department_id)
        return paginate_queryset(queryset, request, SupplierQuotationSerializer)

    @extend_schema(
        operation_id="api_v1_procurement_quotations_create",
        summary="Record a supplier quotation",
        request=SupplierQuotationCreateSerializer,
        responses={201: SupplierQuotationSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request):
        serializer = SupplierQuotationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        authorized_department_id = _authorized_department_id(
            request, "quotations", PermissionAction.CREATE
        )
        if authorized_department_id is not None and not PurchaseRequisition.objects.filter(
            id=serializer.validated_data["requisition_id"],
            department_id=authorized_department_id,
        ).exists():
            raise PermissionDenied("Quotations can only be recorded for your authorized department.")
        quotation = create_quotation(request=request, data=dict(serializer.validated_data))
        return api_success(
            SupplierQuotationSerializer(quotation).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class QuotationComparisonView(RequisitionReferenceScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "quotations", PermissionAction.VIEW)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "SupplierQuotation"

    @extend_schema(
        operation_id="api_v1_procurement_quotations_compare_retrieve",
        summary="Compare quotation line prices for a requisition",
        description="Provides a side-by-side price comparison only; it does not select or award a supplier.",
        responses={200: QuotationComparisonSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Procurement"],
    )
    def get(self, request, requisition_id):
        authorized_department_id = _authorized_department_id(
            request, "quotations", PermissionAction.VIEW
        )
        queryset = PurchaseRequisition.objects.all()
        if authorized_department_id is not None:
            queryset = queryset.filter(department_id=authorized_department_id)
        requisition = get_object_or_404(queryset, id=requisition_id)
        return api_success(compare_quotations(requisition), request=request)


class PurchaseOrderListCreateView(PurchaseOrderReferenceScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    permission_map = {
        "GET": [("FR-PRO", "purchase_orders", PermissionAction.VIEW)],
        "POST": [("FR-PRO", "purchase_orders", PermissionAction.CREATE)],
    }
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseOrder"

    @extend_schema(
        operation_id="api_v1_procurement_orders_list",
        summary="List purchase orders",
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, OpenApiParameter.QUERY),
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
        ],
        responses={200: PurchaseOrderSerializer(many=True), 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def get(self, request):
        authorized_department_id = _authorized_department_id(
            request, "purchase_orders", PermissionAction.VIEW
        )
        queryset = PurchaseOrder.objects.select_related("supplier", "requisition", "quotation").prefetch_related(
            "lines"
        )
        if authorized_department_id is not None:
            queryset = queryset.filter(requisition__department_id=authorized_department_id)
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return paginate_queryset(queryset, request, PurchaseOrderSerializer)

    @extend_schema(
        operation_id="api_v1_procurement_orders_create",
        summary="Create a draft purchase order",
        description="Creates a draft only; no supplier award or order approval is inferred.",
        request=PurchaseOrderCreateSerializer,
        responses={201: PurchaseOrderSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request):
        serializer = PurchaseOrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        authorized_department_id = _authorized_department_id(
            request, "purchase_orders", PermissionAction.CREATE
        )
        if authorized_department_id is not None:
            requisition_id = serializer.validated_data.get("requisition_id")
            quotation_id = serializer.validated_data.get("quotation_id")
            if requisition_id:
                in_scope = PurchaseRequisition.objects.filter(
                    id=requisition_id, department_id=authorized_department_id
                ).exists()
            elif quotation_id:
                in_scope = SupplierQuotation.objects.filter(
                    id=quotation_id, requisition__department_id=authorized_department_id
                ).exists()
            else:
                in_scope = False
            if not in_scope:
                raise PermissionDenied("Purchase orders require a requisition from your authorized department.")
        order = create_purchase_order(request=request, data=dict(serializer.validated_data))
        return api_success(
            PurchaseOrderSerializer(order).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class PurchaseOrderDetailView(PurchaseOrderReferenceScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "purchase_orders", PermissionAction.VIEW)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseOrder"

    @extend_schema(
        operation_id="api_v1_procurement_orders_retrieve",
        summary="Retrieve a purchase order and its lines",
        responses={200: PurchaseOrderSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Procurement"],
    )
    def get(self, request, order_id):
        authorized_department_id = _authorized_department_id(
            request, "purchase_orders", PermissionAction.VIEW
        )
        queryset = PurchaseOrder.objects.select_related(
            "supplier", "requisition", "quotation"
        ).prefetch_related("lines")
        if authorized_department_id is not None:
            queryset = queryset.filter(requisition__department_id=authorized_department_id)
        order = get_object_or_404(queryset, id=order_id)
        return api_success(PurchaseOrderSerializer(order).data, request=request)


class PurchaseOrderSubmitView(PurchaseOrderReferenceScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "purchase_orders", PermissionAction.UPDATE)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseOrder"

    @extend_schema(
        operation_id="api_v1_procurement_orders_submit_create",
        summary="Submit a draft purchase order for approval",
        request=None,
        responses={200: PurchaseOrderSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request, order_id):
        authorized_department_id = _authorized_department_id(
            request, "purchase_orders", PermissionAction.UPDATE
        )
        queryset = PurchaseOrder.objects.all()
        if authorized_department_id is not None:
            queryset = queryset.filter(requisition__department_id=authorized_department_id)
        order = get_object_or_404(queryset, id=order_id)
        order = submit_purchase_order(request=request, order=order)
        return api_success(PurchaseOrderSerializer(order).data, request=request)


class PurchaseOrderApproveView(PurchaseOrderReferenceScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "purchase_orders", PermissionAction.APPROVE)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "PurchaseOrder"

    @extend_schema(
        operation_id="api_v1_procurement_orders_approve_create",
        summary="Approve a purchase order when approved policy is available",
        description="Currently returns 409 because approval limits and maker/checker policy are not approved.",
        request=None,
        responses={200: PurchaseOrderSerializer, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Procurement"],
    )
    def post(self, request, order_id):
        authorized_department_id = _authorized_department_id(
            request, "purchase_orders", PermissionAction.APPROVE
        )
        queryset = PurchaseOrder.objects.all()
        if authorized_department_id is not None:
            queryset = queryset.filter(requisition__department_id=authorized_department_id)
        order = get_object_or_404(queryset, id=order_id)
        try:
            approve_record(request=request, record=order, record_type="Purchase order")
        except ProcurementPolicyPending as exc:
            return _policy_pending_response(request, exc)
        raise ValidationError("Approval policy unexpectedly allowed no state transition.")


class GoodsReceiptListCreateView(GoodsReceiptDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    permission_map = {
        "GET": [("FR-PRO", "goods_receipts", PermissionAction.VIEW)],
        "POST": [("FR-PRO", "goods_receipts", PermissionAction.CREATE)],
    }
    audit_module_code = "FR-PRO"
    audit_resource_type = "GoodsReceipt"

    @extend_schema(
        operation_id="api_v1_procurement_goods_receipts_list",
        summary="List procurement goods receipts",
        parameters=[
            OpenApiParameter("purchase_order_id", OpenApiTypes.UUID, OpenApiParameter.QUERY),
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
        ],
        responses={200: GoodsReceiptSerializer(many=True), 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def get(self, request):
        authorized_department_id = _authorized_department_id(
            request, "goods_receipts", PermissionAction.VIEW
        )
        queryset = GoodsReceipt.objects.select_related("purchase_order", "received_by").prefetch_related(
            "lines__purchase_order_line"
        )
        purchase_order_id = request.query_params.get("purchase_order_id")
        if purchase_order_id:
            if authorized_department_id is not None and not PurchaseOrder.objects.filter(
                id=purchase_order_id, requisition__department_id=authorized_department_id
            ).exists():
                raise PermissionDenied("Goods receipts are limited to your authorized department.")
            queryset = queryset.filter(purchase_order_id=purchase_order_id)
        elif authorized_department_id is not None:
            queryset = queryset.filter(
                purchase_order__requisition__department_id=authorized_department_id
            )
        return paginate_queryset(queryset, request, GoodsReceiptSerializer)

    @extend_schema(
        operation_id="api_v1_procurement_goods_receipts_create",
        summary="Record receipt quantities and delivery reference",
        description="Records procurement receipt data only. It does not update inventory or post stock.",
        request=GoodsReceiptCreateSerializer,
        responses={201: GoodsReceiptSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request):
        serializer = GoodsReceiptCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        authorized_department_id = _authorized_department_id(
            request, "goods_receipts", PermissionAction.CREATE
        )
        if authorized_department_id is not None and not PurchaseOrder.objects.filter(
            id=serializer.validated_data["purchase_order_id"],
            requisition__department_id=authorized_department_id,
        ).exists():
            raise PermissionDenied("Goods receipts require a purchase order from your authorized department.")
        receipt = create_goods_receipt(request=request, data=dict(serializer.validated_data))
        return api_success(
            GoodsReceiptSerializer(receipt).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class GoodsReceiptDetailView(GoodsReceiptDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "goods_receipts", PermissionAction.VIEW)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "GoodsReceipt"

    @extend_schema(
        operation_id="api_v1_procurement_goods_receipts_retrieve",
        summary="Retrieve a goods receipt and inspection records",
        responses={200: GoodsReceiptSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Procurement"],
    )
    def get(self, request, receipt_id):
        authorized_department_id = _authorized_department_id(
            request, "goods_receipts", PermissionAction.VIEW
        )
        queryset = GoodsReceipt.objects.select_related(
            "purchase_order", "received_by"
        ).prefetch_related("lines__purchase_order_line")
        if authorized_department_id is not None:
            queryset = queryset.filter(
                purchase_order__requisition__department_id=authorized_department_id
            )
        receipt = get_object_or_404(queryset, id=receipt_id)
        return api_success(GoodsReceiptSerializer(receipt).data, request=request)


class GoodsReceiptInspectView(GoodsReceiptDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "inspections", PermissionAction.CREATE)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "GoodsReceipt"

    @extend_schema(
        operation_id="api_v1_procurement_goods_receipts_inspect_create",
        summary="Record passed or quarantined goods receipt inspection results",
        description="Inspection records do not post, release, or otherwise change FR-INV stock.",
        request=GoodsReceiptInspectionSerializer,
        responses={200: GoodsReceiptSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request, receipt_id):
        authorized_department_id = _authorized_department_id(
            request, "inspections", PermissionAction.CREATE
        )
        queryset = GoodsReceipt.objects.all()
        if authorized_department_id is not None:
            queryset = queryset.filter(
                purchase_order__requisition__department_id=authorized_department_id
            )
        receipt = get_object_or_404(queryset, id=receipt_id)
        serializer = GoodsReceiptInspectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt = inspect_goods_receipt(
            request=request, receipt=receipt, lines_data=serializer.validated_data["lines"]
        )
        receipt.refresh_from_db()
        return api_success(GoodsReceiptSerializer(receipt).data, request=request)


class SupplierInvoiceListCreateView(SupplierInvoiceDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    permission_map = {
        "GET": [("FR-PRO", "supplier_invoices", PermissionAction.VIEW)],
        "POST": [("FR-PRO", "supplier_invoices", PermissionAction.CREATE)],
    }
    audit_module_code = "FR-PRO"
    audit_resource_type = "SupplierInvoice"

    @extend_schema(
        operation_id="api_v1_procurement_supplier_invoices_list",
        summary="List supplier invoice records",
        parameters=[
            OpenApiParameter("purchase_order_id", OpenApiTypes.UUID, OpenApiParameter.QUERY),
            OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY),
        ],
        responses={200: SupplierInvoiceSerializer(many=True), 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def get(self, request):
        authorized_department_id = _authorized_department_id(
            request, "supplier_invoices", PermissionAction.VIEW
        )
        queryset = SupplierInvoice.objects.select_related("supplier", "purchase_order").prefetch_related(
            "lines__purchase_order_line"
        )
        purchase_order_id = request.query_params.get("purchase_order_id")
        if purchase_order_id:
            if authorized_department_id is not None and not PurchaseOrder.objects.filter(
                id=purchase_order_id, requisition__department_id=authorized_department_id
            ).exists():
                raise PermissionDenied("Supplier invoices are limited to your authorized department.")
            queryset = queryset.filter(purchase_order_id=purchase_order_id)
        elif authorized_department_id is not None:
            queryset = queryset.filter(
                purchase_order__requisition__department_id=authorized_department_id
            )
        return paginate_queryset(queryset, request, SupplierInvoiceSerializer)

    @extend_schema(
        operation_id="api_v1_procurement_supplier_invoices_create",
        summary="Record a supplier invoice for comparison",
        description="Records invoice data for three-way comparison only; no variance tolerance or AP posting is applied.",
        request=SupplierInvoiceCreateSerializer,
        responses={201: SupplierInvoiceSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Procurement"],
    )
    def post(self, request):
        serializer = SupplierInvoiceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        authorized_department_id = _authorized_department_id(
            request, "supplier_invoices", PermissionAction.CREATE
        )
        if authorized_department_id is not None and not PurchaseOrder.objects.filter(
            id=serializer.validated_data["purchase_order_id"],
            requisition__department_id=authorized_department_id,
        ).exists():
            raise PermissionDenied("Supplier invoices require a purchase order from your authorized department.")
        invoice = create_supplier_invoice(request=request, data=dict(serializer.validated_data))
        return api_success(
            SupplierInvoiceSerializer(invoice).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class SupplierInvoiceMatchView(SupplierInvoiceDepartmentScopeMixin, APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = WORKSPACE
    allowed_role_codes = ROLES
    required_permissions = [("FR-PRO", "supplier_invoices", PermissionAction.VIEW)]
    audit_module_code = "FR-PRO"
    audit_resource_type = "SupplierInvoice"

    @extend_schema(
        operation_id="api_v1_procurement_supplier_invoices_match_retrieve",
        summary="Compare supplier invoice, purchase order, and recorded receipt values",
        description="Returns exact differences without applying an unapproved tolerance, approving, or posting to finance.",
        responses={200: SupplierInvoiceMatchSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Procurement"],
    )
    def get(self, request, invoice_id):
        authorized_department_id = _authorized_department_id(
            request, "supplier_invoices", PermissionAction.VIEW
        )
        queryset = SupplierInvoice.objects.select_related(
            "purchase_order", "supplier"
        ).prefetch_related("purchase_order__lines", "lines__purchase_order_line")
        if authorized_department_id is not None:
            queryset = queryset.filter(
                purchase_order__requisition__department_id=authorized_department_id
            )
        invoice = get_object_or_404(queryset, id=invoice_id)
        return api_success(compare_supplier_invoice(invoice), request=request)
