from decimal import Decimal

from rest_framework import serializers

from apps.patients.models import PreferredLanguage, SexAtRegistration
from apps.prescriptions.models import MedicineDosageForm, PrescriptionDurationUnit

from .models import (
    EmergencyBillingException,
    EmergencyClinicalAssessment,
    EmergencyReconciliationRecord,
    EmergencyStatOrder,
    EmergencyTriage,
    EmergencyVisit,
    ErArrivalMode,
    ErBillingExceptionType,
    ErDispositionType,
    ErReconciliationMode,
    ErStatOrderType,
    ErTriageCategory,
)


def _display_user_name(user) -> str:
    if user is None:
        return ""
    full = f"{user.first_name or ''} {user.last_name or ''}".strip()
    return full or user.username


class TemporaryErPatientInputSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    approximate_age = serializers.IntegerField(
        min_value=0, max_value=130, required=False, allow_null=True, default=None
    )
    sex = serializers.ChoiceField(
        choices=SexAtRegistration.choices, default=SexAtRegistration.UNSPECIFIED
    )
    preferred_language = serializers.ChoiceField(
        choices=PreferredLanguage.choices, default=PreferredLanguage.EN
    )
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    unknown_patient_descriptor = serializers.CharField(
        max_length=240, required=False, allow_blank=True, default=""
    )

    def validate(self, attrs):
        first = (attrs.get("first_name") or "").strip()
        desc = (attrs.get("unknown_patient_descriptor") or "").strip()
        if not first and not desc:
            raise serializers.ValidationError(
                {
                    "unknown_patient_descriptor": (
                        "Provide either a tentative name or unknown_patient_descriptor for temporary ER registration."
                    )
                }
            )
        return attrs


class EmergencyTriageCreateSerializer(serializers.Serializer):
    triage_category = serializers.ChoiceField(choices=ErTriageCategory.choices)
    priority_score = serializers.IntegerField(
        min_value=1, max_value=5, required=False, allow_null=True, default=None
    )
    is_retriage = serializers.BooleanField(default=False)

    temperature_c = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("25.00"),
        max_value=Decimal("46.00"),
    )
    pulse_bpm = serializers.IntegerField(min_value=10, max_value=300, required=False, allow_null=True)
    respiratory_rate = serializers.IntegerField(min_value=1, max_value=80, required=False, allow_null=True)
    systolic_bp_mmhg = serializers.IntegerField(min_value=30, max_value=300, required=False, allow_null=True)
    diastolic_bp_mmhg = serializers.IntegerField(min_value=20, max_value=220, required=False, allow_null=True)
    spo2_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
    )
    gcs_score = serializers.IntegerField(min_value=3, max_value=15, required=False, allow_null=True)
    pain_score = serializers.IntegerField(min_value=0, max_value=10, required=False, allow_null=True)
    blood_glucose_mg_dl = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("10.00"),
        max_value=Decimal("2000.00"),
    )

    airway_status = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    breathing_status = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    circulation_status = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    presenting_complaints = serializers.CharField(required=False, allow_blank=True, default="")
    clinical_notes = serializers.CharField(required=False, allow_blank=True, default="")
    escalation_flag = serializers.BooleanField(default=False)
    escalation_reason = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        sys_bp = attrs.get("systolic_bp_mmhg")
        dia_bp = attrs.get("diastolic_bp_mmhg")
        if sys_bp is not None and dia_bp is not None and sys_bp <= dia_bp:
            raise serializers.ValidationError(
                {"systolic_bp_mmhg": "Systolic BP must be greater than diastolic BP."}
            )
        if attrs.get("escalation_flag") and not (attrs.get("escalation_reason") or "").strip():
            raise serializers.ValidationError(
                {"escalation_reason": "escalation_reason is required when escalation_flag is true."}
            )
        return attrs


class EmergencyVisitRegisterSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    temporary_patient = TemporaryErPatientInputSerializer(required=False, allow_null=True, default=None)
    department_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    attending_doctor_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    arrival_mode = serializers.ChoiceField(choices=ErArrivalMode.choices, default=ErArrivalMode.WALK_IN)
    chief_complaint = serializers.CharField(max_length=300, allow_blank=False, trim_whitespace=True)
    brought_by_name = serializers.CharField(max_length=160, required=False, allow_blank=True, default="")
    brought_by_contact = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    is_mlc = serializers.BooleanField(default=False)
    mlc_reference = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    initial_triage = EmergencyTriageCreateSerializer(required=False, allow_null=True, default=None)
    billing_exception_reason = serializers.CharField(
        required=False, allow_blank=True, default=""
    )
    billing_exception_type = serializers.ChoiceField(
        choices=ErBillingExceptionType.choices,
        default=ErBillingExceptionType.DEFERRED_EMERGENCY_CARE,
    )

    def validate(self, attrs):
        pat_id = attrs.get("patient_id")
        temp_pat = attrs.get("temporary_patient")
        if (pat_id is None and temp_pat is None) or (pat_id is not None and temp_pat is not None):
            raise serializers.ValidationError(
                "Provide exactly one of patient_id or temporary_patient."
            )
        if attrs.get("is_mlc") and not (attrs.get("mlc_reference") or "").strip():
            raise serializers.ValidationError(
                {"mlc_reference": "mlc_reference is required when is_mlc is true."}
            )
        return attrs


class EmergencyTriageSerializer(serializers.ModelSerializer):
    emergency_visit_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    nursing_assessment_id = serializers.UUIDField(read_only=True, allow_null=True)
    triaged_by_id = serializers.UUIDField(read_only=True)
    triaged_by_name = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyTriage
        fields = [
            "id",
            "triage_number",
            "emergency_visit_id",
            "patient_id",
            "encounter_id",
            "department_id",
            "triage_category",
            "priority_score",
            "is_retriage",
            "policy_source",
            "temperature_c",
            "pulse_bpm",
            "respiratory_rate",
            "systolic_bp_mmhg",
            "diastolic_bp_mmhg",
            "spo2_percent",
            "gcs_score",
            "pain_score",
            "blood_glucose_mg_dl",
            "airway_status",
            "breathing_status",
            "circulation_status",
            "presenting_complaints",
            "clinical_notes",
            "escalation_flag",
            "escalation_reason",
            "nursing_assessment_id",
            "triaged_by_id",
            "triaged_by_name",
            "triaged_at",
        ]

    def get_triaged_by_name(self, obj: EmergencyTriage) -> str:
        return _display_user_name(obj.triaged_by)


class EmergencyClinicalAssessmentCreateSerializer(serializers.Serializer):
    assessment_summary = serializers.CharField(allow_blank=False, trim_whitespace=True)
    primary_survey_notes = serializers.CharField(required=False, allow_blank=True, default="")
    treatment_given = serializers.CharField(required=False, allow_blank=True, default="")
    provisional_diagnosis_text = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )
    escalation_required = serializers.BooleanField(default=False)
    escalation_note = serializers.CharField(required=False, allow_blank=True, default="")
    sync_to_emr = serializers.BooleanField(default=True)


class EmergencyClinicalAssessmentSerializer(serializers.ModelSerializer):
    emergency_visit_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    clinician_id = serializers.UUIDField(read_only=True, allow_null=True)
    recorded_by_id = serializers.UUIDField(read_only=True)
    clinical_note_id = serializers.UUIDField(read_only=True, allow_null=True)
    clinical_diagnosis_id = serializers.UUIDField(read_only=True, allow_null=True)
    recorded_by_name = serializers.SerializerMethodField()
    clinician_name = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyClinicalAssessment
        fields = [
            "id",
            "emergency_visit_id",
            "patient_id",
            "encounter_id",
            "department_id",
            "clinician_id",
            "clinician_name",
            "recorded_by_id",
            "recorded_by_name",
            "assessment_summary",
            "primary_survey_notes",
            "treatment_given",
            "provisional_diagnosis_text",
            "escalation_required",
            "escalation_note",
            "clinical_note_id",
            "clinical_diagnosis_id",
            "recorded_at",
        ]

    def get_recorded_by_name(self, obj: EmergencyClinicalAssessment) -> str:
        return _display_user_name(obj.recorded_by)

    def get_clinician_name(self, obj: EmergencyClinicalAssessment) -> str | None:
        return obj.clinician.display_name if obj.clinician_id else None


class EmergencyObservationBedAssignSerializer(serializers.Serializer):
    bed_id = serializers.UUIDField()
    isolation_precaution = serializers.BooleanField(default=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class EmergencyBillingExceptionCreateSerializer(serializers.Serializer):
    exception_type = serializers.ChoiceField(
        choices=ErBillingExceptionType.choices,
        default=ErBillingExceptionType.DEFERRED_EMERGENCY_CARE,
    )
    clinical_urgency_reason = serializers.CharField(allow_blank=False, trim_whitespace=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class EmergencyBillingExceptionSerializer(serializers.ModelSerializer):
    emergency_visit_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True)
    approved_by_id = serializers.UUIDField(read_only=True)
    settled_by_id = serializers.UUIDField(read_only=True, allow_null=True)
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyBillingException
        fields = [
            "id",
            "exception_number",
            "emergency_visit_id",
            "patient_id",
            "encounter_id",
            "exception_type",
            "status",
            "clinical_urgency_reason",
            "notes",
            "charge_amount_deferred",
            "approved_by_id",
            "approved_by_name",
            "approved_at",
            "settled_by_id",
            "settled_at",
        ]

    def get_approved_by_name(self, obj: EmergencyBillingException) -> str:
        return _display_user_name(obj.approved_by)


class EmergencyStatMedItemSerializer(serializers.Serializer):
    medicine_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    non_formulary_medicine_name = serializers.CharField(
        max_length=180, required=False, allow_blank=True, default=""
    )
    non_formulary_brand_name = serializers.CharField(
        max_length=180, required=False, allow_blank=True, default=""
    )
    non_formulary_reason = serializers.CharField(required=False, allow_blank=True, default="")
    strength = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    dosage_form = serializers.ChoiceField(
        choices=MedicineDosageForm.choices, default=MedicineDosageForm.INJECTION
    )
    dose = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=Decimal("0.001"))
    dose_unit = serializers.CharField(max_length=30, allow_blank=False, trim_whitespace=True)
    route = serializers.CharField(max_length=40, allow_blank=False, trim_whitespace=True)
    frequency = serializers.CharField(max_length=60, allow_blank=False, trim_whitespace=True)
    duration = serializers.IntegerField(min_value=1, max_value=365, default=1)
    duration_unit = serializers.ChoiceField(
        choices=PrescriptionDurationUnit.choices, default=PrescriptionDurationUnit.DAYS
    )
    quantity = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        default=Decimal("1.00"),
    )
    instructions = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs.get("medicine_id") is None and not (
            attrs.get("non_formulary_medicine_name") or ""
        ).strip():
            raise serializers.ValidationError(
                "Provide medicine_id or non_formulary_medicine_name for STAT medication."
            )
        if attrs.get("medicine_id") is None:
            if not (attrs.get("non_formulary_reason") or "").strip():
                raise serializers.ValidationError(
                    {"non_formulary_reason": "non_formulary_reason is required for non-formulary drugs."}
                )
            if not (attrs.get("strength") or "").strip():
                raise serializers.ValidationError(
                    {"strength": "strength is required for non-formulary STAT medications."}
                )
        return attrs


class EmergencyStatOrderCreateSerializer(serializers.Serializer):
    non_formulary_reviewed = serializers.BooleanField(required=False, default=False)
    order_type = serializers.ChoiceField(choices=ErStatOrderType.choices)
    clinical_indication = serializers.CharField(allow_blank=False, trim_whitespace=True)
    instructions = serializers.CharField(required=False, allow_blank=True, default="")
    service_code = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")

    billing_exception_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    billing_exception_reason = serializers.CharField(required=False, allow_blank=True, default="")
    billing_exception_type = serializers.ChoiceField(
        choices=ErBillingExceptionType.choices,
        default=ErBillingExceptionType.DEFERRED_EMERGENCY_CARE,
    )

    # Lab STAT payload
    lab_department_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    test_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=list
    )
    package_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=list
    )

    # Radiology STAT payload
    radiology_department_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    procedure_id = serializers.UUIDField(required=False, allow_null=True, default=None)

    # Medication STAT payload
    items = EmergencyStatMedItemSerializer(many=True, required=False, default=list)

    def validate(self, attrs):
        otype = attrs["order_type"]
        if otype == ErStatOrderType.LABORATORY:
            if not attrs.get("lab_department_id") or (
                not attrs.get("test_ids") and not attrs.get("package_ids")
            ):
                raise serializers.ValidationError(
                    "STAT laboratory orders require lab_department_id and test_ids or package_ids."
                )
        elif otype == ErStatOrderType.RADIOLOGY:
            if not attrs.get("radiology_department_id") or not attrs.get("procedure_id"):
                raise serializers.ValidationError(
                    "STAT radiology orders require radiology_department_id and procedure_id."
                )
        elif otype == ErStatOrderType.MEDICATION and not attrs.get("items"):
            raise serializers.ValidationError(
                "STAT medication orders require at least one items entry."
            )
        return attrs


class EmergencyStatOrderCancelSerializer(serializers.Serializer):
    cancellation_reason = serializers.CharField(allow_blank=False, trim_whitespace=True)


class EmergencyStatOrderSerializer(serializers.ModelSerializer):
    emergency_visit_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True)
    billing_exception_id = serializers.UUIDField(read_only=True, allow_null=True)
    lab_order_id = serializers.UUIDField(read_only=True, allow_null=True)
    imaging_order_id = serializers.UUIDField(read_only=True, allow_null=True)
    prescription_id = serializers.UUIDField(read_only=True, allow_null=True)
    ordered_by_id = serializers.UUIDField(read_only=True)
    cancelled_by_id = serializers.UUIDField(read_only=True, allow_null=True)
    ordered_by_name = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyStatOrder
        fields = [
            "id",
            "stat_order_number",
            "emergency_visit_id",
            "patient_id",
            "encounter_id",
            "department_id",
            "order_type",
            "status",
            "priority",
            "clinical_indication",
            "instructions",
            "service_code",
            "billing_exception_id",
            "billing_bypass_applied",
            "billing_charge_status",
            "lab_order_id",
            "imaging_order_id",
            "prescription_id",
            "ordered_by_id",
            "ordered_by_name",
            "ordered_at",
            "cancelled_by_id",
            "cancelled_at",
            "cancellation_reason",
            "version",
        ]

    def get_ordered_by_name(self, obj: EmergencyStatOrder) -> str:
        return _display_user_name(obj.ordered_by)


class EmergencyReconcileRequestSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=ErReconciliationMode.choices)
    verification_method = serializers.CharField(max_length=80, allow_blank=False, trim_whitespace=True)
    verification_evidence = serializers.CharField(allow_blank=False, trim_whitespace=True)

    # For merge_into_existing
    target_patient_id = serializers.UUIDField(required=False, allow_null=True, default=None)

    # For promote_new_permanent
    first_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    date_of_birth = serializers.DateField(required=False, allow_null=True, default=None)
    approximate_age = serializers.IntegerField(
        min_value=0, max_value=130, required=False, allow_null=True, default=None
    )
    sex = serializers.ChoiceField(
        choices=SexAtRegistration.choices, required=False, allow_null=True, default=None
    )
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["mode"] == ErReconciliationMode.MERGE_INTO_EXISTING:
            if not attrs.get("target_patient_id"):
                raise serializers.ValidationError(
                    {"target_patient_id": "target_patient_id is required when mode is merge_into_existing."}
                )
        else:
            if not (attrs.get("first_name") or "").strip():
                raise serializers.ValidationError(
                    {"first_name": "first_name is required to promote to permanent Patient."}
                )
            if attrs.get("date_of_birth") is None and attrs.get("approximate_age") is None:
                raise serializers.ValidationError(
                    {"date_of_birth": "Provide date_of_birth or approximate_age for permanent Patient."}
                )
        return attrs


class EmergencyReconciliationDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=("approve", "reject"))
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["decision"] == "reject" and not (attrs.get("notes") or "").strip():
            raise serializers.ValidationError(
                {"notes": "notes rejection reason is required when rejecting reconciliation."}
            )
        return attrs


class EmergencyReconciliationRecordSerializer(serializers.ModelSerializer):
    emergency_visit_id = serializers.UUIDField(read_only=True)
    temporary_patient_id = serializers.UUIDField(read_only=True)
    target_patient_id = serializers.UUIDField(read_only=True)
    identity_merge_id = serializers.UUIDField(read_only=True, allow_null=True)
    requested_by_id = serializers.UUIDField(read_only=True)
    approved_by_id = serializers.UUIDField(read_only=True, allow_null=True)
    requested_by_name = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyReconciliationRecord
        fields = [
            "id",
            "reconciliation_number",
            "emergency_visit_id",
            "temporary_patient_id",
            "target_patient_id",
            "mode",
            "status",
            "identity_merge_id",
            "verification_method",
            "verification_evidence",
            "requested_by_id",
            "requested_by_name",
            "requested_at",
            "approved_by_id",
            "approved_by_name",
            "approved_at",
            "rejection_reason",
            "repointed_records_summary",
        ]

    def get_requested_by_name(self, obj: EmergencyReconciliationRecord) -> str:
        return _display_user_name(obj.requested_by)

    def get_approved_by_name(self, obj: EmergencyReconciliationRecord) -> str | None:
        return _display_user_name(obj.approved_by) if obj.approved_by_id else None


class EmergencyDispositionSerializer(serializers.Serializer):
    disposition_type = serializers.ChoiceField(choices=ErDispositionType.choices)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    destination = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")

    # IPD Admission fields
    target_department_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    target_doctor_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    admission_category = serializers.CharField(max_length=24, required=False, default="medical")
    bed_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    bed_exception_approved = serializers.BooleanField(default=False)
    bed_exception_reason = serializers.CharField(required=False, allow_blank=True, default="")
    provisional_diagnosis = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )
    clinical_summary = serializers.CharField(required=False, allow_blank=True, default="")
    isolation_required = serializers.BooleanField(default=False)

    def validate(self, attrs):
        dtype = attrs["disposition_type"]
        if dtype == ErDispositionType.REFER_INTERNAL_OPD and not attrs.get("target_department_id"):
            raise serializers.ValidationError(
                {"target_department_id": "target_department_id is required for internal referral."}
            )
        if dtype == ErDispositionType.REFER_EXTERNAL and not (attrs.get("destination") or "").strip():
            raise serializers.ValidationError(
                {"destination": "External facility destination is required for external referral."}
            )
        if dtype == ErDispositionType.ADMIT_IPD and not (
            attrs.get("provisional_diagnosis") or ""
        ).strip():
            raise serializers.ValidationError(
                {"provisional_diagnosis": "provisional_diagnosis is required for IPD admission."}
            )
        return attrs


class EmergencyVisitSerializer(serializers.ModelSerializer):
    department_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    temporary_patient_id = serializers.UUIDField(read_only=True, allow_null=True)
    encounter_id = serializers.UUIDField(read_only=True)
    attending_doctor_id = serializers.UUIDField(read_only=True, allow_null=True)
    triage_nurse_id = serializers.UUIDField(read_only=True, allow_null=True)
    identity_merge_id = serializers.UUIDField(read_only=True, allow_null=True)
    observation_bed_id = serializers.UUIDField(read_only=True, allow_null=True)
    observation_bed_allocation_id = serializers.UUIDField(read_only=True, allow_null=True)
    admitted_admission_id = serializers.UUIDField(read_only=True, allow_null=True)
    opd_referral_id = serializers.UUIDField(read_only=True, allow_null=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    patient_type = serializers.CharField(source="patient.patient_type", read_only=True)
    identity_status = serializers.CharField(source="patient.identity_status", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    encounter_number = serializers.CharField(source="encounter.encounter_number", read_only=True)
    attending_doctor_name = serializers.SerializerMethodField()
    observation_bed_code = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyVisit
        fields = [
            "id",
            "visit_number",
            "department_id",
            "department_code",
            "department_name",
            "patient_id",
            "patient_uhid",
            "patient_name",
            "patient_type",
            "identity_status",
            "temporary_patient_id",
            "encounter_id",
            "encounter_number",
            "attending_doctor_id",
            "attending_doctor_name",
            "triage_nurse_id",
            "is_temporary_identity",
            "reconciliation_status",
            "identity_merge_id",
            "reconciled_at",
            "arrival_mode",
            "arrived_at",
            "chief_complaint",
            "unknown_patient_descriptor",
            "brought_by_name",
            "is_mlc",
            "mlc_reference",
            "current_triage_category",
            "current_priority_score",
            "triage_escalated",
            "triage_completed_at",
            "status",
            "observation_bed_id",
            "observation_bed_code",
            "observation_bed_allocation_id",
            "disposition_type",
            "disposition_notes",
            "disposition_destination",
            "disposition_decided_at",
            "admitted_admission_id",
            "opd_referral_id",
            "version",
            "created_at",
            "updated_at",
        ]

    def get_attending_doctor_name(self, obj: EmergencyVisit) -> str | None:
        return obj.attending_doctor.display_name if obj.attending_doctor_id else None

    def get_observation_bed_code(self, obj: EmergencyVisit) -> str | None:
        return obj.observation_bed.bed_code if obj.observation_bed_id else None


class EmergencyVisitDetailSerializer(EmergencyVisitSerializer):
    triages = EmergencyTriageSerializer(many=True, read_only=True)
    assessments = EmergencyClinicalAssessmentSerializer(many=True, read_only=True)
    billing_exceptions = EmergencyBillingExceptionSerializer(many=True, read_only=True)
    stat_orders = EmergencyStatOrderSerializer(many=True, read_only=True)
    reconciliation_records = EmergencyReconciliationRecordSerializer(many=True, read_only=True)

    class Meta(EmergencyVisitSerializer.Meta):
        fields = EmergencyVisitSerializer.Meta.fields + [
            "triages",
            "assessments",
            "billing_exceptions",
            "stat_orders",
            "reconciliation_records",
        ]
