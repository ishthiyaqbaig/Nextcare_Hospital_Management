from decimal import Decimal

from rest_framework import serializers

from .models import (
    AssessmentType,
    CarePlanStatus,
    CareSetting,
    CareTaskStatus,
    EscalationLevel,
    IntakeOutputRecord,
    IoCategory,
    IoEntryType,
    MarAdministrationStatus,
    MedicationAdministrationRecord,
    NursingAssessment,
    NursingCarePlan,
    NursingCareTask,
    SeniorApprovalRequestType,
    SeniorNursingApproval,
    ShiftCode,
    ShiftHandover,
)
from .serializers import _display_user_name


class InpatientNursingAssessmentSerializer(serializers.ModelSerializer):
    admission_id = serializers.UUIDField(read_only=True, allow_null=True)
    admission_number = serializers.SerializerMethodField()
    encounter_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = NursingAssessment
        fields = [
            "id",
            "assessment_number",
            "admission_id",
            "admission_number",
            "encounter_id",
            "patient_id",
            "patient_uhid",
            "department_id",
            "care_context",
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
            "recorded_by_name",
            "recorded_at",
            "completed_at",
        ]

    def get_admission_number(self, obj: NursingAssessment) -> str | None:
        return obj.admission.admission_number if obj.admission_id else None

    def get_recorded_by_name(self, obj: NursingAssessment) -> str:
        return _display_user_name(obj.recorded_by)


def _validate_inpatient_setting(value: str) -> str:
    """Reject outpatient context on inpatient nursing write endpoints."""
    if value == CareSetting.OUTPATIENT:
        raise serializers.ValidationError(
            "Outpatient care setting is not valid for inpatient nursing endpoints."
        )
    return value


class InpatientNursingAssessmentCreateSerializer(serializers.Serializer):
    admission_id = serializers.UUIDField()
    care_context = serializers.ChoiceField(
        choices=CareSetting.choices,
        default=CareSetting.WARD,
        validators=[_validate_inpatient_setting],
    )
    assessment_type = serializers.ChoiceField(
        choices=(
            AssessmentType.INPATIENT_ADMISSION,
            AssessmentType.WARD_SHIFT_VITALS,
            AssessmentType.ICU_MONITORING,
        ),
        default=AssessmentType.WARD_SHIFT_VITALS,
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
        min_value=Decimal("0.01"),
    )
    height_cm = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.01"),
    )
    pain_score = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, max_value=10
    )
    observations = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=4000, trim_whitespace=True
    )
    escalation_flag = serializers.BooleanField(required=False, default=False)
    escalation_note = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=2000, trim_whitespace=True
    )

    def validate(self, attrs):
        sys_bp = attrs.get("systolic_bp_mmhg")
        dia_bp = attrs.get("diastolic_bp_mmhg")
        if sys_bp is not None and dia_bp is not None and sys_bp <= dia_bp:
            raise serializers.ValidationError(
                {"systolic_bp_mmhg": "Systolic BP must be greater than diastolic BP."}
            )
        if attrs.get("escalation_flag") and not (attrs.get("escalation_note") or "").strip():
            raise serializers.ValidationError(
                {"escalation_note": "Escalation note is required when escalation_flag is true."}
            )
        return attrs


class NursingCareTaskSerializer(serializers.ModelSerializer):
    care_plan_id = serializers.UUIDField(read_only=True)
    admission_id = serializers.UUIDField(read_only=True)
    assigned_to_id = serializers.UUIDField(read_only=True, allow_null=True)
    completed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = NursingCareTask
        fields = [
            "id",
            "care_plan_id",
            "admission_id",
            "title",
            "instructions",
            "frequency_label",
            "scheduled_for",
            "assigned_to_id",
            "status",
            "completed_by_name",
            "completed_at",
            "outcome_note",
            "created_at",
        ]

    def get_completed_by_name(self, obj: NursingCareTask) -> str | None:
        return _display_user_name(obj.completed_by) if obj.completed_by_id else None


class NursingCareTaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, allow_blank=False, trim_whitespace=True)
    instructions = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=2000, trim_whitespace=True
    )
    frequency_label = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=80, trim_whitespace=True
    )
    scheduled_for = serializers.DateTimeField(required=False, allow_null=True, default=None)
    assigned_to_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class NursingCareTaskUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=(CareTaskStatus.IN_PROGRESS, CareTaskStatus.COMPLETED, CareTaskStatus.SKIPPED)
    )
    outcome_note = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=2000, trim_whitespace=True
    )


class NursingCarePlanSerializer(serializers.ModelSerializer):
    admission_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    created_by_name = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()
    tasks = NursingCareTaskSerializer(many=True, read_only=True)

    class Meta:
        model = NursingCarePlan
        fields = [
            "id",
            "plan_number",
            "admission_id",
            "patient_id",
            "encounter_id",
            "department_id",
            "care_setting",
            "problem_statement",
            "nursing_diagnosis",
            "goal_description",
            "interventions",
            "status",
            "created_by_name",
            "approved_by_name",
            "approved_at",
            "tasks",
            "created_at",
            "updated_at",
        ]

    def get_created_by_name(self, obj: NursingCarePlan) -> str:
        return _display_user_name(obj.created_by)

    def get_approved_by_name(self, obj: NursingCarePlan) -> str | None:
        return _display_user_name(obj.approved_by) if obj.approved_by_id else None


class NursingCarePlanCreateSerializer(serializers.Serializer):
    admission_id = serializers.UUIDField()
    care_setting = serializers.ChoiceField(
        choices=CareSetting.choices,
        default=CareSetting.WARD,
        validators=[_validate_inpatient_setting],
    )
    problem_statement = serializers.CharField(
        max_length=300, allow_blank=False, trim_whitespace=True
    )
    nursing_diagnosis = serializers.CharField(
        max_length=300, allow_blank=False, trim_whitespace=True
    )
    goal_description = serializers.CharField(
        max_length=4000, allow_blank=False, trim_whitespace=True
    )
    interventions = serializers.CharField(
        max_length=4000, allow_blank=False, trim_whitespace=True
    )
    require_senior_review = serializers.BooleanField(required=False, default=False)
    tasks = NursingCareTaskCreateSerializer(many=True, required=False, default=list)


class NursingCarePlanStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=(
            CarePlanStatus.UNDER_REVIEW,
            CarePlanStatus.COMPLETED,
            CarePlanStatus.DISCONTINUED,
        )
    )


class MedicationAdministrationRecordSerializer(serializers.ModelSerializer):
    admission_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    prescription_id = serializers.UUIDField(read_only=True)
    prescription_number = serializers.CharField(
        source="prescription.prescription_number", read_only=True
    )
    prescription_item_id = serializers.UUIDField(read_only=True)
    medicine_name = serializers.CharField(
        source="prescription_item.medicine_name_snapshot", read_only=True
    )
    administered_by_name = serializers.SerializerMethodField()
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = MedicationAdministrationRecord
        fields = [
            "id",
            "mar_number",
            "admission_id",
            "patient_id",
            "encounter_id",
            "department_id",
            "prescription_id",
            "prescription_number",
            "prescription_item_id",
            "medicine_name",
            "care_setting",
            "dose_slot_key",
            "scheduled_for",
            "administration_status",
            "administered_dose",
            "dose_unit",
            "route",
            "batch_number",
            "allergy_checked",
            "exception_reason",
            "escalation_required",
            "escalation_note",
            "administered_by_name",
            "administered_at",
            "recorded_by_name",
            "version",
            "created_at",
        ]

    def get_administered_by_name(self, obj: MedicationAdministrationRecord) -> str | None:
        return _display_user_name(obj.administered_by) if obj.administered_by_id else None

    def get_recorded_by_name(self, obj: MedicationAdministrationRecord) -> str:
        return _display_user_name(obj.recorded_by)


class MarScheduleCreateSerializer(serializers.Serializer):
    admission_id = serializers.UUIDField()
    prescription_id = serializers.UUIDField()
    prescription_item_id = serializers.UUIDField()
    dose_slot_key = serializers.CharField(
        max_length=60, allow_blank=False, trim_whitespace=True
    )
    scheduled_for = serializers.DateTimeField()
    care_setting = serializers.ChoiceField(
        choices=CareSetting.choices,
        default=CareSetting.WARD,
        validators=[_validate_inpatient_setting],
    )


class MarAdministerSerializer(serializers.Serializer):
    administered_dose = serializers.DecimalField(
        max_digits=10, decimal_places=3, min_value=Decimal("0.001"), required=False
    )
    dose_unit = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    route = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    batch_number = serializers.CharField(
        max_length=60, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    witnessed_by_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    allergy_checked = serializers.BooleanField(default=True)


class MarExceptionSerializer(serializers.Serializer):
    administration_status = serializers.ChoiceField(
        choices=(
            MarAdministrationStatus.MISSED,
            MarAdministrationStatus.REFUSED,
            MarAdministrationStatus.HELD,
        )
    )
    exception_reason = serializers.CharField(
        max_length=2000, allow_blank=False, trim_whitespace=True
    )
    escalation_required = serializers.BooleanField(required=False, default=False)
    escalation_note = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class IntakeOutputRecordSerializer(serializers.ModelSerializer):
    admission_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = IntakeOutputRecord
        fields = [
            "id",
            "record_number",
            "admission_id",
            "patient_id",
            "care_setting",
            "entry_type",
            "category",
            "route_or_site",
            "volume_ml",
            "recorded_at",
            "notes",
            "recorded_by_name",
            "created_at",
        ]

    def get_recorded_by_name(self, obj: IntakeOutputRecord) -> str:
        return _display_user_name(obj.recorded_by)


class IntakeOutputCreateSerializer(serializers.Serializer):
    admission_id = serializers.UUIDField()
    care_setting = serializers.ChoiceField(
        choices=CareSetting.choices,
        default=CareSetting.WARD,
        validators=[_validate_inpatient_setting],
    )
    entry_type = serializers.ChoiceField(choices=IoEntryType.choices)
    category = serializers.ChoiceField(choices=IoCategory.choices)
    route_or_site = serializers.CharField(
        max_length=80, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    volume_ml = serializers.DecimalField(
        max_digits=9, decimal_places=2, min_value=Decimal("0.01")
    )
    recorded_at = serializers.DateTimeField(required=False, allow_null=True, default=None)
    notes = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class ShiftHandoverSerializer(serializers.ModelSerializer):
    department_id = serializers.UUIDField(read_only=True)
    ward_id = serializers.UUIDField(read_only=True, allow_null=True)
    admission_id = serializers.UUIDField(read_only=True, allow_null=True)
    outgoing_nurse_name = serializers.SerializerMethodField()
    incoming_nurse_name = serializers.SerializerMethodField()
    senior_reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ShiftHandover
        fields = [
            "id",
            "handover_number",
            "department_id",
            "ward_id",
            "admission_id",
            "care_setting",
            "shift_code",
            "shift_date",
            "hr_shift_reference",
            "outgoing_nurse_name",
            "incoming_nurse_name",
            "pending_tasks_snapshot",
            "clinical_alerts",
            "summary_notes",
            "status",
            "submitted_at",
            "acknowledged_at",
            "senior_reviewed_by_name",
            "senior_reviewed_at",
            "senior_review_note",
            "created_at",
        ]

    def get_outgoing_nurse_name(self, obj: ShiftHandover) -> str:
        return _display_user_name(obj.outgoing_nurse)

    def get_incoming_nurse_name(self, obj: ShiftHandover) -> str | None:
        return _display_user_name(obj.incoming_nurse) if obj.incoming_nurse_id else None

    def get_senior_reviewed_by_name(self, obj: ShiftHandover) -> str | None:
        return _display_user_name(obj.senior_reviewed_by) if obj.senior_reviewed_by_id else None


class ShiftHandoverCreateSerializer(serializers.Serializer):
    department_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    ward_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    admission_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    care_setting = serializers.ChoiceField(
        choices=CareSetting.choices,
        default=CareSetting.WARD,
        validators=[_validate_inpatient_setting],
    )
    shift_code = serializers.ChoiceField(choices=ShiftCode.choices)
    shift_date = serializers.DateField()
    hr_shift_reference = serializers.CharField(
        max_length=80, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    summary_notes = serializers.CharField(
        max_length=4000, allow_blank=False, trim_whitespace=True
    )
    require_senior_signoff = serializers.BooleanField(required=False, default=False)


class ShiftHandoverAcknowledgeSerializer(serializers.Serializer):
    acknowledgement_note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default="", trim_whitespace=True
    )


class SeniorNursingApprovalSerializer(serializers.ModelSerializer):
    department_id = serializers.UUIDField(read_only=True)
    admission_id = serializers.UUIDField(read_only=True, allow_null=True)
    patient_id = serializers.UUIDField(read_only=True)
    requested_by_name = serializers.SerializerMethodField()
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = SeniorNursingApproval
        fields = [
            "id",
            "approval_number",
            "department_id",
            "admission_id",
            "patient_id",
            "request_type",
            "target_resource_type",
            "target_resource_id",
            "clinical_justification",
            "escalation_level",
            "status",
            "requested_by_name",
            "requested_at",
            "reviewed_by_name",
            "reviewed_at",
            "review_decision_note",
            "created_at",
        ]

    def get_requested_by_name(self, obj: SeniorNursingApproval) -> str:
        return _display_user_name(obj.requested_by)

    def get_reviewed_by_name(self, obj: SeniorNursingApproval) -> str | None:
        return _display_user_name(obj.reviewed_by) if obj.reviewed_by_id else None


class SeniorApprovalCreateSerializer(serializers.Serializer):
    admission_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    patient_id = serializers.UUIDField()
    request_type = serializers.ChoiceField(choices=SeniorApprovalRequestType.choices)
    target_resource_type = serializers.CharField(max_length=60, allow_blank=False, trim_whitespace=True)
    target_resource_id = serializers.UUIDField()
    clinical_justification = serializers.CharField(
        max_length=4000, allow_blank=False, trim_whitespace=True
    )
    escalation_level = serializers.ChoiceField(
        choices=EscalationLevel.choices, default=EscalationLevel.URGENT
    )


class SeniorApprovalDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=("approve", "reject"))
    review_decision_note = serializers.CharField(
        max_length=2000, allow_blank=False, trim_whitespace=True
    )
