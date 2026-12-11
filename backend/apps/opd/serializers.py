from datetime import datetime

from rest_framework import serializers

from apps.appointments.models import QueueToken, QueueTokenStatus

from .models import (
    AdmissionType,
    CertificateType,
    Encounter,
    OpdAdmissionRecommendation,
    OpdFollowUpPlan,
    OpdMedicalCertificate,
    OpdReferral,
    PreferredWardType,
    ReferralType,
    ReferralUrgency,
)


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


class OpdReferralSerializer(serializers.ModelSerializer):
    encounter_id = serializers.UUIDField(read_only=True)
    encounter_number = serializers.CharField(source="encounter.encounter_number", read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    referring_doctor_id = serializers.UUIDField(read_only=True)
    referring_doctor_name = serializers.SerializerMethodField()
    referring_department_id = serializers.UUIDField(read_only=True)
    referring_department_name = serializers.CharField(
        source="referring_department.name", read_only=True
    )
    target_department_id = serializers.UUIDField(read_only=True)
    target_department_name = serializers.SerializerMethodField()
    target_doctor_id = serializers.UUIDField(read_only=True)
    target_doctor_name = serializers.SerializerMethodField()

    class Meta:
        model = OpdReferral
        fields = [
            "id",
            "referral_number",
            "encounter_id",
            "encounter_number",
            "patient_id",
            "uhid",
            "patient_name",
            "referring_doctor_id",
            "referring_doctor_name",
            "referring_department_id",
            "referring_department_name",
            "referral_type",
            "target_department_id",
            "target_department_name",
            "target_doctor_id",
            "target_doctor_name",
            "external_specialist_name",
            "external_facility_name",
            "urgency",
            "reason",
            "clinical_summary",
            "status",
            "acknowledged_at",
            "acknowledgement_note",
            "cancel_reason",
            "cancelled_at",
            "created_at",
            "updated_at",
        ]

    def get_patient_name(self, obj: OpdReferral) -> str:
        return obj.patient.full_name

    def get_referring_doctor_name(self, obj: OpdReferral) -> str:
        return obj.referring_doctor.display_name

    def get_target_department_name(self, obj: OpdReferral) -> str | None:
        return obj.target_department.name if obj.target_department_id else None

    def get_target_doctor_name(self, obj: OpdReferral) -> str | None:
        return obj.target_doctor.display_name if obj.target_doctor_id else None


class OpdReferralCreateSerializer(serializers.Serializer):
    referral_type = serializers.ChoiceField(
        choices=ReferralType.choices, default=ReferralType.INTERNAL_DEPARTMENT
    )
    target_department_id = serializers.UUIDField(required=False, allow_null=True)
    target_doctor_id = serializers.UUIDField(required=False, allow_null=True)
    external_specialist_name = serializers.CharField(
        max_length=160, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    external_facility_name = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    urgency = serializers.ChoiceField(
        choices=ReferralUrgency.choices, default=ReferralUrgency.ROUTINE
    )
    reason = serializers.CharField(max_length=500, allow_blank=False, trim_whitespace=True)
    clinical_summary = serializers.CharField(
        max_length=4000, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class OpdCancelReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, allow_blank=False, trim_whitespace=True)


class OpdReferralAcknowledgeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=("accepted", "completed"), default="accepted"
    )
    note = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class OpdAdmissionRecommendationSerializer(serializers.ModelSerializer):
    encounter_id = serializers.UUIDField(read_only=True)
    encounter_number = serializers.CharField(source="encounter.encounter_number", read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    recommended_by_doctor_id = serializers.UUIDField(read_only=True)
    recommended_by_doctor_name = serializers.SerializerMethodField()
    originating_department_id = serializers.UUIDField(read_only=True)
    originating_department_name = serializers.CharField(
        source="originating_department.name", read_only=True
    )
    recommended_department_id = serializers.UUIDField(read_only=True)
    recommended_department_name = serializers.CharField(
        source="recommended_department.name", read_only=True
    )

    class Meta:
        model = OpdAdmissionRecommendation
        fields = [
            "id",
            "recommendation_number",
            "encounter_id",
            "encounter_number",
            "patient_id",
            "uhid",
            "patient_name",
            "recommended_by_doctor_id",
            "recommended_by_doctor_name",
            "originating_department_id",
            "originating_department_name",
            "recommended_department_id",
            "recommended_department_name",
            "admission_type",
            "preferred_ward_type",
            "provisional_diagnosis",
            "clinical_indication",
            "estimated_length_of_stay_days",
            "isolation_required",
            "status",
            "cancel_reason",
            "cancelled_at",
            "created_at",
            "updated_at",
        ]

    def get_patient_name(self, obj: OpdAdmissionRecommendation) -> str:
        return obj.patient.full_name

    def get_recommended_by_doctor_name(self, obj: OpdAdmissionRecommendation) -> str:
        return obj.recommended_by_doctor.display_name


class OpdAdmissionRecommendationCreateSerializer(serializers.Serializer):
    recommended_department_id = serializers.UUIDField(required=False, allow_null=True)
    admission_type = serializers.ChoiceField(
        choices=AdmissionType.choices, default=AdmissionType.ELECTIVE
    )
    preferred_ward_type = serializers.ChoiceField(
        choices=PreferredWardType.choices, default=PreferredWardType.GENERAL
    )
    provisional_diagnosis = serializers.CharField(
        max_length=300, allow_blank=False, trim_whitespace=True
    )
    clinical_indication = serializers.CharField(
        max_length=4000, allow_blank=False, trim_whitespace=True
    )
    estimated_length_of_stay_days = serializers.IntegerField(
        min_value=1, max_value=365, required=False, allow_null=True
    )
    isolation_required = serializers.BooleanField(required=False, default=False)


class OpdMedicalCertificateSerializer(serializers.ModelSerializer):
    encounter_id = serializers.UUIDField(read_only=True)
    encounter_number = serializers.CharField(source="encounter.encounter_number", read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    doctor_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = OpdMedicalCertificate
        fields = [
            "id",
            "certificate_number",
            "encounter_id",
            "encounter_number",
            "patient_id",
            "uhid",
            "patient_name",
            "doctor_id",
            "department_id",
            "certificate_type",
            "valid_from",
            "valid_to",
            "rest_days",
            "fitness_status",
            "clinical_remarks",
            "status",
            "doctor_name_snapshot",
            "doctor_registration_snapshot",
            "department_name_snapshot",
            "issued_at",
            "cancel_reason",
            "cancelled_at",
            "created_at",
            "updated_at",
        ]

    def get_patient_name(self, obj: OpdMedicalCertificate) -> str:
        return obj.patient.full_name


class OpdMedicalCertificateCreateSerializer(serializers.Serializer):
    certificate_type = serializers.ChoiceField(
        choices=CertificateType.choices, default=CertificateType.SICK_LEAVE
    )
    valid_from = serializers.DateField()
    valid_to = serializers.DateField(required=False, allow_null=True)
    rest_days = serializers.IntegerField(
        min_value=1, max_value=365, required=False, allow_null=True
    )
    fitness_status = serializers.CharField(
        max_length=160, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    clinical_remarks = serializers.CharField(
        max_length=4000, allow_blank=False, trim_whitespace=True
    )


class OpdFollowUpPlanSerializer(serializers.ModelSerializer):
    encounter_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    doctor_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    follow_up_department_id = serializers.UUIDField(read_only=True)
    follow_up_department_name = serializers.SerializerMethodField()

    class Meta:
        model = OpdFollowUpPlan
        fields = [
            "id",
            "encounter_id",
            "patient_id",
            "doctor_id",
            "department_id",
            "follow_up_date",
            "follow_up_department_id",
            "follow_up_department_name",
            "instructions",
            "warning_signs",
            "status",
            "created_at",
            "updated_at",
        ]

    def get_follow_up_department_name(self, obj: OpdFollowUpPlan) -> str | None:
        return obj.follow_up_department.name if obj.follow_up_department_id else None


class OpdFollowUpPlanUpsertSerializer(serializers.Serializer):
    follow_up_date = serializers.DateField()
    follow_up_department_id = serializers.UUIDField(required=False, allow_null=True)
    instructions = serializers.CharField(
        max_length=4000, allow_blank=False, trim_whitespace=True
    )
    warning_signs = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class OpdReferralTargetsSerializer(serializers.Serializer):
    departments = serializers.ListField(child=serializers.DictField())
    doctors = serializers.ListField(child=serializers.DictField())
