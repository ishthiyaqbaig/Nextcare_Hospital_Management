from rest_framework import serializers

from .models import (
    AmbulanceCategory,
    AmbulanceComplianceDocument,
    AmbulanceDispatch,
    AmbulanceDriverProfile,
    AmbulanceEquipmentAssignment,
    AmbulanceLocationUpdate,
    AmbulanceMaintenanceLog,
    AmbulanceTrip,
    AmbulanceVehicle,
    EmergencyTransportRequest,
    FuelExpenseRecord,
    PatientTransportRecord,
)


class AmbulanceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AmbulanceCategory
        fields = [
            "id",
            "code",
            "name",
            "description",
            "requires_paramedic",
            "min_staff_count",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class AmbulanceVehicleSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    asset_code = serializers.CharField(source="asset.asset_code", read_only=True, default="")

    class Meta:
        model = AmbulanceVehicle
        fields = [
            "id",
            "ambulance_code",
            "registration_number",
            "asset",
            "asset_code",
            "category",
            "category_name",
            "make",
            "model_name",
            "vehicle_type",
            "manufacturing_year",
            "registration_date",
            "capacity",
            "status",
            "last_known_location",
            "last_location_at",
            "current_odometer",
            "is_active",
            "remarks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "ambulance_code", "last_location_at", "created_at", "updated_at"]
        extra_kwargs = {"ambulance_code": {"required": False}}


class AmbulanceComplianceDocumentSerializer(serializers.ModelSerializer):
    ambulance_code = serializers.CharField(source="ambulance.ambulance_code", read_only=True)

    class Meta:
        model = AmbulanceComplianceDocument
        fields = [
            "id",
            "ambulance",
            "ambulance_code",
            "document_type",
            "document_number",
            "issuing_authority",
            "issue_date",
            "expiry_date",
            "is_mandatory",
            "status",
            "remarks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class AmbulanceDriverProfileSerializer(serializers.ModelSerializer):
    employee_code = serializers.CharField(source="employee.employee_code", read_only=True)
    driver_name = serializers.SerializerMethodField()
    phone = serializers.CharField(source="employee.phone", read_only=True)
    employment_status = serializers.CharField(source="employee.employment_status", read_only=True)

    class Meta:
        model = AmbulanceDriverProfile
        fields = [
            "id",
            "employee",
            "employee_code",
            "driver_name",
            "phone",
            "employment_status",
            "licence_number",
            "licence_category",
            "licence_issue_date",
            "licence_expiry_date",
            "duty_status",
            "assigned_ambulance",
            "is_active",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_driver_name(self, obj) -> str:
        return f"{obj.employee.first_name} {obj.employee.last_name}".strip()


class EmergencyTransportRequestSerializer(serializers.ModelSerializer):
    source_emergency_visit_id = serializers.UUIDField(required=False, allow_null=True, write_only=True)
    source_emergency_visit = serializers.UUIDField(source="source_emergency_visit_id", read_only=True)
    source_emergency_visit_id = serializers.UUIDField(required=False, allow_null=True, write_only=True)
    source_emergency_visit = serializers.UUIDField(read_only=True)
    category_name = serializers.CharField(
        source="required_category.name", read_only=True, default=""
    )

    class Meta:
        model = EmergencyTransportRequest
        fields = [
            "id",
            "request_number",
            "source",
            "patient",
            "source_emergency_visit",
            "source_emergency_visit_id",
            "source_emergency_visit",
            "source_emergency_visit_id",
            "patient_name",
            "contact_person",
            "contact_number",
            "pickup_location",
            "destination",
            "emergency_description",
            "priority",
            "required_category",
            "category_name",
            "required_medical_support",
            "requested_at",
            "status",
            "cancellation_reason",
            "cancelled_at",
            "created_at",
            "updated_at",
            "source_emergency_visit",
        ]
        read_only_fields = [
            "id",
            "request_number",
            "requested_at",
            "status",
            "cancellation_reason",
            "cancelled_at",
            "created_at",
            "updated_at",
            "source_emergency_visit",
        ]


class EmergencyRequestCancelSerializer(serializers.Serializer):
    cancellation_reason = serializers.CharField(required=True, allow_blank=False)


class DispatchCreateSerializer(serializers.Serializer):
    emergency_request_id = serializers.UUIDField()
    ambulance_id = serializers.UUIDField()
    driver_id = serializers.UUIDField()
    supporting_staff_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=list
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    start_odometer = serializers.IntegerField(required=False, min_value=0, allow_null=True)


class AmbulanceDispatchSerializer(serializers.ModelSerializer):
    request_number = serializers.CharField(source="emergency_request.request_number", read_only=True)
    ambulance_code = serializers.CharField(source="ambulance.ambulance_code", read_only=True)
    driver_employee_code = serializers.CharField(
        source="driver.employee.employee_code", read_only=True
    )

    class Meta:
        model = AmbulanceDispatch
        fields = [
            "id",
            "dispatch_number",
            "emergency_request",
            "request_number",
            "ambulance",
            "ambulance_code",
            "driver",
            "driver_employee_code",
            "supporting_staff",
            "dispatched_at",
            "priority",
            "notes",
            "status",
            "created_at",
        ]


class AmbulanceTripSerializer(serializers.ModelSerializer):
    ambulance_code = serializers.CharField(source="ambulance.ambulance_code", read_only=True)
    driver_employee_code = serializers.CharField(
        source="driver.employee.employee_code", read_only=True
    )
    dispatch_number = serializers.CharField(source="dispatch.dispatch_number", read_only=True)

    class Meta:
        model = AmbulanceTrip
        fields = [
            "id",
            "trip_number",
            "dispatch",
            "dispatch_number",
            "ambulance",
            "ambulance_code",
            "driver",
            "driver_employee_code",
            "patient",
            "pickup_location",
            "destination",
            "status",
            "dispatched_at",
            "pickup_at",
            "arrived_at",
            "completed_at",
            "cancelled_at",
            "start_odometer",
            "end_odometer",
            "distance_km",
            "cancellation_reason",
            "interruption_reason",
            "remarks",
            "created_at",
            "updated_at",
        ]


class TripTransitionSerializer(serializers.Serializer):
    status = serializers.CharField()
    start_odometer = serializers.IntegerField(required=False, min_value=0, allow_null=True)
    end_odometer = serializers.IntegerField(required=False, min_value=0, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True, default="")
    remarks = serializers.CharField(required=False, allow_blank=True, default="")


class AmbulanceLocationUpdateSerializer(serializers.ModelSerializer):
    ambulance_code = serializers.CharField(source="ambulance.ambulance_code", read_only=True)

    class Meta:
        model = AmbulanceLocationUpdate
        fields = [
            "id",
            "ambulance",
            "ambulance_code",
            "trip",
            "location_label",
            "latitude",
            "longitude",
            "recorded_at",
            "notes",
        ]
        read_only_fields = ["id", "recorded_at"]


class PatientTransportRecordSerializer(serializers.ModelSerializer):
    ambulance_code = serializers.CharField(
        source="ambulance.ambulance_code", read_only=True, default=""
    )

    class Meta:
        model = PatientTransportRecord
        fields = [
            "id",
            "transport_number",
            "patient",
            "emergency_request",
            "trip",
            "transport_reason",
            "admission_reference",
            "pickup_location",
            "destination",
            "referring_department",
            "receiving_department",
            "receiving_facility",
            "transport_at",
            "ambulance",
            "ambulance_code",
            "transfer_notes",
            "handover_confirmed",
            "handover_confirmed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "transport_number",
            "handover_confirmed",
            "handover_confirmed_at",
            "created_at",
            "updated_at",
        ]


class AmbulanceEquipmentAssignmentSerializer(serializers.ModelSerializer):
    ambulance_code = serializers.CharField(source="ambulance.ambulance_code", read_only=True)
    asset_code = serializers.CharField(source="equipment_asset.asset_code", read_only=True)
    asset_name = serializers.CharField(source="equipment_asset.name", read_only=True)

    class Meta:
        model = AmbulanceEquipmentAssignment
        fields = [
            "id",
            "ambulance",
            "ambulance_code",
            "equipment_asset",
            "asset_code",
            "asset_name",
            "assigned_at",
            "inspection_status",
            "last_inspected_at",
            "is_active",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "assigned_at", "created_at", "updated_at"]


class FuelExpenseRecordSerializer(serializers.ModelSerializer):
    ambulance_code = serializers.CharField(source="ambulance.ambulance_code", read_only=True)

    class Meta:
        model = FuelExpenseRecord
        fields = [
            "id",
            "ambulance",
            "ambulance_code",
            "trip",
            "expense_type",
            "expense_date",
            "fuel_liters",
            "amount",
            "odometer_reading",
            "finance_reference",
            "remarks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class AmbulanceMaintenanceLogSerializer(serializers.ModelSerializer):
    ambulance_code = serializers.CharField(source="ambulance.ambulance_code", read_only=True)

    class Meta:
        model = AmbulanceMaintenanceLog
        fields = [
            "id",
            "ambulance",
            "ambulance_code",
            "work_order",
            "maintenance_type",
            "status",
            "service_date",
            "next_service_date",
            "provider_name",
            "cost",
            "downtime_hours",
            "description",
            "return_to_service_approved",
            "approved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "return_to_service_approved",
            "approved_at",
            "created_at",
            "updated_at",
        ]
