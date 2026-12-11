from django.db.models import Q
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.views import APIView

from apps.administration.services import allocate_sequence_number
from apps.common.queries import paginate_queryset, parse_bool_param
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission
from apps.iam.services import has_scoped_permission

from .models import (
    Asset,
    AssetCategory,
    AssetDisposalRecord,
    AssetTransfer,
    AssetVerification,
    AssetVerificationResult,
    BreakdownRecord,
    CalibrationRecord,
    MaintenancePlan,
    MaintenanceWorkOrder,
    WarrantyAmcContract,
)
from .serializers import (
    AssetAllocateSerializer,
    AssetAllocationSerializer,
    AssetCategorySerializer,
    AssetDisposalRecordSerializer,
    AssetSerializer,
    AssetStatusHistorySerializer,
    AssetStatusTransitionSerializer,
    AssetTransferSerializer,
    AssetVerificationResultSerializer,
    AssetVerificationSerializer,
    BreakdownCreateSerializer,
    BreakdownRecordSerializer,
    CalibrationRecordSerializer,
    MaintenancePlanSerializer,
    MaintenanceWorkOrderSerializer,
    WarrantyAmcContractSerializer,
    WorkOrderCloseSerializer,
)
from .services import (
    allocate_asset,
    approve_asset_disposal,
    approve_asset_transfer,
    build_asset_dashboard_summary,
    calculate_depreciation_preview,
    close_work_order,
    export_asset_register_csv,
    full_clean_drf,
    generate_due_preventive_work_orders,
    receive_asset_transfer,
    record_calibration,
    register_asset,
    report_breakdown,
    transition_asset_status,
)


def _get_or_404(model_or_qs, pk, label: str = "Record"):
    qs = model_or_qs if hasattr(model_or_qs, "filter") else model_or_qs.objects
    obj = qs.filter(pk=pk).first()
    if obj is None:
        raise NotFound(f"{label} not found.")
    return obj


def _has_ast_perm(request, resource: str, action: str) -> bool:
    grant = getattr(request, "active_grant", None)
    return has_scoped_permission(
        user=request.user,
        grant=grant,
        module_code="FR-AST",
        resource_code=resource,
        action=action,
        department_id=getattr(grant, "department_id", None),
    )


class AssetOverviewView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration", "finance"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetDashboard"
    permission_map = {"GET": [("FR-AST", "asset", PermissionAction.VIEW)]}

    @extend_schema(responses={200: OpenApiTypes.OBJECT}, tags=["Assets (FR-AST)"])
    def get(self, request):
        return api_success(build_asset_dashboard_summary(), request=request)


class AssetCategoryListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetCategory"
    permission_map = {
        "GET": [("FR-AST", "master_data", PermissionAction.VIEW)],
        "POST": [("FR-AST", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(responses={200: AssetCategorySerializer(many=True)}, tags=["Assets (FR-AST)"])
    def get(self, request):
        qs = AssetCategory.objects.all()
        active = parse_bool_param(request, "is_active")
        if active is not None:
            qs = qs.filter(is_active=active)
        return paginate_queryset(qs, request=request, serializer_class=AssetCategorySerializer)

    @extend_schema(
        request=AssetCategorySerializer,
        responses={201: AssetCategorySerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = AssetCategorySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        instance = AssetCategory(
            **ser.validated_data,
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        full_clean_drf(instance)
        instance.save()
        return api_success(
            AssetCategorySerializer(instance).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration", "finance"]
    audit_module_code = "FR-AST"
    audit_resource_type = "Asset"
    permission_map = {
        "GET": [("FR-AST", "asset", PermissionAction.VIEW)],
        "POST": [("FR-AST", "asset", PermissionAction.CREATE)],
    }

    @extend_schema(
        parameters=[
            OpenApiParameter("search", OpenApiTypes.STR),
            OpenApiParameter("category_id", OpenApiTypes.UUID),
            OpenApiParameter("department_id", OpenApiTypes.UUID),
            OpenApiParameter("operational_status", OpenApiTypes.STR),
        ],
        responses={200: AssetSerializer(many=True)},
        tags=["Assets (FR-AST)"],
    )
    def get(self, request):
        qs = Asset.objects.select_related(
            "category", "current_department", "responsible_employee"
        ).all()
        q = request.query_params.get("search")
        if q:
            qs = qs.filter(
                Q(asset_code__icontains=q)
                | Q(asset_tag_number__icontains=q)
                | Q(serial_number__icontains=q)
                | Q(barcode_value__icontains=q)
                | Q(name__icontains=q)
            )
        cat_id = request.query_params.get("category_id")
        if cat_id:
            qs = qs.filter(category_id=cat_id)
        dept_id = request.query_params.get("department_id")
        if dept_id:
            qs = qs.filter(current_department_id=dept_id)
        op_status = request.query_params.get("operational_status")
        if op_status:
            qs = qs.filter(operational_status=op_status)
        return paginate_queryset(qs, request=request, serializer_class=AssetSerializer)

    @extend_schema(request=AssetSerializer, responses={201: AssetSerializer}, tags=["Assets (FR-AST)"])
    def post(self, request):
        ser = AssetSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        asset = register_asset(
            validated_data=ser.validated_data,
            actor_user=request.user,
            request=request,
        )
        return api_success(
            AssetSerializer(asset).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetDetailView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration", "finance"]
    audit_module_code = "FR-AST"
    audit_resource_type = "Asset"
    permission_map = {"GET": [("FR-AST", "asset", PermissionAction.VIEW)]}

    @extend_schema(responses={200: OpenApiTypes.OBJECT}, tags=["Assets (FR-AST)"])
    def get(self, request, asset_id):
        asset = _get_or_404(
            Asset.objects.select_related("category", "current_department", "responsible_employee"),
            asset_id,
            "Asset",
        )
        data = AssetSerializer(asset).data
        data["depreciation_preview"] = calculate_depreciation_preview(asset)
        data["status_history"] = AssetStatusHistorySerializer(
            asset.status_history.all()[:20], many=True
        ).data
        return api_success(data, request=request)


class AssetAllocateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetAllocation"
    permission_map = {"POST": [("FR-AST", "asset", PermissionAction.UPDATE)]}

    @extend_schema(
        request=AssetAllocateSerializer,
        responses={201: AssetAllocationSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request, asset_id):
        asset = _get_or_404(Asset, asset_id, "Asset")
        ser = AssetAllocateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        alloc = allocate_asset(
            asset=asset,
            **ser.validated_data,
            actor_user=request.user,
            request=request,
        )
        return api_success(
            AssetAllocationSerializer(alloc).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetStatusTransitionView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "Asset"
    permission_map = {"POST": [("FR-AST", "asset", PermissionAction.UPDATE)]}

    @extend_schema(
        request=AssetStatusTransitionSerializer,
        responses={200: AssetSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request, asset_id):
        asset = _get_or_404(Asset, asset_id, "Asset")
        ser = AssetStatusTransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        updated = transition_asset_status(
            asset=asset,
            **ser.validated_data,
            actor_user=request.user,
            request=request,
        )
        return api_success(AssetSerializer(updated).data, request=request)


class AssetRegisterCsvExportView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration", "finance"]
    audit_module_code = "FR-AST"
    audit_resource_type = "Asset"
    permission_map = {"GET": [("FR-AST", "report", PermissionAction.VIEW)]}

    @extend_schema(responses={200: OpenApiTypes.STR}, tags=["Assets (FR-AST)"])
    def get(self, request):
        resp = HttpResponse(export_asset_register_csv(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="lksh-asset-register.csv"'
        return resp


class AssetTransferListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetTransfer"
    permission_map = {
        "GET": [("FR-AST", "transfer", PermissionAction.VIEW)],
        "POST": [("FR-AST", "transfer", PermissionAction.CREATE)],
    }

    @extend_schema(responses={200: AssetTransferSerializer(many=True)}, tags=["Assets (FR-AST)"])
    def get(self, request):
        qs = AssetTransfer.objects.select_related(
            "asset", "source_department", "destination_department"
        ).all()
        return paginate_queryset(qs, request=request, serializer_class=AssetTransferSerializer)

    @extend_schema(
        request=AssetTransferSerializer,
        responses={201: AssetTransferSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = AssetTransferSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        asset = ser.validated_data["asset"]
        tx_num, _, _ = allocate_sequence_number("AST_XFER", default_prefix="ASTX", default_padding=6)
        transfer = AssetTransfer.objects.create(
            transfer_number=tx_num,
            asset=asset,
            source_department=ser.validated_data.get("source_department") or asset.current_department,
            destination_department=ser.validated_data["destination_department"],
            source_location=ser.validated_data.get("source_location") or asset.location_label,
            destination_location=ser.validated_data["destination_location"],
            reason=ser.validated_data["reason"],
            requested_by_id=request.user.id,
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        return api_success(
            AssetTransferSerializer(transfer).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetTransferActionView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetTransfer"
    permission_map = {"POST": [("FR-AST", "transfer", PermissionAction.UPDATE)]}

    @extend_schema(
        operation_id="ast_transfer_action",
        request=None,
        responses={200: AssetTransferSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request, transfer_id, action_name):
        transfer = _get_or_404(AssetTransfer, transfer_id, "AssetTransfer")
        if action_name == "approve":
            if not _has_ast_perm(request, "transfer", PermissionAction.APPROVE):
                raise PermissionDenied("Transfer approval permission required.")
            updated = approve_asset_transfer(
                transfer=transfer, actor_user=request.user, request=request
            )
        elif action_name == "receive":
            updated = receive_asset_transfer(
                transfer=transfer, actor_user=request.user, request=request
            )
        else:
            raise NotFound("Unknown transfer action.")
        return api_success(AssetTransferSerializer(updated).data, request=request)


class MaintenancePlanListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "MaintenancePlan"
    permission_map = {
        "GET": [("FR-AST", "maintenance", PermissionAction.VIEW)],
        "POST": [("FR-AST", "maintenance", PermissionAction.CREATE)],
    }

    @extend_schema(responses={200: MaintenancePlanSerializer(many=True)}, tags=["Assets (FR-AST)"])
    def get(self, request):
        qs = MaintenancePlan.objects.select_related("asset").all()
        return paginate_queryset(qs, request=request, serializer_class=MaintenancePlanSerializer)

    @extend_schema(
        request=MaintenancePlanSerializer,
        responses={201: MaintenancePlanSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = MaintenancePlanSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        instance = MaintenancePlan(
            **ser.validated_data,
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        full_clean_drf(instance)
        instance.save()
        return api_success(
            MaintenancePlanSerializer(instance).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class GenerateDuePreventiveWorkOrdersView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "MaintenanceWorkOrder"
    permission_map = {"POST": [("FR-AST", "maintenance", PermissionAction.CREATE)]}

    @extend_schema(
        request=None,
        responses={201: MaintenanceWorkOrderSerializer(many=True)},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        orders = generate_due_preventive_work_orders(
            actor_user=request.user, request=request
        )
        return api_success(
            MaintenanceWorkOrderSerializer(orders, many=True).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class BreakdownListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "BreakdownRecord"
    permission_map = {
        "GET": [("FR-AST", "maintenance", PermissionAction.VIEW)],
        "POST": [("FR-AST", "maintenance", PermissionAction.CREATE)],
    }

    @extend_schema(responses={200: BreakdownRecordSerializer(many=True)}, tags=["Assets (FR-AST)"])
    def get(self, request):
        qs = BreakdownRecord.objects.select_related("asset").all()
        return paginate_queryset(qs, request=request, serializer_class=BreakdownRecordSerializer)

    @extend_schema(
        request=BreakdownCreateSerializer,
        responses={201: BreakdownRecordSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = BreakdownCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        bd = report_breakdown(
            **ser.validated_data, actor_user=request.user, request=request
        )
        return api_success(
            BreakdownRecordSerializer(bd).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class WorkOrderListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "MaintenanceWorkOrder"
    permission_map = {
        "GET": [("FR-AST", "maintenance", PermissionAction.VIEW)],
        "POST": [("FR-AST", "maintenance", PermissionAction.CREATE)],
    }

    @extend_schema(
        responses={200: MaintenanceWorkOrderSerializer(many=True)},
        tags=["Assets (FR-AST)"],
    )
    def get(self, request):
        qs = MaintenanceWorkOrder.objects.select_related("asset").all()
        return paginate_queryset(
            qs, request=request, serializer_class=MaintenanceWorkOrderSerializer
        )

    @extend_schema(
        request=MaintenanceWorkOrderSerializer,
        responses={201: MaintenanceWorkOrderSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = MaintenanceWorkOrderSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        wo_num = ser.validated_data.get("work_order_number") or allocate_sequence_number(
            "AST_WO", default_prefix="WO", default_padding=6
        )[0]
        wo = MaintenanceWorkOrder.objects.create(
            **{**ser.validated_data, "work_order_number": wo_num},
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        return api_success(
            MaintenanceWorkOrderSerializer(wo).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class WorkOrderCloseView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "MaintenanceWorkOrder"
    permission_map = {"POST": [("FR-AST", "maintenance", PermissionAction.UPDATE)]}

    @extend_schema(
        request=WorkOrderCloseSerializer,
        responses={200: MaintenanceWorkOrderSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request, work_order_id):
        wo = _get_or_404(MaintenanceWorkOrder, work_order_id, "MaintenanceWorkOrder")
        ser = WorkOrderCloseSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        closed = close_work_order(
            work_order=wo,
            **ser.validated_data,
            actor_user=request.user,
            request=request,
        )
        return api_success(MaintenanceWorkOrderSerializer(closed).data, request=request)


class CalibrationListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "CalibrationRecord"
    permission_map = {
        "GET": [("FR-AST", "calibration", PermissionAction.VIEW)],
        "POST": [("FR-AST", "calibration", PermissionAction.CREATE)],
    }

    @extend_schema(responses={200: CalibrationRecordSerializer(many=True)}, tags=["Assets (FR-AST)"])
    def get(self, request):
        qs = CalibrationRecord.objects.select_related("asset").all()
        return paginate_queryset(qs, request=request, serializer_class=CalibrationRecordSerializer)

    @extend_schema(
        request=CalibrationRecordSerializer,
        responses={201: CalibrationRecordSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = CalibrationRecordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        cal = record_calibration(
            validated_data=ser.validated_data,
            actor_user=request.user,
            request=request,
        )
        return api_success(
            CalibrationRecordSerializer(cal).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class WarrantyAmcContractListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "WarrantyAmcContract"
    permission_map = {
        "GET": [("FR-AST", "contract", PermissionAction.VIEW)],
        "POST": [("FR-AST", "contract", PermissionAction.CREATE)],
    }

    @extend_schema(
        responses={200: WarrantyAmcContractSerializer(many=True)},
        tags=["Assets (FR-AST)"],
    )
    def get(self, request):
        qs = WarrantyAmcContract.objects.select_related("asset").all()
        return paginate_queryset(qs, request=request, serializer_class=WarrantyAmcContractSerializer)

    @extend_schema(
        request=WarrantyAmcContractSerializer,
        responses={201: WarrantyAmcContractSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = WarrantyAmcContractSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        instance = WarrantyAmcContract(
            **ser.validated_data,
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        full_clean_drf(instance)
        instance.save()
        return api_success(
            WarrantyAmcContractSerializer(instance).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetVerificationListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetVerification"
    permission_map = {
        "GET": [("FR-AST", "verification", PermissionAction.VIEW)],
        "POST": [("FR-AST", "verification", PermissionAction.CREATE)],
    }

    @extend_schema(
        responses={200: AssetVerificationSerializer(many=True)},
        tags=["Assets (FR-AST)"],
    )
    def get(self, request):
        qs = AssetVerification.objects.prefetch_related("results__asset").all()
        return paginate_queryset(qs, request=request, serializer_class=AssetVerificationSerializer)

    @extend_schema(
        request=AssetVerificationSerializer,
        responses={201: AssetVerificationSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = AssetVerificationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        v = AssetVerification.objects.create(
            **ser.validated_data,
            verified_by_id=request.user.id,
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        return api_success(
            AssetVerificationSerializer(v).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetVerificationResultCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetVerificationResult"
    permission_map = {"POST": [("FR-AST", "verification", PermissionAction.CREATE)]}

    @extend_schema(
        request=AssetVerificationResultSerializer,
        responses={201: AssetVerificationResultSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = AssetVerificationResultSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        res = AssetVerificationResult.objects.create(**ser.validated_data)
        return api_success(
            AssetVerificationResultSerializer(res).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetDisposalListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration", "finance"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetDisposalRecord"
    permission_map = {
        "GET": [("FR-AST", "disposal", PermissionAction.VIEW)],
        "POST": [("FR-AST", "disposal", PermissionAction.CREATE)],
    }

    @extend_schema(
        responses={200: AssetDisposalRecordSerializer(many=True)},
        tags=["Assets (FR-AST)"],
    )
    def get(self, request):
        qs = AssetDisposalRecord.objects.select_related("asset").all()
        return paginate_queryset(qs, request=request, serializer_class=AssetDisposalRecordSerializer)

    @extend_schema(
        request=AssetDisposalRecordSerializer,
        responses={201: AssetDisposalRecordSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request):
        ser = AssetDisposalRecordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        asset = ser.validated_data["asset"]
        disp_num, _, _ = allocate_sequence_number("AST_DISP", default_prefix="ASTD", default_padding=6)
        disp = AssetDisposalRecord.objects.create(
            **ser.validated_data,
            disposal_number=disp_num,
            book_value_at_disposal=asset.net_book_value,
            requested_by_id=request.user.id,
            created_by_id=request.user.id,
            updated_by_id=request.user.id,
        )
        return api_success(
            AssetDisposalRecordSerializer(disp).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class AssetDisposalApproveView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ["facilities", "administration", "finance"]
    audit_module_code = "FR-AST"
    audit_resource_type = "AssetDisposalRecord"
    permission_map = {"POST": [("FR-AST", "disposal", PermissionAction.APPROVE)]}

    @extend_schema(
        operation_id="ast_disposal_approve",
        request=None,
        responses={200: AssetDisposalRecordSerializer},
        tags=["Assets (FR-AST)"],
    )
    def post(self, request, disposal_id):
        disp = _get_or_404(AssetDisposalRecord, disposal_id, "AssetDisposalRecord")
        approved = approve_asset_disposal(
            disposal=disp, actor_user=request.user, request=request
        )
        return api_success(AssetDisposalRecordSerializer(approved).data, request=request)
