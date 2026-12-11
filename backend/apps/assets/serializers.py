from decimal import Decimal

from rest_framework import serializers

from apps.administration.models import Department
from apps.hr.models import Employee

from .models import (
    Asset,
    AssetAllocation,
    AssetCategory,
    AssetCondition,
    AssetDisposalRecord,
    AssetStatus,
    AssetStatusHistory,
    AssetTransfer,
    AssetVerification,
    AssetVerificationResult,
    BreakdownRecord,
    CalibrationRecord,
    MaintenancePlan,
    MaintenancePriority,
    MaintenanceWorkOrder,
    WarrantyAmcContract,
)


class AssetCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetCategory
        fields = [
            "id",
            "code",
            "name",
            "description",
            "requires_calibration",
            "default_useful_life_years",
            "default_depreciation_method",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class AssetSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    department_name = serializers.CharField(
        source="current_department.name", read_only=True, default=""
    )
    responsible_employee_name = serializers.CharField(
        source="responsible_employee.full_name", read_only=True, default=""
    )

    class Meta:
        model = Asset
        fields = [
            "id",
            "asset_code",
            "asset_tag_number",
            "serial_number",
            "barcode_value",
            "qr_code_payload",
            "name",
            "category",
            "category_name",
            "asset_type",
            "description",
            "manufacturer",
            "model_number",
            "acquisition_source",
            "procurement_reference",
            "invoice_reference",
            "supplier_name",
            "purchase_date",
            "commissioning_date",
            "acquisition_cost",
            "useful_life_years",
            "residual_value",
            "depreciation_method",
            "accumulated_depreciation",
            "net_book_value",
            "current_department",
            "department_name",
            "location_label",
            "responsible_employee",
            "responsible_employee_name",
            "operational_status",
            "condition",
            "linked_cssd_equipment_id",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "category_name",
            "department_name",
            "responsible_employee_name",
            "net_book_value",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "asset_code": {"required": False, "allow_blank": True},
            "asset_tag_number": {"required": False, "allow_blank": True},
        }


class AssetAllocateSerializer(serializers.Serializer):
    department_id = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.filter(is_active=True), source="department"
    )
    location_label = serializers.CharField(max_length=200)
    responsible_employee_id = serializers.PrimaryKeyRelatedField(
        queryset=Employee.objects.filter(is_active=True),
        source="responsible_employee",
        required=False,
        allow_null=True,
    )
    allocation_date = serializers.DateField(required=False, allow_null=True)
    remarks = serializers.CharField(required=False, allow_blank=True, default="")


class AssetStatusTransitionSerializer(serializers.Serializer):
    new_status = serializers.ChoiceField(choices=AssetStatus.choices)
    new_condition = serializers.ChoiceField(
        choices=AssetCondition.choices, required=False, allow_null=True
    )
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class AssetAllocationSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = AssetAllocation
        fields = [
            "id",
            "asset",
            "asset_code",
            "department",
            "department_name",
            "location_label",
            "responsible_employee",
            "allocation_date",
            "handover_acknowledged_at",
            "is_current",
            "remarks",
            "created_at",
        ]


class AssetTransferSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)
    source_department_name = serializers.CharField(
        source="source_department.name", read_only=True, default=""
    )
    destination_department_name = serializers.CharField(
        source="destination_department.name", read_only=True
    )

    class Meta:
        model = AssetTransfer
        fields = [
            "id",
            "transfer_number",
            "asset",
            "asset_code",
            "asset_name",
            "source_department",
            "source_department_name",
            "destination_department",
            "destination_department_name",
            "source_location",
            "destination_location",
            "reason",
            "status",
            "requested_by_id",
            "approved_by_id",
            "approved_at",
            "received_by_id",
            "received_at",
            "rejection_reason",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "transfer_number",
            "asset_code",
            "asset_name",
            "source_department_name",
            "destination_department_name",
            "status",
            "requested_by_id",
            "approved_by_id",
            "approved_at",
            "received_by_id",
            "received_at",
            "created_at",
        ]


class AssetStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetStatusHistory
        fields = [
            "id",
            "asset",
            "previous_status",
            "new_status",
            "previous_condition",
            "new_condition",
            "changed_by_id",
            "reason",
            "created_at",
        ]


class MaintenancePlanSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)

    class Meta:
        model = MaintenancePlan
        fields = [
            "id",
            "plan_code",
            "asset",
            "asset_code",
            "asset_name",
            "title",
            "frequency",
            "priority",
            "next_due_date",
            "assigned_technician",
            "service_provider_name",
            "instructions",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "asset_code", "asset_name", "created_at"]


class BreakdownRecordSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)

    class Meta:
        model = BreakdownRecord
        fields = [
            "id",
            "breakdown_number",
            "asset",
            "asset_code",
            "asset_name",
            "department",
            "location_label",
            "reported_by_id",
            "problem_description",
            "severity",
            "status",
            "downtime_minutes",
            "resolution_summary",
            "resolved_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "breakdown_number",
            "asset_code",
            "asset_name",
            "department",
            "location_label",
            "reported_by_id",
            "status",
            "resolved_at",
            "created_at",
        ]


class BreakdownCreateSerializer(serializers.Serializer):
    asset_id = serializers.PrimaryKeyRelatedField(
        queryset=Asset.objects.all(), source="asset"
    )
    problem_description = serializers.CharField(min_length=3)
    severity = serializers.ChoiceField(
        choices=MaintenancePriority.choices, default=MaintenancePriority.HIGH
    )


class MaintenanceWorkOrderSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)

    class Meta:
        model = MaintenanceWorkOrder
        fields = [
            "id",
            "work_order_number",
            "asset",
            "asset_code",
            "asset_name",
            "maintenance_type",
            "maintenance_plan",
            "breakdown",
            "priority",
            "description",
            "assigned_technician",
            "service_provider_name",
            "status",
            "planned_date",
            "started_at",
            "completed_at",
            "work_performed",
            "spare_parts_summary",
            "labor_cost",
            "parts_cost",
            "service_cost",
            "total_cost",
            "verified_by_id",
            "closure_remarks",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "work_order_number",
            "asset_code",
            "asset_name",
            "status",
            "total_cost",
            "verified_by_id",
            "created_at",
        ]
        extra_kwargs = {"work_order_number": {"required": False, "allow_blank": True}}


class WorkOrderCloseSerializer(serializers.Serializer):
    work_performed = serializers.CharField(min_length=3)
    spare_parts_summary = serializers.CharField(required=False, allow_blank=True, default="")
    labor_cost = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
    parts_cost = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
    service_cost = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
    closure_remarks = serializers.CharField(required=False, allow_blank=True, default="")


class CalibrationRecordSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)

    class Meta:
        model = CalibrationRecord
        fields = [
            "id",
            "calibration_number",
            "asset",
            "asset_code",
            "asset_name",
            "calibration_type",
            "calibration_date",
            "due_date",
            "provider_name",
            "result",
            "certificate_reference",
            "performed_by_name",
            "approved_by_id",
            "remarks",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "calibration_number",
            "asset_code",
            "asset_name",
            "approved_by_id",
            "created_at",
        ]
        extra_kwargs = {"calibration_number": {"required": False, "allow_blank": True}}


class WarrantyAmcContractSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)

    class Meta:
        model = WarrantyAmcContract
        fields = [
            "id",
            "contract_number",
            "asset",
            "asset_code",
            "asset_name",
            "contract_type",
            "provider_name",
            "start_date",
            "end_date",
            "renewal_date",
            "contract_value",
            "service_frequency",
            "coverage_details",
            "contact_info",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "asset_code", "asset_name", "created_at"]


class AssetVerificationResultSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True, default="")

    class Meta:
        model = AssetVerificationResult
        fields = [
            "id",
            "verification",
            "asset",
            "asset_code",
            "observed_location",
            "observed_condition",
            "outcome",
            "remarks",
            "created_at",
        ]
        read_only_fields = ["id", "asset_code", "created_at"]


class AssetVerificationSerializer(serializers.ModelSerializer):
    results = AssetVerificationResultSerializer(many=True, read_only=True)

    class Meta:
        model = AssetVerification
        fields = [
            "id",
            "verification_code",
            "audit_period",
            "department",
            "verified_by_id",
            "verification_date",
            "notes",
            "results",
            "created_at",
        ]
        read_only_fields = ["id", "verified_by_id", "results", "created_at"]


class AssetDisposalRecordSerializer(serializers.ModelSerializer):
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)

    class Meta:
        model = AssetDisposalRecord
        fields = [
            "id",
            "disposal_number",
            "asset",
            "asset_code",
            "asset_name",
            "disposal_method",
            "reason",
            "book_value_at_disposal",
            "disposal_value",
            "status",
            "requested_by_id",
            "approved_by_id",
            "approved_at",
            "disposal_date",
            "finance_posting_reference",
            "remarks",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "disposal_number",
            "asset_code",
            "asset_name",
            "book_value_at_disposal",
            "status",
            "requested_by_id",
            "approved_by_id",
            "approved_at",
            "finance_posting_reference",
            "created_at",
        ]
