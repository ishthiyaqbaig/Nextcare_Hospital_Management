import csv

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.common.exceptions import NextCareApiError
from apps.common.queries import paginate_queryset, parse_bool_param
from apps.common.responses import api_success
from apps.hr.models import Employee
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission

from .models import (
    CleaningCategory,
    CleaningChecklist,
    CleaningSchedule,
    CleaningTask,
    HousekeepingIncident,
    LaundryBatch,
    LaundryBatchStatus,
    LinenCollection,
    LinenDamageLossRecord,
    LinenDistribution,
    LinenItem,
    TaskPriority,
    TaskStatus,
)
from .serializers import (
    CleaningCategorySerializer,
    CleaningChecklistSerializer,
    CleaningScheduleSerializer,
    CleaningTaskAssignSerializer,
    CleaningTaskCreateSerializer,
    CleaningTaskSerializer,
    CleaningTaskTransitionSerializer,
    HousekeepingIncidentSerializer,
    LaundryBatchAdvanceSerializer,
    LaundryBatchSerializer,
    LinenCollectionSerializer,
    LinenDamageLossRecordSerializer,
    LinenDistributionSerializer,
    LinenItemSerializer,
)
from .services import (
    advance_laundry_batch,
    assign_cleaning_task,
    create_checklist_with_items,
    create_cleaning_category,
    create_cleaning_schedule,
    create_cleaning_task,
    create_incident,
    create_linen_item,
    distribute_linen,
    record_linen_collection,
    record_linen_damage_loss,
    run_due_schedules,
    transition_cleaning_task,
    update_incident,
)

HSK_WORKSPACES = ("facilities", "administration")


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


class HousekeepingOverviewView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "HousekeepingOverview"
    permission_map = {
        "GET": [("FR-HSK", "task", PermissionAction.VIEW)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="Get Housekeeping and Laundry operational overview metrics",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request):
        now = timezone.now()
        tasks = CleaningTask.objects.all()
        batches = LaundryBatch.objects.all()
        linen_agg = LinenItem.objects.aggregate(
            total_clean=Sum("clean_stock"),
            total_in_laundry=Sum("in_laundry_stock"),
            total_damaged=Sum("damaged_stock"),
        )
        by_department = list(
            tasks.values("department__code", "department__name")
            .annotate(
                total=Count("id"),
                pending=Count("id", filter=Q(status__in=[TaskStatus.PENDING, TaskStatus.ASSIGNED])),
            )
            .order_by("department__name")
        )
        return api_success(
            {
                "housekeeping": {
                    "total_tasks": tasks.count(),
                    "pending_tasks": tasks.filter(
                        status__in=[TaskStatus.PENDING, TaskStatus.ASSIGNED, TaskStatus.REOPENED]
                    ).count(),
                    "in_progress_tasks": tasks.filter(
                        status__in=[TaskStatus.ACCEPTED, TaskStatus.IN_PROGRESS]
                    ).count(),
                    "completed_tasks": tasks.filter(
                        status__in=[TaskStatus.COMPLETED, TaskStatus.VERIFIED]
                    ).count(),
                    "verification_pending": tasks.filter(
                        status__in=[TaskStatus.COMPLETED, TaskStatus.VERIFICATION_PENDING]
                    ).count(),
                    "overdue_tasks": tasks.filter(
                        scheduled_at__lt=now,
                        status__in=[
                            TaskStatus.PENDING,
                            TaskStatus.ASSIGNED,
                            TaskStatus.IN_PROGRESS,
                        ],
                    ).count(),
                    "high_priority_tasks": tasks.filter(
                        priority__in=[TaskPriority.HIGH, TaskPriority.URGENT],
                        status__in=[TaskStatus.PENDING, TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS],
                    ).count(),
                    "inspection_failures": tasks.filter(status=TaskStatus.REJECTED).count(),
                    "department_workload": [
                        {
                            "department_code": r["department__code"],
                            "department_name": r["department__name"],
                            "total": r["total"],
                            "pending": r["pending"],
                        }
                        for r in by_department
                    ],
                },
                "laundry": {
                    "batches_in_process": batches.exclude(
                        status__in=[
                            LaundryBatchStatus.READY_FOR_DISTRIBUTION,
                            LaundryBatchStatus.DISPATCHED,
                            LaundryBatchStatus.REJECTED,
                        ]
                    ).count(),
                    "batches_ready": batches.filter(
                        status=LaundryBatchStatus.READY_FOR_DISTRIBUTION
                    ).count(),
                    "clean_linen_available": linen_agg["total_clean"] or 0,
                    "in_laundry_stock": linen_agg["total_in_laundry"] or 0,
                    "damaged_linen": linen_agg["total_damaged"] or 0,
                    "total_dispatched": batches.aggregate(s=Sum("dispatched_quantity"))["s"] or 0,
                    "total_rejected": batches.aggregate(s=Sum("rejected_quantity"))["s"] or 0,
                },
            },
            request=request,
        )


class CleaningCategoryListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningCategory"
    permission_map = {
        "GET": [("FR-HSK", "master_data", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List cleaning categories",
        responses=CleaningCategorySerializer(many=True),
    )
    def get(self, request):
        qs = CleaningCategory.objects.all()
        active_only = parse_bool_param(request, "is_active")
        if active_only is not None:
            qs = qs.filter(is_active=active_only)
        return paginate_queryset(qs, request=request, serializer_class=CleaningCategorySerializer)

    @extend_schema(
        tags=["FR-HSK"],
        summary="Create cleaning category",
        request=CleaningCategorySerializer,
        responses=CleaningCategorySerializer,
    )
    def post(self, request):
        serializer = CleaningCategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cat = create_cleaning_category(request=request, validated_data=serializer.validated_data)
        return api_success(
            CleaningCategorySerializer(cat).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CleaningChecklistListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningChecklist"
    permission_map = {
        "GET": [("FR-HSK", "master_data", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List cleaning checklists",
        responses=CleaningChecklistSerializer(many=True),
    )
    def get(self, request):
        qs = CleaningChecklist.objects.select_related("category").prefetch_related("items").all()
        return paginate_queryset(qs, request=request, serializer_class=CleaningChecklistSerializer)

    @extend_schema(
        tags=["FR-HSK"],
        summary="Create cleaning checklist with items",
        request=CleaningChecklistSerializer,
        responses=CleaningChecklistSerializer,
    )
    def post(self, request):
        serializer = CleaningChecklistSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        items_data = data.pop("items", [])
        checklist = create_checklist_with_items(
            request=request, validated_data=data, items_data=items_data
        )
        return api_success(
            CleaningChecklistSerializer(checklist).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class CleaningScheduleListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningSchedule"
    permission_map = {
        "GET": [("FR-HSK", "schedule", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "schedule", PermissionAction.CREATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List cleaning schedules",
        responses=CleaningScheduleSerializer(many=True),
    )
    def get(self, request):
        qs = CleaningSchedule.objects.select_related(
            "category", "department", "default_assignee"
        ).all()
        return paginate_queryset(qs, request=request, serializer_class=CleaningScheduleSerializer)

    @extend_schema(
        tags=["FR-HSK"],
        summary="Create cleaning schedule",
        request=CleaningScheduleSerializer,
        responses=CleaningScheduleSerializer,
    )
    def post(self, request):
        serializer = CleaningScheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sched = create_cleaning_schedule(request=request, validated_data=serializer.validated_data)
        return api_success(
            CleaningScheduleSerializer(sched).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class RunDueSchedulesView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningSchedule"
    permission_map = {
        "POST": [("FR-HSK", "schedule", PermissionAction.CREATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="Generate tasks for due cleaning schedules",
        request=None,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request):
        created = run_due_schedules(request=request)
        return api_success(
            {"created_count": len(created), "task_codes": [t.task_code for t in created]},
            request=request,
        )


class CleaningTaskListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningTask"
    permission_map = {
        "GET": [("FR-HSK", "task", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "task", PermissionAction.CREATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List and filter cleaning tasks",
        parameters=[
            OpenApiParameter("q", str),
            OpenApiParameter("status", str),
            OpenApiParameter("department_id", str),
            OpenApiParameter("priority", str),
            OpenApiParameter("assigned_employee_id", str),
        ],
        responses=CleaningTaskSerializer(many=True),
    )
    def get(self, request):
        qs = CleaningTask.objects.select_related(
            "category", "department", "assigned_employee"
        ).prefetch_related("status_history", "status_history__assigned_to").all()
        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(task_code__icontains=q) | Q(location_label__icontains=q))
        st = request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)
        dept_id = request.query_params.get("department_id")
        if dept_id:
            qs = qs.filter(department_id=dept_id)
        prio = request.query_params.get("priority")
        if prio:
            qs = qs.filter(priority=prio)
        emp_id = request.query_params.get("assigned_employee_id")
        if emp_id:
            qs = qs.filter(assigned_employee_id=emp_id)
        return paginate_queryset(qs, request=request, serializer_class=CleaningTaskSerializer)

    @extend_schema(
        tags=["FR-HSK"],
        summary="Create cleaning task (idempotent on source_event_id)",
        request=CleaningTaskCreateSerializer,
        responses=CleaningTaskSerializer,
    )
    def post(self, request):
        serializer = CleaningTaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task, created = create_cleaning_task(
            request=request, validated_data=serializer.validated_data
        )
        return api_success(
            CleaningTaskSerializer(task).data,
            request=request,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class CleaningTaskDetailView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningTask"
    permission_map = {
        "GET": [("FR-HSK", "task", PermissionAction.VIEW)],
    }

    @extend_schema(tags=["FR-HSK"], summary="Get cleaning task detail", responses=CleaningTaskSerializer)
    def get(self, request, pk):
        task = _get_or_404(
            CleaningTask.objects.select_related(
                "category", "department", "assigned_employee"
            ).prefetch_related("status_history"),
            pk,
            resource_name="CleaningTask",
        )
        return api_success(CleaningTaskSerializer(task).data, request=request)


class CleaningTaskAssignView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningTask"
    permission_map = {
        "POST": [("FR-HSK", "task", PermissionAction.ALLOCATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="Assign or reassign a cleaning task",
        request=CleaningTaskAssignSerializer,
        responses=CleaningTaskSerializer,
    )
    def post(self, request, pk):
        task = _get_or_404(CleaningTask, pk, resource_name="CleaningTask")
        serializer = CleaningTaskAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        emp = (
            _get_or_404(Employee, data["assigned_employee"], resource_name="Employee")
            if data.get("assigned_employee")
            else None
        )
        updated = assign_cleaning_task(
            request=request,
            task=task,
            assigned_employee=emp,
            assigned_team=data.get("assigned_team", ""),
            priority=data.get("priority"),
            remarks=data.get("remarks", ""),
        )
        return api_success(CleaningTaskSerializer(updated).data, request=request)


class CleaningTaskTransitionView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "CleaningTask"
    permission_map = {
        "POST": [
            ("FR-HSK", "task", PermissionAction.UPDATE),
            ("FR-HSK", "task", PermissionAction.APPROVE),
        ],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="Execute or verify/reject a cleaning task",
        request=CleaningTaskTransitionSerializer,
        responses=CleaningTaskSerializer,
    )
    def post(self, request, pk):
        task = _get_or_404(CleaningTask, pk, resource_name="CleaningTask")
        serializer = CleaningTaskTransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        updated = transition_cleaning_task(
            request=request,
            task=task,
            to_status=data["status"],
            checklist_updates=data.get("checklist_updates"),
            remarks=data.get("remarks", ""),
            rejection_reason=data.get("rejection_reason", ""),
        )
        return api_success(CleaningTaskSerializer(updated).data, request=request)


class HousekeepingIncidentListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "HousekeepingIncident"
    permission_map = {
        "GET": [("FR-HSK", "incident", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "incident", PermissionAction.CREATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List housekeeping incidents",
        responses=HousekeepingIncidentSerializer(many=True),
    )
    def get(self, request):
        qs = HousekeepingIncident.objects.select_related("department", "related_task").all()
        st = request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)
        return paginate_queryset(
            qs, request=request, serializer_class=HousekeepingIncidentSerializer
        )

    @extend_schema(
        tags=["FR-HSK"],
        summary="Report housekeeping incident",
        request=HousekeepingIncidentSerializer,
        responses=HousekeepingIncidentSerializer,
    )
    def post(self, request):
        serializer = HousekeepingIncidentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        inc = create_incident(request=request, validated_data=serializer.validated_data)
        return api_success(
            HousekeepingIncidentSerializer(inc).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class HousekeepingIncidentPatchView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "HousekeepingIncident"
    permission_map = {
        "PATCH": [("FR-HSK", "incident", PermissionAction.UPDATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="Update or resolve housekeeping incident",
        request=HousekeepingIncidentSerializer,
        responses=HousekeepingIncidentSerializer,
    )
    def patch(self, request, pk):
        inc = _get_or_404(HousekeepingIncident, pk, resource_name="HousekeepingIncident")
        serializer = HousekeepingIncidentSerializer(inc, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_incident(
            request=request, incident=inc, validated_data=serializer.validated_data
        )
        return api_success(HousekeepingIncidentSerializer(updated).data, request=request)


class LinenItemListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "LinenItem"
    permission_map = {
        "GET": [("FR-HSK", "linen", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "master_data", PermissionAction.CONFIGURE)],
    }

    @extend_schema(tags=["FR-HSK"], summary="List linen items and stock", responses=LinenItemSerializer(many=True))
    def get(self, request):
        qs = LinenItem.objects.all()
        return paginate_queryset(qs, request=request, serializer_class=LinenItemSerializer)

    @extend_schema(
        tags=["FR-HSK"],
        summary="Create linen item master",
        request=LinenItemSerializer,
        responses=LinenItemSerializer,
    )
    def post(self, request):
        serializer = LinenItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = create_linen_item(request=request, validated_data=serializer.validated_data)
        return api_success(
            LinenItemSerializer(item).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class LinenCollectionListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "LinenCollection"
    permission_map = {
        "GET": [("FR-HSK", "linen", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "linen", PermissionAction.CREATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List dirty linen collections",
        responses=LinenCollectionSerializer(many=True),
    )
    def get(self, request):
        qs = LinenCollection.objects.select_related("department", "linen_item").all()
        return paginate_queryset(qs, request=request, serializer_class=LinenCollectionSerializer)

    @extend_schema(
        tags=["FR-HSK"],
        summary="Record dirty linen collection",
        request=LinenCollectionSerializer,
        responses=LinenCollectionSerializer,
    )
    def post(self, request):
        serializer = LinenCollectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        create_batch = data.pop("create_batch", True)
        col, _ = record_linen_collection(
            request=request, validated_data=data, create_batch=create_batch
        )
        return api_success(
            LinenCollectionSerializer(col).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class LaundryBatchListView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "LaundryBatch"
    permission_map = {
        "GET": [("FR-HSK", "laundry", PermissionAction.VIEW)],
    }

    @extend_schema(tags=["FR-HSK"], summary="List laundry batches", responses=LaundryBatchSerializer(many=True))
    def get(self, request):
        qs = LaundryBatch.objects.select_related("linen_item").all()
        st = request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)
        return paginate_queryset(qs, request=request, serializer_class=LaundryBatchSerializer)


class LaundryBatchAdvanceView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "LaundryBatch"
    permission_map = {
        "POST": [("FR-HSK", "laundry", PermissionAction.UPDATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="Advance laundry batch lifecycle and reconcile quantities",
        request=LaundryBatchAdvanceSerializer,
        responses=LaundryBatchSerializer,
    )
    def post(self, request, pk):
        batch = _get_or_404(LaundryBatch, pk, resource_name="LaundryBatch")
        serializer = LaundryBatchAdvanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        updated = advance_laundry_batch(
            request=request,
            batch=batch,
            to_status=data["status"],
            clean_quantity=data.get("clean_quantity"),
            rejected_quantity=data.get("rejected_quantity"),
            damaged_quantity=data.get("damaged_quantity"),
            remarks=data.get("remarks", ""),
        )
        return api_success(LaundryBatchSerializer(updated).data, request=request)


class LinenDistributionListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "LinenDistribution"
    permission_map = {
        "GET": [("FR-HSK", "linen", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "linen", PermissionAction.CREATE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List clean linen distributions",
        responses=LinenDistributionSerializer(many=True),
    )
    def get(self, request):
        qs = LinenDistribution.objects.select_related("department", "linen_item").all()
        return paginate_queryset(qs, request=request, serializer_class=LinenDistributionSerializer)

    @extend_schema(
        tags=["FR-HSK"],
        summary="Issue clean linen to a department",
        request=LinenDistributionSerializer,
        responses=LinenDistributionSerializer,
    )
    def post(self, request):
        serializer = LinenDistributionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dist = distribute_linen(request=request, validated_data=serializer.validated_data)
        return api_success(
            LinenDistributionSerializer(dist).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class LinenDamageLossListCreateView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "LinenDamageLossRecord"
    permission_map = {
        "GET": [("FR-HSK", "linen", PermissionAction.VIEW)],
        "POST": [("FR-HSK", "linen", PermissionAction.APPROVE)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="List linen damage and loss records",
        responses=LinenDamageLossRecordSerializer(many=True),
    )
    def get(self, request):
        qs = LinenDamageLossRecord.objects.select_related("linen_item").all()
        return paginate_queryset(
            qs, request=request, serializer_class=LinenDamageLossRecordSerializer
        )

    @extend_schema(
        tags=["FR-HSK"],
        summary="Record damaged or missing linen",
        request=LinenDamageLossRecordSerializer,
        responses=LinenDamageLossRecordSerializer,
    )
    def post(self, request):
        serializer = LinenDamageLossRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rec = record_linen_damage_loss(request=request, validated_data=serializer.validated_data)
        return api_success(
            LinenDamageLossRecordSerializer(rec).data,
            request=request,
            status=status.HTTP_201_CREATED,
        )


class HousekeepingReportExportView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = HSK_WORKSPACES
    audit_module_code = "FR-HSK"
    audit_resource_type = "HousekeepingReport"
    permission_map = {
        "GET": [("FR-HSK", "report", PermissionAction.VIEW)],
    }

    @extend_schema(
        tags=["FR-HSK"],
        summary="Export housekeeping tasks report (CSV)",
        responses={200: OpenApiTypes.BINARY},
    )
    def get(self, request):
        qs = CleaningTask.objects.select_related(
            "category", "department", "assigned_employee"
        ).all()
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="housekeeping_tasks_report.csv"'
        writer = csv.writer(resp)
        writer.writerow(
            [
                "Task Code",
                "Category",
                "Department",
                "Area Type",
                "Location",
                "Priority",
                "Status",
                "Bed Readiness",
                "Assigned To",
                "Scheduled At",
            ]
        )
        for t in qs:
            writer.writerow(
                [
                    t.task_code,
                    t.category.name,
                    t.department.name,
                    t.area_type,
                    t.location_label,
                    t.priority,
                    t.status,
                    t.bed_readiness_status,
                    t.assigned_employee.full_name if t.assigned_employee else "",
                    t.scheduled_at.isoformat(),
                ]
            )
        return resp
