from typing import Any

from rest_framework import serializers

from .models import (
    AllocationSourceContext,
    Bed,
    BedAllocation,
    BedStatus,
    BedTransferHistory,
    BedType,
    Room,
    RoomType,
    Ward,
    WardGenderPolicy,
    WardType,
)


def _actor_name(user) -> str:
    if user is None:
        return ""
    full = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}".strip()
    return full or getattr(user, "username", "") or str(user.id)


class WardSerializer(serializers.ModelSerializer):
    hospital_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Ward
        fields = [
            "id",
            "hospital_id",
            "department_id",
            "department_code",
            "department_name",
            "code",
            "name",
            "ward_type",
            "floor_label",
            "gender_policy",
            "is_active",
            "created_at",
            "updated_at",
        ]


class WardCreateSerializer(serializers.Serializer):
    department_id = serializers.UUIDField()
    code = serializers.CharField(max_length=32, allow_blank=False, trim_whitespace=True)
    name = serializers.CharField(max_length=140, allow_blank=False, trim_whitespace=True)
    ward_type = serializers.ChoiceField(choices=WardType.choices, default=WardType.GENERAL)
    floor_label = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    gender_policy = serializers.ChoiceField(
        choices=WardGenderPolicy.choices, default=WardGenderPolicy.ANY
    )
    is_active = serializers.BooleanField(required=False, default=True)


class WardPatchSerializer(serializers.Serializer):
    name = serializers.CharField(
        max_length=140, required=False, allow_blank=False, trim_whitespace=True
    )
    ward_type = serializers.ChoiceField(choices=WardType.choices, required=False)
    floor_label = serializers.CharField(
        max_length=40, required=False, allow_blank=True, trim_whitespace=True
    )
    gender_policy = serializers.ChoiceField(choices=WardGenderPolicy.choices, required=False)
    is_active = serializers.BooleanField(required=False)


class RoomSerializer(serializers.ModelSerializer):
    hospital_id = serializers.UUIDField(read_only=True)
    ward_id = serializers.UUIDField(read_only=True)
    ward_code = serializers.CharField(source="ward.code", read_only=True)
    ward_name = serializers.CharField(source="ward.name", read_only=True)

    class Meta:
        model = Room
        fields = [
            "id",
            "hospital_id",
            "ward_id",
            "ward_code",
            "ward_name",
            "room_number",
            "room_type",
            "floor_label",
            "bed_capacity",
            "is_isolation_room",
            "is_active",
            "created_at",
            "updated_at",
        ]


class RoomCreateSerializer(serializers.Serializer):
    ward_id = serializers.UUIDField()
    room_number = serializers.CharField(max_length=40, allow_blank=False, trim_whitespace=True)
    room_type = serializers.ChoiceField(choices=RoomType.choices, default=RoomType.GENERAL_BAY)
    floor_label = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    bed_capacity = serializers.IntegerField(min_value=1, max_value=100, default=1)
    is_isolation_room = serializers.BooleanField(required=False, default=False)
    is_active = serializers.BooleanField(required=False, default=True)


class RoomPatchSerializer(serializers.Serializer):
    room_type = serializers.ChoiceField(choices=RoomType.choices, required=False)
    floor_label = serializers.CharField(
        max_length=40, required=False, allow_blank=True, trim_whitespace=True
    )
    bed_capacity = serializers.IntegerField(min_value=1, max_value=100, required=False)
    is_isolation_room = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)


class ActiveAllocationSummarySerializer(serializers.ModelSerializer):
    patient_id = serializers.UUIDField(read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    encounter_id = serializers.UUIDField(read_only=True, allow_null=True)
    admission_recommendation_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = BedAllocation
        fields = [
            "id",
            "allocation_number",
            "patient_id",
            "patient_uhid",
            "patient_name",
            "admission_id",
            "encounter_id",
            "admission_recommendation_id",
            "source_context",
            "allocation_status",
            "reserved_at",
            "allocated_at",
            "expected_discharge_at",
            "isolation_precaution",
            "notes",
        ]

    def get_patient_name(self, obj: BedAllocation) -> str:
        return obj.patient.full_name


class BedSerializer(serializers.ModelSerializer):
    hospital_id = serializers.UUIDField(read_only=True)
    ward_id = serializers.UUIDField(read_only=True)
    ward_code = serializers.CharField(source="ward.code", read_only=True)
    ward_name = serializers.CharField(source="ward.name", read_only=True)
    ward_type = serializers.CharField(source="ward.ward_type", read_only=True)
    department_id = serializers.UUIDField(source="ward.department_id", read_only=True)
    department_name = serializers.CharField(source="ward.department.name", read_only=True)
    room_id = serializers.UUIDField(read_only=True)
    room_number = serializers.CharField(source="room.room_number", read_only=True)
    room_type = serializers.CharField(source="room.room_type", read_only=True)
    daily_charge_service_id = serializers.UUIDField(read_only=True, allow_null=True)
    daily_charge_service_code = serializers.SerializerMethodField()
    last_cleaned_by_name = serializers.SerializerMethodField()
    active_allocation = serializers.SerializerMethodField()

    class Meta:
        model = Bed
        fields = [
            "id",
            "hospital_id",
            "ward_id",
            "ward_code",
            "ward_name",
            "ward_type",
            "department_id",
            "department_name",
            "room_id",
            "room_number",
            "room_type",
            "bed_code",
            "bed_label",
            "bed_type",
            "status",
            "is_clean",
            "is_isolation_bed",
            "status_reason",
            "last_cleaned_at",
            "last_cleaned_by_name",
            "daily_charge_service_id",
            "daily_charge_service_code",
            "version",
            "is_active",
            "active_allocation",
            "created_at",
            "updated_at",
        ]

    def get_daily_charge_service_code(self, obj: Bed) -> str | None:
        return obj.daily_charge_service.service_code if obj.daily_charge_service_id else None

    def get_last_cleaned_by_name(self, obj: Bed) -> str | None:
        return _actor_name(obj.last_cleaned_by) if obj.last_cleaned_by_id else None

    def get_active_allocation(self, obj: Bed) -> dict[str, Any] | None:
        prefetched = getattr(obj, "_prefetched_active_allocations", None)
        if prefetched is not None:
            row = prefetched[0] if prefetched else None
        else:
            row = (
                obj.allocations.select_related("patient")
                .filter(allocation_status__in=["reserved", "active"])
                .first()
            )
        return ActiveAllocationSummarySerializer(row).data if row is not None else None


class BedCreateSerializer(serializers.Serializer):
    room_id = serializers.UUIDField()
    bed_code = serializers.CharField(max_length=40, allow_blank=False, trim_whitespace=True)
    bed_label = serializers.CharField(max_length=80, allow_blank=False, trim_whitespace=True)
    bed_type = serializers.ChoiceField(choices=BedType.choices, default=BedType.STANDARD)
    is_isolation_bed = serializers.BooleanField(required=False, default=False)
    daily_charge_service_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    is_active = serializers.BooleanField(required=False, default=True)


class BedPatchSerializer(serializers.Serializer):
    bed_label = serializers.CharField(
        max_length=80, required=False, allow_blank=False, trim_whitespace=True
    )
    bed_type = serializers.ChoiceField(choices=BedType.choices, required=False)
    is_isolation_bed = serializers.BooleanField(required=False)
    daily_charge_service_id = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class BedAllocationSerializer(serializers.ModelSerializer):
    hospital_id = serializers.UUIDField(read_only=True)
    bed_id = serializers.UUIDField(read_only=True)
    bed_code = serializers.CharField(source="bed.bed_code", read_only=True)
    ward_name = serializers.CharField(source="bed.ward.name", read_only=True)
    room_number = serializers.CharField(source="bed.room.room_number", read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    encounter_id = serializers.UUIDField(read_only=True, allow_null=True)
    admission_recommendation_id = serializers.UUIDField(read_only=True, allow_null=True)
    allocated_by_name = serializers.SerializerMethodField()
    released_by_name = serializers.SerializerMethodField()

    class Meta:
        model = BedAllocation
        fields = [
            "id",
            "allocation_number",
            "hospital_id",
            "bed_id",
            "bed_code",
            "ward_name",
            "room_number",
            "patient_id",
            "patient_uhid",
            "patient_name",
            "admission_id",
            "encounter_id",
            "admission_recommendation_id",
            "source_context",
            "allocation_status",
            "reserved_at",
            "allocated_at",
            "released_at",
            "expected_discharge_at",
            "isolation_precaution",
            "notes",
            "release_reason",
            "cancel_reason",
            "allocated_by_name",
            "released_by_name",
            "created_at",
            "updated_at",
        ]

    def get_patient_name(self, obj: BedAllocation) -> str:
        return obj.patient.full_name

    def get_allocated_by_name(self, obj: BedAllocation) -> str:
        return _actor_name(obj.allocated_by)

    def get_released_by_name(self, obj: BedAllocation) -> str | None:
        return _actor_name(obj.released_by) if obj.released_by_id else None


class BedAssignRequestSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    admission_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    encounter_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    admission_recommendation_id = serializers.UUIDField(
        required=False, allow_null=True, default=None
    )
    source_context = serializers.ChoiceField(
        choices=AllocationSourceContext.choices,
        default=AllocationSourceContext.IPD_ADMISSION,
    )
    expected_discharge_at = serializers.DateTimeField(
        required=False, allow_null=True, default=None
    )
    isolation_precaution = serializers.BooleanField(required=False, default=False)
    notes = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class BedTransferRequestSerializer(serializers.Serializer):
    to_bed_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=300, allow_blank=False, trim_whitespace=True)
    isolation_precaution = serializers.BooleanField(required=False, allow_null=True, default=None)
    notes = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class BedReleaseRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, allow_blank=False, trim_whitespace=True)


BED_TRANSITION_ACTIONS = (
    ("request_cleaning", "Request Cleaning"),
    ("start_cleaning", "Start Cleaning"),
    ("complete_cleaning", "Complete Cleaning"),
    ("set_isolation", "Place Isolation Hold"),
    ("clear_isolation", "Clear Isolation Hold"),
    ("set_maintenance", "Place Under Maintenance"),
    ("clear_maintenance", "Clear Maintenance"),
)


class BedStatusTransitionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=BED_TRANSITION_ACTIONS)
    reason = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    expected_version = serializers.IntegerField(
        min_value=1, required=False, allow_null=True, default=None
    )


class BedTransferHistorySerializer(serializers.ModelSerializer):
    from_bed_code = serializers.SerializerMethodField()
    to_bed_code = serializers.SerializerMethodField()
    patient_uhid = serializers.SerializerMethodField()
    patient_name = serializers.SerializerMethodField()
    performed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = BedTransferHistory
        fields = [
            "id",
            "transfer_number",
            "patient_id",
            "patient_uhid",
            "patient_name",
            "admission_id",
            "from_allocation_id",
            "to_allocation_id",
            "from_bed_id",
            "from_bed_code",
            "to_bed_id",
            "to_bed_code",
            "event_type",
            "from_status",
            "to_status",
            "reason",
            "performed_by_name",
            "occurred_at",
        ]

    def get_from_bed_code(self, obj: BedTransferHistory) -> str | None:
        return obj.from_bed.bed_code if obj.from_bed_id else None

    def get_to_bed_code(self, obj: BedTransferHistory) -> str | None:
        return obj.to_bed.bed_code if obj.to_bed_id else None

    def get_patient_uhid(self, obj: BedTransferHistory) -> str | None:
        return obj.patient.uhid if obj.patient_id else None

    def get_patient_name(self, obj: BedTransferHistory) -> str | None:
        return obj.patient.full_name if obj.patient_id else None

    def get_performed_by_name(self, obj: BedTransferHistory) -> str:
        return _actor_name(obj.performed_by)


class BedOccupancySummarySerializer(serializers.Serializer):
    total_beds = serializers.IntegerField()
    available = serializers.IntegerField()
    reserved = serializers.IntegerField()
    occupied = serializers.IntegerField()
    cleaning_required = serializers.IntegerField()
    cleaning_in_progress = serializers.IntegerField()
    isolation_blocked = serializers.IntegerField()
    out_of_service = serializers.IntegerField()
    occupancy_percent = serializers.FloatField()
    valid_statuses = serializers.ListField(child=serializers.CharField(), default=list(BedStatus.values))


class BedOccupancyBoardSerializer(serializers.Serializer):
    summary = BedOccupancySummarySerializer()
    wards = WardSerializer(many=True)
    rooms = RoomSerializer(many=True)
    beds = BedSerializer(many=True)
