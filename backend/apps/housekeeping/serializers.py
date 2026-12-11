from rest_framework import serializers

from .models import (
    CleaningCategory,
    CleaningChecklist,
    CleaningChecklistItem,
    CleaningSchedule,
    CleaningTask,
    CleaningTaskStatusHistory,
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


class CleaningCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CleaningCategory
        fields = [
            "id",
            "code",
            "name",
            "description",
            "requires_verification",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class CleaningChecklistItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CleaningChecklistItem
        fields = [
            "id",
            "sequence",
            "description",
            "is_mandatory",
            "requires_verification",
            "is_active",
        ]
        read_only_fields = ["id"]


class CleaningChecklistSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    items = CleaningChecklistItemSerializer(many=True, required=False)

    class Meta:
        model = CleaningChecklist
        fields = [
            "id",
            "code",
            "name",
            "category",
            "category_name",
            "area_type",
            "description",
            "items",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class CleaningScheduleSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    default_assignee_name = serializers.CharField(
        source="default_assignee.full_name", read_only=True, default=None
    )

    class Meta:
        model = CleaningSchedule
        fields = [
            "id",
            "title",
            "category",
            "category_name",
            "department",
            "department_name",
            "area_type",
            "location_label",
            "frequency",
            "scheduled_time",
            "next_run_date",
            "assigned_team",
            "default_assignee",
            "default_assignee_name",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class CleaningTaskStatusHistorySerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(
        source="assigned_to.full_name", read_only=True, default=None
    )

    class Meta:
        model = CleaningTaskStatusHistory
        fields = [
            "id",
            "from_status",
            "to_status",
            "changed_by_id",
            "assigned_to",
            "assigned_to_name",
            "remarks",
            "created_at",
        ]


class CleaningTaskSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    assigned_employee_name = serializers.CharField(
        source="assigned_employee.full_name", read_only=True, default=None
    )
    status_history = CleaningTaskStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = CleaningTask
        fields = [
            "id",
            "task_code",
            "category",
            "category_name",
            "checklist",
            "department",
            "department_name",
            "area_type",
            "location_label",
            "external_bed_id",
            "external_room_id",
            "source",
            "source_event_id",
            "priority",
            "instructions",
            "assigned_employee",
            "assigned_employee_name",
            "assigned_team",
            "supervisor",
            "scheduled_at",
            "started_at",
            "completed_at",
            "verified_at",
            "verified_by_id",
            "status",
            "bed_readiness_status",
            "checklist_snapshot",
            "completion_remarks",
            "verification_remarks",
            "rejection_reason",
            "status_history",
            "created_at",
        ]


class CleaningTaskCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CleaningTask
        fields = [
            "category",
            "checklist",
            "department",
            "area_type",
            "location_label",
            "external_bed_id",
            "external_room_id",
            "source",
            "source_event_id",
            "priority",
            "instructions",
            "assigned_employee",
            "assigned_team",
            "supervisor",
            "scheduled_at",
        ]
        validators = []
        extra_kwargs = {
            "source_event_id": {"validators": []},
        }


class CleaningTaskAssignSerializer(serializers.Serializer):
    assigned_employee = serializers.UUIDField(required=False, allow_null=True)
    assigned_team = serializers.CharField(required=False, allow_blank=True, default="")
    priority = serializers.ChoiceField(
        choices=TaskPriority.choices, required=False, allow_null=True
    )
    remarks = serializers.CharField(required=False, allow_blank=True, default="")


class CleaningTaskTransitionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=TaskStatus.choices)
    checklist_updates = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=True
    )
    remarks = serializers.CharField(required=False, allow_blank=True, default="")
    rejection_reason = serializers.CharField(required=False, allow_blank=True, default="")


class HousekeepingIncidentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    related_task_code = serializers.CharField(
        source="related_task.task_code", read_only=True, default=None
    )

    class Meta:
        model = HousekeepingIncident
        fields = [
            "id",
            "incident_code",
            "incident_category",
            "department",
            "department_name",
            "location_label",
            "related_task",
            "related_task_code",
            "priority",
            "description",
            "reported_by",
            "assigned_supervisor",
            "status",
            "resolution_notes",
            "resolved_at",
            "created_at",
        ]
        read_only_fields = ["id", "incident_code", "resolved_at", "created_at"]


class LinenItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = LinenItem
        fields = [
            "id",
            "code",
            "name",
            "category",
            "unit_of_measure",
            "total_stock",
            "clean_stock",
            "in_laundry_stock",
            "damaged_stock",
            "description",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class LinenCollectionSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    linen_item_name = serializers.CharField(source="linen_item.name", read_only=True)
    create_batch = serializers.BooleanField(write_only=True, required=False, default=True)

    class Meta:
        model = LinenCollection
        fields = [
            "id",
            "collection_code",
            "department",
            "department_name",
            "location_label",
            "linen_item",
            "linen_item_name",
            "quantity",
            "classification",
            "bag_reference",
            "collected_by",
            "received_by",
            "collected_at",
            "remarks",
            "create_batch",
            "created_at",
        ]
        read_only_fields = ["id", "collection_code", "created_at"]


class LaundryBatchSerializer(serializers.ModelSerializer):
    linen_item_name = serializers.CharField(source="linen_item.name", read_only=True)

    class Meta:
        model = LaundryBatch
        fields = [
            "id",
            "batch_code",
            "linen_item",
            "linen_item_name",
            "collection",
            "received_quantity",
            "processed_quantity",
            "clean_quantity",
            "rejected_quantity",
            "damaged_quantity",
            "dispatched_quantity",
            "status",
            "responsible_employee",
            "remarks",
            "created_at",
        ]


class LaundryBatchAdvanceSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=LaundryBatchStatus.choices)
    clean_quantity = serializers.IntegerField(min_value=0, required=False)
    rejected_quantity = serializers.IntegerField(min_value=0, required=False)
    damaged_quantity = serializers.IntegerField(min_value=0, required=False)
    remarks = serializers.CharField(required=False, allow_blank=True, default="")


class LinenDistributionSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    linen_item_name = serializers.CharField(source="linen_item.name", read_only=True)

    class Meta:
        model = LinenDistribution
        fields = [
            "id",
            "distribution_code",
            "department",
            "department_name",
            "linen_item",
            "linen_item_name",
            "batch",
            "quantity",
            "issued_by",
            "received_by",
            "issued_at",
            "acknowledged_at",
            "remarks",
            "created_at",
        ]
        read_only_fields = ["id", "distribution_code", "created_at"]


class LinenDamageLossRecordSerializer(serializers.ModelSerializer):
    linen_item_name = serializers.CharField(source="linen_item.name", read_only=True)

    class Meta:
        model = LinenDamageLossRecord
        fields = [
            "id",
            "linen_item",
            "linen_item_name",
            "batch",
            "record_type",
            "quantity",
            "reason",
            "approved_by_id",
            "recorded_at",
            "created_at",
        ]
        read_only_fields = ["id", "approved_by_id", "created_at"]
