from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.patients.models import Patient

from .models import AssessmentType, NursingAssessment, NursingAssessmentStatus

IMMUTABLE_ASSESSMENT_INPUT_FIELDS = frozenset(
    {
        "status",
        "recorded_by",
        "recorded_by_id",
        "completed_by",
        "completed_by_id",
        "completed_at",
        "assessment_number",
    }
)


def _display_user_name(user) -> str:
    if user is None:
        return ""
    full = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}".strip()
    return full or getattr(user, "username", "") or str(user.id)


class NursingAssessmentSerializer(serializers.ModelSerializer):
    encounter_id = serializers.UUIDField(read_only=True)
    encounter_number = serializers.CharField(
        source="encounter.encounter_number", read_only=True
    )
    encounter_status = serializers.CharField(source="encounter.status", read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    patient_date_of_birth = serializers.DateField(
        source="patient.date_of_birth", read_only=True, allow_null=True
    )
    patient_approximate_age = serializers.IntegerField(
        source="patient.age_years_estimate", read_only=True, allow_null=True
    )
    patient_sex = serializers.CharField(
        source="patient.sex_at_registration", read_only=True, allow_null=True
    )
    department_id = serializers.UUIDField(read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    assigned_doctor_id = serializers.UUIDField(read_only=True, allow_null=True)
    assigned_doctor_name = serializers.SerializerMethodField()
    recorded_by_id = serializers.UUIDField(read_only=True)
    recorded_by_name = serializers.SerializerMethodField()
    completed_by_id = serializers.UUIDField(read_only=True, allow_null=True)
    completed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = NursingAssessment
        fields = [
            "id",
            "assessment_number",
            "encounter_id",
            "encounter_number",
            "encounter_status",
            "patient_id",
            "patient_uhid",
            "patient_name",
            "patient_date_of_birth",
            "patient_approximate_age",
            "patient_sex",
            "department_id",
            "department_code",
            "department_name",
            "assigned_doctor_id",
            "assigned_doctor_name",
            "recorded_by_id",
            "recorded_by_name",
            "completed_by_id",
            "completed_by_name",
            "assessment_type",
            "status",
            "temperature_c",
            "pulse_bpm",
            "respiratory_rate",
            "systolic_bp_mmhg",
            "diastolic_bp_mmhg",
            "spo2_percent",
            "weight_kg",
            "height_cm",
            "pain_score",
            "observations",
            "escalation_flag",
            "escalation_note",
            "handoff_confirmed",
            "handoff_note",
            "recorded_at",
            "completed_at",
            "version",
            "created_at",
            "updated_at",
        ]

    def get_patient_name(self, obj: NursingAssessment) -> str:
        return obj.patient.full_name

    def get_assigned_doctor_name(self, obj: NursingAssessment) -> str | None:
        if obj.assigned_doctor_id and obj.assigned_doctor:
            return obj.assigned_doctor.display_name
        return None

    def get_recorded_by_name(self, obj: NursingAssessment) -> str:
        return _display_user_name(obj.recorded_by)

    def get_completed_by_name(self, obj: NursingAssessment) -> str | None:
        if obj.completed_by_id:
            return _display_user_name(obj.completed_by)
        return None


class NursingWorklistItemSerializer(serializers.Serializer):
    encounter_id = serializers.UUIDField()
    encounter_number = serializers.CharField()
    encounter_status = serializers.CharField()
    visit_type = serializers.CharField()
    reason = serializers.CharField(allow_blank=True)
    department_id = serializers.UUIDField()
    department_code = serializers.CharField()
    department_name = serializers.CharField()
    patient_id = serializers.UUIDField()
    patient_uhid = serializers.CharField()
    patient_name = serializers.CharField()
    patient_date_of_birth = serializers.DateField(allow_null=True)
    patient_approximate_age = serializers.IntegerField(allow_null=True)
    patient_sex = serializers.CharField(allow_null=True)
    assigned_doctor_id = serializers.UUIDField(allow_null=True)
    assigned_doctor_name = serializers.CharField(allow_null=True)
    queue_token_id = serializers.UUIDField(allow_null=True)
    display_token = serializers.CharField(allow_null=True)
    queue_status = serializers.CharField(allow_null=True)
    priority = serializers.IntegerField(allow_null=True)
    counter_label = serializers.CharField(allow_null=True)
    latest_assessment_id = serializers.UUIDField(allow_null=True)
    latest_assessment_number = serializers.CharField(allow_null=True)
    latest_assessment_status = serializers.ChoiceField(
        choices=NursingAssessmentStatus.choices, allow_null=True
    )
    completed_assessment_count = serializers.IntegerField()
    has_draft = serializers.BooleanField()
    has_completed = serializers.BooleanField()
    encounter_created_at = serializers.DateTimeField()
    started_at = serializers.DateTimeField(allow_null=True)


def _reject_immutable_fields(attrs: dict[str, Any], raw_data: Any) -> None:
    if not isinstance(raw_data, dict):
        return
    blocked = sorted(k for k in raw_data if k in IMMUTABLE_ASSESSMENT_INPUT_FIELDS)
    if blocked:
        raise serializers.ValidationError(
            {
                key: ["This field is server-managed and cannot be supplied by clients."]
                for key in blocked
            }
        )


def _reject_bool_numbers(raw_data: Any) -> None:
    if not isinstance(raw_data, dict):
        return
    numeric_keys = (
        "temperature_c",
        "pulse_bpm",
        "respiratory_rate",
        "systolic_bp_mmhg",
        "diastolic_bp_mmhg",
        "spo2_percent",
        "weight_kg",
        "height_cm",
        "pain_score",
    )
    errors: dict[str, list[str]] = {}
    for key in numeric_keys:
        if key in raw_data and isinstance(raw_data[key], bool):
            errors[key] = ["Must be a valid number, not a boolean."]
    if errors:
        raise serializers.ValidationError(errors)


class NursingAssessmentCreateSerializer(serializers.Serializer):
    encounter_id = serializers.UUIDField()
    patient_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    assessment_type = serializers.ChoiceField(
        choices=AssessmentType.choices,
        required=False,
        default=AssessmentType.OUTPATIENT_VITALS,
    )
    temperature_c = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("25.00"),
        max_value=Decimal("45.00"),
    )
    pulse_bpm = serializers.IntegerField(
        required=False, allow_null=True, min_value=20, max_value=300
    )
    respiratory_rate = serializers.IntegerField(
        required=False, allow_null=True, min_value=4, max_value=80
    )
    systolic_bp_mmhg = serializers.IntegerField(
        required=False, allow_null=True, min_value=30, max_value=300
    )
    diastolic_bp_mmhg = serializers.IntegerField(
        required=False, allow_null=True, min_value=10, max_value=250
    )
    spo2_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
    )
    weight_kg = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.20"),
        max_value=Decimal("500.00"),
    )
    height_cm = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("20.00"),
        max_value=Decimal("275.00"),
    )
    pain_score = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, max_value=10
    )
    observations = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    escalation_flag = serializers.BooleanField(required=False, default=False)
    escalation_note = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    handoff_note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    recorded_at = serializers.DateTimeField(required=False, allow_null=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        _reject_immutable_fields(attrs, self.initial_data)
        _reject_bool_numbers(self.initial_data)
        sys_bp = attrs.get("systolic_bp_mmhg")
        dia_bp = attrs.get("diastolic_bp_mmhg")
        if sys_bp is not None and dia_bp is not None and sys_bp <= dia_bp:
            raise serializers.ValidationError(
                {
                    "systolic_bp_mmhg": [
                        "Systolic BP (mmHg) must be greater than diastolic BP (mmHg)."
                    ]
                }
            )
        return attrs


class NursingAssessmentUpdateSerializer(serializers.Serializer):
    temperature_c = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("25.00"),
        max_value=Decimal("45.00"),
    )
    pulse_bpm = serializers.IntegerField(
        required=False, allow_null=True, min_value=20, max_value=300
    )
    respiratory_rate = serializers.IntegerField(
        required=False, allow_null=True, min_value=4, max_value=80
    )
    systolic_bp_mmhg = serializers.IntegerField(
        required=False, allow_null=True, min_value=30, max_value=300
    )
    diastolic_bp_mmhg = serializers.IntegerField(
        required=False, allow_null=True, min_value=10, max_value=250
    )
    spo2_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
    )
    weight_kg = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.20"),
        max_value=Decimal("500.00"),
    )
    height_cm = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("20.00"),
        max_value=Decimal("275.00"),
    )
    pain_score = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, max_value=10
    )
    observations = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, trim_whitespace=True
    )
    escalation_flag = serializers.BooleanField(required=False)
    escalation_note = serializers.CharField(
        max_length=500, required=False, allow_blank=True, trim_whitespace=True
    )
    handoff_note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, trim_whitespace=True
    )
    recorded_at = serializers.DateTimeField(required=False, allow_null=False)
    expected_version = serializers.IntegerField(
        min_value=1, required=False, allow_null=True
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        _reject_immutable_fields(attrs, self.initial_data)
        _reject_bool_numbers(self.initial_data)
        if isinstance(self.initial_data, dict):
            forbidden_refs = [
                k
                for k in ("encounter_id", "patient_id", "department_id", "assigned_doctor_id")
                if k in self.initial_data
            ]
            if forbidden_refs:
                raise serializers.ValidationError(
                    {
                        key: ["Canonical encounter context cannot be reassigned during update."]
                        for key in forbidden_refs
                    }
                )
        return attrs


class NursingAssessmentCompleteSerializer(serializers.Serializer):
    handoff_confirmed = serializers.BooleanField()
    handoff_note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    expected_version = serializers.IntegerField(
        min_value=1, required=False, allow_null=True
    )


def build_patient_display_name(patient: Patient) -> str:
    return patient.full_name
