from rest_framework import serializers

from apps.appointments.models import QueueToken, VisitType
from apps.opd.models import Encounter


class EncounterSummarySerializer(serializers.ModelSerializer):
    patient_id = serializers.UUIDField(read_only=True)
    appointment_id = serializers.UUIDField(read_only=True)
    doctor_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Encounter
        fields = [
            "id",
            "encounter_number",
            "patient_id",
            "appointment_id",
            "doctor_id",
            "department_id",
            "visit_type",
            "status",
            "reason",
            "follow_up",
            "started_at",
            "completed_at",
            "created_by_id",
            "created_at",
            "updated_at",
        ]


class QueueTokenSerializer(serializers.ModelSerializer):
    display_token = serializers.CharField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    doctor_id = serializers.UUIDField(read_only=True)
    doctor_name = serializers.SerializerMethodField()
    patient_id = serializers.UUIDField(read_only=True)
    uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    appointment_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = QueueToken
        fields = [
            "id",
            "token_number",
            "display_token",
            "sequence_number",
            "queue_date",
            "department_id",
            "department_code",
            "department_name",
            "doctor_id",
            "doctor_name",
            "patient_id",
            "uhid",
            "patient_name",
            "appointment_id",
            "encounter_id",
            "priority",
            "counter_label",
            "status",
            "skip_reason",
            "cancel_reason",
            "cancelled_at",
            "called_at",
            "started_at",
            "completed_at",
            "version",
            "created_at",
            "updated_at",
        ]

    def get_doctor_name(self, obj: QueueToken) -> str | None:
        return obj.doctor.display_name if obj.doctor_id else None

    def get_patient_name(self, obj: QueueToken) -> str:
        return obj.patient.full_name


class AppointmentCheckInRequestSerializer(serializers.Serializer):
    counter_label = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default="", trim_whitespace=False
    )
    priority = serializers.IntegerField(
        min_value=1, max_value=5, required=False, allow_null=True, default=None
    )


class QueueTokenCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    department_id = serializers.UUIDField()
    doctor_id = serializers.UUIDField(required=False, allow_null=True)
    appointment_id = serializers.UUIDField(required=False, allow_null=True)
    priority = serializers.IntegerField(
        min_value=1, max_value=5, required=False, allow_null=True, default=None
    )
    counter_label = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default="", trim_whitespace=False
    )


class QueueTokenCallSerializer(serializers.Serializer):
    counter_label = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default="", trim_whitespace=False
    )
    expected_version = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class QueueTokenSkipSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, allow_blank=False, trim_whitespace=True)
    expected_version = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class QueueTokenCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, allow_blank=False, trim_whitespace=True)
    expected_version = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class QueueTokenPrioritySerializer(serializers.Serializer):
    priority = serializers.IntegerField(min_value=1, max_value=5)
    reason = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    expected_version = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class QueueTokenVersionSerializer(serializers.Serializer):
    expected_version = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class QueueDepartmentSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()
    allows_appointments = serializers.BooleanField()
    approved_counters = serializers.ListField(child=serializers.CharField())


class QueueTokenEnsureEncounterSerializer(serializers.Serializer):
    """Reception-only request to create/link canonical Encounter for a walk-in QueueToken."""

    doctor_id = serializers.UUIDField(required=False, allow_null=True)
    visit_type = serializers.ChoiceField(
        choices=VisitType.choices, required=False, default=VisitType.NEW
    )
    reason = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    expected_version = serializers.IntegerField(min_value=1, required=False, allow_null=True)
