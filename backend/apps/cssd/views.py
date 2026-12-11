import csv

from django.db.models import Q
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.common.exceptions import NextCareApiError
from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.hr.models import Employee
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission

from .models import (
    AssemblyStatus,
    CssdInstrument,
    CssdInstrumentCategory,
    CssdInstrumentSet,
    CssdRecall,
    CssdReceipt,
    CssdReturn,
    CycleStatus,
    DecontaminationStatus,
    DecontaminationWorkOrder,
    SetAssemblyPackage,
    SterileDistribution,
    SterilizationBatch,
    SterilizationEquipment,
)
from .serializers import (
    BatchReleaseSerializer,
    CssdInstrumentCategorySerializer,
    CssdInstrumentSerializer,
    CssdInstrumentSetSerializer,
    CssdRecallCreateSerializer,
    CssdRecallSerializer,
    CssdReceiptSerializer,
    CssdReturnSerializer,
    DecontaminationAdvanceSerializer,
    DecontaminationWorkOrderSerializer,
    SetAssemblyPackageSerializer,
    SterileDistributionSerializer,
    SterilizationBatchCreateSerializer,
    SterilizationBatchSerializer,
    SterilizationCycleAdvanceSerializer,
    SterilizationEquipmentSerializer,
)
from .services import (
    advance_decontamination,
    advance_sterilization_cycle,
    assemble_and_package_set,
    create_equipment,
    create_instrument,
    create_instrument_category,
    create_instrument_set,
    create_sterilization_batch,
    distribute_sterile_package,
    initiate_recall,
    receive_dirty_instruments,
    record_return_and_reprocess,
    release_or_reject_batch,
)

CSSD_WORKSPACES = ("facilities", "administration", "operation-theatre")


def _get_or_404(model_or_qs, pk, *, resource_name: str):
    qs = model_or_qs if hasattr(model_or_qs, "filter") else model_or_qs.objects
    instance = qs.filter(id=pk).first()
    if instance is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message=f"{resource_name} was not found.",
            status_code=404,
        )
    return instance


class CssdOverviewView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdOverview"
    permission_map = {
        "GET": [("FR-CSSD", "dashboard", PermissionAction.VIEW)],
    }

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Get CSSD dashboard metrics",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        return api_success(
            {
                "dirty_receipts": CssdReceipt.objects.count(),
                "pending_decontamination": DecontaminationWorkOrder.objects.filter(
                    status__in=[
                        DecontaminationStatus.PENDING,
                        DecontaminationStatus.IN_PROGRESS,
                        DecontaminationStatus.REPROCESSING_REQUIRED,
                    ]
                ).count(),
                "packaged_awaiting_cycle": SetAssemblyPackage.objects.filter(
                    assembly_status=AssemblyStatus.PACKAGED
                ).count(),
                "active_cycles": SterilizationBatch.objects.filter(
                    cycle_status__in=[CycleStatus.CREATED, CycleStatus.LOADED, CycleStatus.RUNNING]
                ).count(),
                "batches_awaiting_release": SterilizationBatch.objects.filter(
                    cycle_status__in=[CycleStatus.COMPLETED, CycleStatus.MONITORING_PENDING]
                ).count(),
                "failed_batches": SterilizationBatch.objects.filter(
                    cycle_status__in=[CycleStatus.FAILED, CycleStatus.REJECTED]
                ).count(),
                "available_sterile_packages": SetAssemblyPackage.objects.filter(
                    assembly_status=AssemblyStatus.STERILE_STORED
                ).count(),
                "issued_packages": SetAssemblyPackage.objects.filter(
                    assembly_status=AssemblyStatus.ISSUED
                ).count(),
                "recalled_or_quarantined": SetAssemblyPackage.objects.filter(
                    assembly_status__in=[AssemblyStatus.RECALLED, AssemblyStatus.QUARANTINED]
                ).count(),
                "open_recalls": CssdRecall.objects.exclude(status="closed").count(),
            },
            request=request,
        )


class CssdCategoryListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdInstrumentCategory"
    permission_map = {
        "GET": [("FR-CSSD", "master_data", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List instrument categories", responses=CssdInstrumentCategorySerializer(many=True))
    def get(self, request):
        qs = CssdInstrumentCategory.objects.all()
        return paginate_queryset(qs, request=request, serializer_class=CssdInstrumentCategorySerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Create instrument category",
        request=CssdInstrumentCategorySerializer,
        responses=CssdInstrumentCategorySerializer,
    )
    def post(self, request):
        serializer = CssdInstrumentCategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cat = create_instrument_category(request=request, validated_data=serializer.validated_data)
        return api_success(
            CssdInstrumentCategorySerializer(cat).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CssdInstrumentListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdInstrument"
    permission_map = {
        "GET": [("FR-CSSD", "master_data", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List CSSD instruments", responses=CssdInstrumentSerializer(many=True))
    def get(self, request):
        qs = CssdInstrument.objects.select_related("category").all()
        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(instrument_code__icontains=q) | Q(name__icontains=q))
        return paginate_queryset(qs, request=request, serializer_class=CssdInstrumentSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Create CSSD instrument",
        request=CssdInstrumentSerializer,
        responses=CssdInstrumentSerializer,
    )
    def post(self, request):
        serializer = CssdInstrumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        inst = create_instrument(request=request, validated_data=serializer.validated_data)
        return api_success(
            CssdInstrumentSerializer(inst).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CssdInstrumentSetListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdInstrumentSet"
    permission_map = {
        "GET": [("FR-CSSD", "master_data", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List instrument sets", responses=CssdInstrumentSetSerializer(many=True))
    def get(self, request):
        qs = CssdInstrumentSet.objects.select_related("category").prefetch_related(
            "items", "items__instrument"
        ).all()
        return paginate_queryset(qs, request=request, serializer_class=CssdInstrumentSetSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Create instrument set with composition items",
        request=CssdInstrumentSetSerializer,
        responses=CssdInstrumentSetSerializer,
    )
    def post(self, request):
        serializer = CssdInstrumentSetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        items_data = data.pop("items", [])
        iset = create_instrument_set(
            request=request, validated_data=data, items_data=items_data
        )
        return api_success(
            CssdInstrumentSetSerializer(iset).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CssdEquipmentListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "SterilizationEquipment"
    permission_map = {
        "GET": [("FR-CSSD", "master_data", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List sterilization equipment", responses=SterilizationEquipmentSerializer(many=True))
    def get(self, request):
        qs = SterilizationEquipment.objects.all()
        return paginate_queryset(qs, request=request, serializer_class=SterilizationEquipmentSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Register sterilization equipment",
        request=SterilizationEquipmentSerializer,
        responses=SterilizationEquipmentSerializer,
    )
    def post(self, request):
        serializer = SterilizationEquipmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        eq = create_equipment(request=request, validated_data=serializer.validated_data)
        return api_success(
            SterilizationEquipmentSerializer(eq).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CssdReceiptListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdReceipt"
    permission_map = {
        "GET": [("FR-CSSD", "receipt", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "receipt", PermissionAction.CREATE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List dirty instrument receipts", responses=CssdReceiptSerializer(many=True))
    def get(self, request):
        qs = CssdReceipt.objects.select_related(
            "source_department", "instrument_set", "instrument"
        ).all()
        return paginate_queryset(qs, request=request, serializer_class=CssdReceiptSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Receive dirty instruments (idempotent on source_event_id)",
        request=CssdReceiptSerializer,
        responses=CssdReceiptSerializer,
    )
    def post(self, request):
        serializer = CssdReceiptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt, _, created = receive_dirty_instruments(
            request=request, validated_data=serializer.validated_data
        )
        return api_success(
            CssdReceiptSerializer(receipt).data,
            request=request,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class DecontaminationListView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "DecontaminationWorkOrder"
    permission_map = {
        "GET": [("FR-CSSD", "decontamination", PermissionAction.VIEW)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List decontamination work orders", responses=DecontaminationWorkOrderSerializer(many=True))
    def get(self, request):
        qs = DecontaminationWorkOrder.objects.select_related(
            "receipt", "assigned_employee"
        ).all()
        st = request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)
        return paginate_queryset(qs, request=request, serializer_class=DecontaminationWorkOrderSerializer)


class DecontaminationAdvanceView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "DecontaminationWorkOrder"
    permission_map = {
        "POST": [("FR-CSSD", "decontamination", PermissionAction.UPDATE)],
    }

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Advance decontamination & inspection status",
        request=DecontaminationAdvanceSerializer,
        responses=DecontaminationWorkOrderSerializer,
    )
    def post(self, request, pk):
        order = _get_or_404(
            DecontaminationWorkOrder, pk, resource_name="DecontaminationWorkOrder"
        )
        serializer = DecontaminationAdvanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        emp = (
            _get_or_404(Employee, data["assigned_employee"], resource_name="Employee")
            if data.get("assigned_employee")
            else None
        )
        updated = advance_decontamination(
            request=request,
            order=order,
            to_status=data["status"],
            assigned_employee=emp,
            inspection_notes=data.get("inspection_notes", ""),
            rejection_reason=data.get("rejection_reason", ""),
        )
        return api_success(DecontaminationWorkOrderSerializer(updated).data, request=request)


class SetAssemblyPackageListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "SetAssemblyPackage"
    permission_map = {
        "GET": [("FR-CSSD", "packaging", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "packaging", PermissionAction.CREATE)],
    }

    @extend_schema(
        tags=["FR-CSSD"],
        summary="List assembled & packaged sets / sterile storage",
        parameters=[OpenApiParameter("assembly_status", str)],
        responses=SetAssemblyPackageSerializer(many=True),
    )
    def get(self, request):
        qs = SetAssemblyPackage.objects.select_related("instrument_set").all()
        st = request.query_params.get("assembly_status")
        if st:
            qs = qs.filter(assembly_status=st)
        return paginate_queryset(qs, request=request, serializer_class=SetAssemblyPackageSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Assemble and package an instrument set",
        request=SetAssemblyPackageSerializer,
        responses=SetAssemblyPackageSerializer,
    )
    def post(self, request):
        serializer = SetAssemblyPackageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        verified_ids = data.pop("verified_item_ids", None)
        allow_exc = data.pop("allow_incomplete_exception", False)
        pkg = assemble_and_package_set(
            request=request,
            validated_data=data,
            verified_item_ids=verified_ids,
            allow_incomplete_exception=allow_exc,
        )
        return api_success(
            SetAssemblyPackageSerializer(pkg).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class SterilizationBatchListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "SterilizationBatch"
    permission_map = {
        "GET": [("FR-CSSD", "sterilization", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "sterilization", PermissionAction.CREATE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List sterilization batches", responses=SterilizationBatchSerializer(many=True))
    def get(self, request):
        qs = SterilizationBatch.objects.select_related("equipment", "operator").prefetch_related(
            "packages"
        ).all()
        st = request.query_params.get("cycle_status")
        if st:
            qs = qs.filter(cycle_status=st)
        return paginate_queryset(qs, request=request, serializer_class=SterilizationBatchSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Create sterilization cycle batch",
        request=SterilizationBatchCreateSerializer,
        responses=SterilizationBatchSerializer,
    )
    def post(self, request):
        serializer = SterilizationBatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        eq = _get_or_404(
            SterilizationEquipment, data["equipment"], resource_name="SterilizationEquipment"
        )
        op = (
            _get_or_404(Employee, data["operator"], resource_name="Employee")
            if data.get("operator")
            else None
        )
        batch = create_sterilization_batch(
            request=request,
            equipment=eq,
            sterilization_method=data["sterilization_method"],
            package_ids=data["package_ids"],
            operator=op,
        )
        return api_success(
            SterilizationBatchSerializer(batch).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class SterilizationCycleAdvanceView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "SterilizationBatch"
    permission_map = {
        "POST": [("FR-CSSD", "sterilization", PermissionAction.UPDATE)],
    }

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Advance sterilization cycle and record monitoring evidence",
        request=SterilizationCycleAdvanceSerializer,
        responses=SterilizationBatchSerializer,
    )
    def post(self, request, pk):
        batch = _get_or_404(SterilizationBatch, pk, resource_name="SterilizationBatch")
        serializer = SterilizationCycleAdvanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        updated = advance_sterilization_cycle(
            request=request,
            batch=batch,
            cycle_status=data["cycle_status"],
            physical_params_ok=data.get("physical_params_ok"),
            chemical_indicator_result=data.get("chemical_indicator_result"),
            biological_indicator_result=data.get("biological_indicator_result"),
            monitoring_notes=data.get("monitoring_notes", ""),
        )
        return api_success(SterilizationBatchSerializer(updated).data, request=request)


class SterilizationBatchReleaseView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "SterilizationBatch"
    permission_map = {
        "POST": [("FR-CSSD", "sterilization", PermissionAction.RELEASE)],
    }

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Release or reject a sterilization batch",
        request=BatchReleaseSerializer,
        responses=SterilizationBatchSerializer,
    )
    def post(self, request, pk):
        batch = _get_or_404(SterilizationBatch, pk, resource_name="SterilizationBatch")
        serializer = BatchReleaseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        updated = release_or_reject_batch(
            request=request,
            batch=batch,
            decision=data["decision"],
            remarks=data.get("remarks", ""),
            rejection_reason=data.get("rejection_reason", ""),
        )
        return api_success(SterilizationBatchSerializer(updated).data, request=request)


class SterileDistributionListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "SterileDistribution"
    permission_map = {
        "GET": [("FR-CSSD", "distribution", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "distribution", PermissionAction.CREATE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List sterile distributions", responses=SterileDistributionSerializer(many=True))
    def get(self, request):
        qs = SterileDistribution.objects.select_related(
            "package", "batch", "destination_department"
        ).all()
        return paginate_queryset(qs, request=request, serializer_class=SterileDistributionSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Issue a released sterile package to a department",
        request=SterileDistributionSerializer,
        responses=SterileDistributionSerializer,
    )
    def post(self, request):
        serializer = SterileDistributionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dist = distribute_sterile_package(request=request, validated_data=serializer.validated_data)
        return api_success(
            SterileDistributionSerializer(dist).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CssdReturnListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdReturn"
    permission_map = {
        "GET": [("FR-CSSD", "distribution", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "distribution", PermissionAction.CREATE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List CSSD returns", responses=CssdReturnSerializer(many=True))
    def get(self, request):
        qs = CssdReturn.objects.select_related("package", "returning_department").all()
        return paginate_queryset(qs, request=request, serializer_class=CssdReturnSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Record returned sterile package and optionally trigger reprocessing",
        request=CssdReturnSerializer,
        responses=CssdReturnSerializer,
    )
    def post(self, request):
        serializer = CssdReturnSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ret = record_return_and_reprocess(request=request, validated_data=serializer.validated_data)
        return api_success(
            CssdReturnSerializer(ret).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CssdRecallListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdRecall"
    permission_map = {
        "GET": [("FR-CSSD", "recall", PermissionAction.VIEW)],
        "POST": [("FR-CSSD", "recall", PermissionAction.APPROVE)],
    }

    @extend_schema(tags=["FR-CSSD"], summary="List sterilization batch recalls", responses=CssdRecallSerializer(many=True))
    def get(self, request):
        qs = CssdRecall.objects.select_related("batch").all()
        return paginate_queryset(qs, request=request, serializer_class=CssdRecallSerializer)

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Initiate a sterilization batch recall",
        request=CssdRecallCreateSerializer,
        responses=CssdRecallSerializer,
    )
    def post(self, request):
        serializer = CssdRecallCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        batch = _get_or_404(SterilizationBatch, data["batch"], resource_name="SterilizationBatch")
        recall = initiate_recall(request=request, batch=batch, reason=data["reason"])
        return api_success(
            CssdRecallSerializer(recall).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CssdTraceabilityView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdTraceability"
    permission_map = {
        "GET": [("FR-CSSD", "traceability", PermissionAction.VIEW)],
    }

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Trace package, batch, distribution, and recall lineage",
        parameters=[OpenApiParameter("q", str, description="Package code or Batch code")],
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        pkgs = SetAssemblyPackage.objects.select_related("instrument_set", "decontamination_order__receipt")
        if q:
            pkgs = pkgs.filter(
                Q(package_code__icontains=q)
                | Q(sterilization_batches__batch_code__icontains=q)
                | Q(instrument_set__set_code__icontains=q)
            ).distinct()
        results = []
        for p in pkgs[:25]:
            batches = list(p.sterilization_batches.values("batch_code", "cycle_status", "released_at"))
            dists = list(
                p.distributions.values("distribution_code", "destination_department__name", "issued_at")
            )
            results.append(
                {
                    "package_code": p.package_code,
                    "instrument_set": p.instrument_set.name,
                    "assembly_status": p.assembly_status,
                    "receipt_code": (
                        p.decontamination_order.receipt.receipt_code
                        if p.decontamination_order
                        else None
                    ),
                    "batches": batches,
                    "distributions": dists,
                }
            )
        return api_success(results, request=request)


class CssdReportExportView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = CSSD_WORKSPACES
    audit_module_code = "FR-CSSD"
    audit_resource_type = "CssdReport"
    permission_map = {
        "GET": [("FR-CSSD", "traceability", PermissionAction.VIEW)],
    }

    @extend_schema(
        tags=["FR-CSSD"],
        summary="Export sterilization batches report (CSV)",
        responses={200: OpenApiTypes.BINARY},
    )
    def get(self, request):
        qs = SterilizationBatch.objects.select_related("equipment").all()
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="cssd_sterilization_batches.csv"'
        writer = csv.writer(resp)
        writer.writerow(
            [
                "Batch Code",
                "Equipment",
                "Method",
                "Cycle Status",
                "Physical OK",
                "Chemical Indicator",
                "Biological Indicator",
                "Released At",
            ]
        )
        for b in qs:
            writer.writerow(
                [
                    b.batch_code,
                    b.equipment.name,
                    b.sterilization_method,
                    b.cycle_status,
                    b.physical_params_ok,
                    b.chemical_indicator_result,
                    b.biological_indicator_result,
                    b.released_at.isoformat() if b.released_at else "",
                ]
            )
        return resp
