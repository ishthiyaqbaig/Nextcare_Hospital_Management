from rest_framework import serializers

from .models import (
    ImagingAttachment,
    ImagingModality,
    ImagingOrder,
    ImagingOrderEvent,
    ImagingPriority,
    ImagingProcedure,
    ImagingReport,
    ImagingReportVersion,
)


class ImagingModalitySerializer(serializers.ModelSerializer):
    class Meta:
        model = ImagingModality
        fields = ["id", "code", "name", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class ImagingProcedureSerializer(serializers.ModelSerializer):
    modality_name = serializers.CharField(source="modality.name", read_only=True)

    class Meta:
        model = ImagingProcedure
        fields = [
            "id",
            "modality",
            "modality_name",
            "service",
            "code",
            "name",
            "description",
            "preparation_instructions",
            "duration_minutes",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ImagingOrderCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    encounter_id = serializers.UUIDField()
    procedure_id = serializers.UUIDField()
    radiology_department_id = serializers.UUIDField(required=False)
    priority = serializers.ChoiceField(
        choices=ImagingPriority.choices, required=False, default=ImagingPriority.ROUTINE
    )
    clinical_indication = serializers.CharField()
    instructions = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(max_length=120)


class ImagingOrderSerializer(serializers.ModelSerializer):
    patient_name = serializers.SerializerMethodField()
    procedure_name = serializers.CharField(source="procedure.name", read_only=True)
    preparation_instructions = serializers.CharField(
        source="procedure.preparation_instructions", read_only=True
    )

    class Meta:
        model = ImagingOrder
        fields = [
            "id",
            "order_number",
            "patient",
            "patient_name",
            "encounter",
            "procedure",
            "procedure_name",
            "radiology_department",
            "priority",
            "status",
            "clinical_indication",
            "instructions",
            "scheduled_for",
            "preparation_status",
            "preparation_notes",
            "completed_at",
            "cancelled_at",
            "cancellation_reason",
            "created_at",
            "preparation_instructions",
        ]

    def get_patient_name(self, obj) -> str:
        return f"{obj.patient.first_name} {obj.patient.last_name}".strip()


class ImagingOrderEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.full_name", read_only=True)

    class Meta:
        model = ImagingOrderEvent
        fields = [
            "id",
            "from_status",
            "to_status",
            "reason",
            "actor_name",
            "occurred_at",
        ]


class ScheduleSerializer(serializers.Serializer):
    scheduled_for = serializers.DateTimeField()
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class PreparationSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["pending", "complete", "not_required"])
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class ReportDraftSerializer(serializers.Serializer):
    technique = serializers.CharField(required=False, allow_blank=True, default="")
    findings = serializers.CharField()
    impression = serializers.CharField()
    recommendations = serializers.CharField(
        required=False, allow_blank=True, default=""
    )


class ReportAmendSerializer(ReportDraftSerializer):
    amendment_reason = serializers.CharField()


class ImagingReportVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImagingReportVersion
        fields = [
            "id",
            "version",
            "status",
            "technique",
            "findings",
            "impression",
            "recommendations",
            "amendment_reason",
            "authored_by",
            "approved_by",
            "approved_at",
            "released_at",
            "created_at",
        ]


class ImagingReportSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    patient_uhid = serializers.CharField(source="order.patient.uhid", read_only=True)
    versions = ImagingReportVersionSerializer(many=True, read_only=True)

    class Meta:
        model = ImagingReport
        fields = [
            "id",
            "report_number",
            "order",
            "order_number",
            "patient_uhid",
            "status",
            "current_version",
            "approved_by",
            "approved_at",
            "released_by",
            "released_at",
            "versions",
            "created_at",
        ]


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImagingAttachment
        fields = [
            "id",
            "order",
            "report",
            "original_filename",
            "content_type",
            "byte_size",
            "sha256",
            "status",
            "created_at",
        ]
