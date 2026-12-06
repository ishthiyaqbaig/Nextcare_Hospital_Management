from datetime import datetime

from rest_framework import serializers

from apps.appointments.models import QueueToken, QueueTokenStatus

from .models import Encounter


class OpdEncounterDetailSerializer(serializers.ModelSerializer):
    """Canonical OPD Encounter & Worklist representation backed by prefetched relations."""

    patient_id = serializers.UUIDField(read_only=True)
    uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    appointment_id = serializers.UUIDField(read_only=True)
    appointment_status = serializers.SerializerMethodField()
    appointment_start_at = serializers.SerializerMethodField()
    doctor_id = serializers.UUIDField(read_only=True)
    doctor_name = serializers.SerializerMethodField()
    department_id = serializers.UUIDField(read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    origin_queue_token_id = serializers.UUIDField(read_only=True)
    consultation_service_code = serializers.CharField(read_only=True, allow_null=True)
    consultation_service_name = serializers.CharField(read_only=True, allow_null=True)
    consultation_service_snapshot_status = serializers.CharField(read_only=True)
    consultation_service_snapshot_at = serializers.DateTimeField(read_only=True, allow_null=True)
    queue_token_id = serializers.SerializerMethodField()
    queue_token_number = serializers.SerializerMethodField()
    queue_token_status = serializers.SerializerMethodField()
    created_by_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Encounter
        fields = [
            "id",
            "encounter_number",
            "patient_id",
            "uhid",
            "patient_name",
            "appointment_id",
            "appointment_status",
            "appointment_start_at",
            "origin_queue_token_id",
            "doctor_id",
            "doctor_name",
            "department_id",
            "department_code",
            "department_name",
            "consultation_service_code",
            "consultation_service_name",
            "consultation_service_snapshot_status",
            "consultation_service_snapshot_at",
            "visit_type",
            "status",
            "reason",
            "follow_up",
            "queue_token_id",
            "queue_token_number",
            "queue_token_status",
            "started_at",
            "completed_at",
            "created_by_id",
            "created_at",
            "updated_at",
        ]

    @staticmethod
    def _resolve_primary_token(obj: Encounter) -> QueueToken | None:
        tokens = list(obj.queue_tokens.all())
        if not tokens:
            return None
        for token in tokens:
            if token.status != QueueTokenStatus.CANCELLED:
                return token
        return tokens[0]

    def get_patient_name(self, obj: Encounter) -> str:
        return obj.patient.full_name

    def get_doctor_name(self, obj: Encounter) -> str | None:
        return obj.doctor.display_name if obj.doctor_id else None

    def get_appointment_status(self, obj: Encounter) -> str | None:
        return obj.appointment.status if obj.appointment_id else None

    def get_appointment_start_at(self, obj: Encounter) -> datetime | None:
        return obj.appointment.start_at if obj.appointment_id else None

    def get_queue_token_id(self, obj: Encounter) -> str | None:
        token = self._resolve_primary_token(obj)
        return str(token.id) if token is not None else None

    def get_queue_token_number(self, obj: Encounter) -> str | None:
        token = self._resolve_primary_token(obj)
        return token.token_number if token is not None else None

    def get_queue_token_status(self, obj: Encounter) -> str | None:
        token = self._resolve_primary_token(obj)
        return token.status if token is not None else None


class OpdEncounterUpdateSerializer(serializers.Serializer):
    """Writable clinical consultation operational notes fields for PATCH."""

    reason = serializers.CharField(
        max_length=300,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    follow_up = serializers.CharField(
        max_length=4000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )

    def validate(self, attrs):
        allowed_fields = set(self.fields.keys())
        unexpected = sorted(set(self.initial_data.keys()) - allowed_fields)
        if unexpected:
            raise serializers.ValidationError(
                {
                    field: ["This field cannot be modified via encounter PATCH."]
                    for field in unexpected
                }
            )
        if not attrs:
            raise serializers.ValidationError(
                {
                    "detail": [
                        "At least one writable field ('reason' or 'follow_up') must be provided."
                    ]
                }
            )
        return attrs
