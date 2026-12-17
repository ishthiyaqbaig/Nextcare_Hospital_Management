from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.ipd.models import DischargeType

from .models import (
    IcuAcuityLevel,
    IcuAdmissionSource,
    IcuClinicalNote,
    IcuDeviceEntryMode,
    IcuDeviceMonitoringRecord,
    IcuDeviceType,
    IcuEscalationEvent,
    IcuEscalationSeverity,
    IcuFlowsheetEntry,
    IcuNoteType,
    IcuStay,
    IcuStayStatus,
    OxygenDeliveryMode,
)


class IcuAdmitSerializer(serializers.Serializer):
    admission_id = serializers.UUIDField(required=False, allow_null=True)
    er_visit_id = serializers.UUIDField(required=False, allow_null=True)
    patient_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    bed_id = serializers.UUIDField(required=False, allow_null=True)
    attending_intensivist_id = serializers.UUIDField(required=False, allow_null=True)
    source_type = serializers.ChoiceField(
        choices=IcuAdmissionSource.choices,
        default=IcuAdmissionSource.IPD_TRANSFER,
    )
    acuity_level = serializers.ChoiceField(
        choices=IcuAcuityLevel.choices,
        default=IcuAcuityLevel.LEVEL_3_CRITICAL,
    )
    isolation_required = serializers.BooleanField(default=False)
    ventilator_dependent = serializers.BooleanField(default=False)
    bed_exception_approved = serializers.BooleanField(default=False)
    bed_exception_reason = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=300
    )
    primary_diagnosis = serializers.CharField(required=False, allow_blank=True, max_length=300)
    icu_indication = serializers.CharField()
    apache_sofa_summary = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=200
    )


class IcuStayStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            (IcuStayStatus.ADMITTED, "Admitted in ICU"),
            (IcuStayStatus.STABILIZED, "Stabilized"),
            (IcuStayStatus.STEP_DOWN_PLANNED, "Step-Down Transfer Planned"),
        ],
        required=False,
    )
    acuity_level = serializers.ChoiceField(choices=IcuAcuityLevel.choices, required=False)
    ventilator_dependent = serializers.BooleanField(required=False)
    isolation_required = serializers.BooleanField(required=False)
    apache_sofa_summary = serializers.CharField(
        required=False, allow_blank=True, max_length=200
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class IcuFlowsheetCreateSerializer(serializers.Serializer):
    recorded_at = serializers.DateTimeField(required=False)
    shift_label = serializers.CharField(required=False, allow_blank=True, default="", max_length=40)
    temperature_c = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True
    )
    heart_rate_bpm = serializers.IntegerField(min_value=20, max_value=300, required=False, allow_null=True)
    respiratory_rate = serializers.IntegerField(min_value=4, max_value=80, required=False, allow_null=True)
    systolic_bp_mmhg = serializers.IntegerField(min_value=30, max_value=300, required=False, allow_null=True)
    diastolic_bp_mmhg = serializers.IntegerField(min_value=10, max_value=250, required=False, allow_null=True)
    mean_arterial_pressure = serializers.IntegerField(
        min_value=20, max_value=250, required=False, allow_null=True
    )
    spo2_percent = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False, allow_null=True
    )
    cvp_cmh2o = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True
    )
    gcs_eye = serializers.IntegerField(min_value=1, max_value=4, required=False, allow_null=True)
    gcs_verbal = serializers.IntegerField(min_value=1, max_value=5, required=False, allow_null=True)
    gcs_motor = serializers.IntegerField(min_value=1, max_value=6, required=False, allow_null=True)
    gcs_total = serializers.IntegerField(min_value=3, max_value=15, required=False, allow_null=True)
    rass_score = serializers.IntegerField(min_value=-5, max_value=4, required=False, allow_null=True)
    pain_score = serializers.IntegerField(min_value=0, max_value=10, required=False, allow_null=True)
    pupil_reactivity = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=80
    )
    oxygen_delivery_mode = serializers.ChoiceField(
        choices=OxygenDeliveryMode.choices, default=OxygenDeliveryMode.ROOM_AIR
    )
    fio2_percent = serializers.IntegerField(min_value=21, max_value=100, required=False, allow_null=True)
    peep_cmh2o = serializers.DecimalField(
        max_digits=4, decimal_places=1, min_value=0, required=False, allow_null=True
    )
    tidal_volume_ml = serializers.IntegerField(min_value=50, max_value=2000, required=False, allow_null=True)
    ventilator_mode = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=60
    )
    hourly_urine_output_ml = serializers.DecimalField(
        max_digits=7, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    blood_glucose_mg_dl = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    lactate_mmol_l = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    vasopressor_support_summary = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=250
    )
    nursing_observations = serializers.CharField(required=False, allow_blank=True, default="")
    clinical_alert_raised = serializers.BooleanField(default=False)
    sync_to_nursing = serializers.BooleanField(default=True)


class IcuDeviceReadingCreateSerializer(serializers.Serializer):
    flowsheet_entry_id = serializers.UUIDField(required=False, allow_null=True)
    device_type = serializers.ChoiceField(
        choices=IcuDeviceType.choices, default=IcuDeviceType.VENTILATOR
    )
    device_identifier = serializers.CharField(max_length=80)
    device_vendor = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=80
    )
    entry_mode = serializers.ChoiceField(
        choices=IcuDeviceEntryMode.choices,
        default=IcuDeviceEntryMode.MANUAL_APPROVED_FIELDS,
    )
    recorded_at = serializers.DateTimeField(required=False)
    ventilator_mode = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=60
    )
    fio2_percent = serializers.IntegerField(min_value=21, max_value=100, required=False, allow_null=True)
    peep_cmh2o = serializers.DecimalField(
        max_digits=4, decimal_places=1, min_value=0, required=False, allow_null=True
    )
    tidal_volume_ml = serializers.IntegerField(min_value=50, max_value=2000, required=False, allow_null=True)
    respiratory_rate_set = serializers.IntegerField(
        min_value=4, max_value=80, required=False, allow_null=True
    )
    minute_ventilation_l_min = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    peak_airway_pressure_cmh2o = serializers.DecimalField(
        max_digits=5, decimal_places=1, min_value=0, required=False, allow_null=True
    )
    parameters = serializers.DictField(required=False, default=dict)
    alarm_state = serializers.CharField(required=False, allow_blank=True, default="", max_length=80)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class IcuNoteCreateSerializer(serializers.Serializer):
    note_type = serializers.ChoiceField(choices=IcuNoteType.choices, default=IcuNoteType.ICU_ROUNDS)
    recorded_at = serializers.DateTimeField(required=False)
    clinical_summary = serializers.CharField()
    assessment = serializers.CharField()
    care_plan_notes = serializers.CharField(required=False, allow_blank=True, default="")
    handoff_instructions = serializers.CharField(required=False, allow_blank=True, default="")


class IcuEscalationCreateSerializer(serializers.Serializer):
    flowsheet_entry_id = serializers.UUIDField(required=False, allow_null=True)
    severity = serializers.ChoiceField(
        choices=IcuEscalationSeverity.choices, default=IcuEscalationSeverity.URGENT
    )
    reason = serializers.CharField()


class IcuEscalationAcknowledgeSerializer(serializers.Serializer):
    acknowledgement_note = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=300
    )


class IcuEscalationResolveSerializer(serializers.Serializer):
    resolution_note = serializers.CharField()


class IcuTransferSerializer(serializers.Serializer):
    transfer_mode = serializers.ChoiceField(
        choices=[
            ("icu_bed_transfer", "Within-ICU Bed Transfer"),
            ("step_down_ward", "Step-Down Transfer to General / IPD Ward"),
        ]
    )
    to_bed_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=300)
    isolation_precaution = serializers.BooleanField(required=False, allow_null=True)
    handoff_summary = serializers.CharField(required=False, allow_blank=True, default="")


class IcuDischargeSerializer(serializers.Serializer):
    outcome_status = serializers.ChoiceField(
        choices=[
            (IcuStayStatus.DISCHARGED, "Discharged"),
            (IcuStayStatus.REFERRED_OUT, "Referred Out"),
            (IcuStayStatus.LAMA, "LAMA"),
            (IcuStayStatus.EXPIRED, "Expired"),
        ],
        default=IcuStayStatus.DISCHARGED,
    )
    discharge_type = serializers.ChoiceField(
        choices=DischargeType.choices, default=DischargeType.ROUTINE
    )
    final_diagnosis = serializers.CharField(max_length=300)
    hospital_course = serializers.CharField()
    procedures_performed = serializers.CharField(required=False, allow_blank=True, default="")
    discharge_medications_note = serializers.CharField(required=False, allow_blank=True, default="")
    follow_up_instructions = serializers.CharField(required=False, allow_blank=True, default="")
    follow_up_date = serializers.DateField(required=False, allow_null=True)
    condition_at_discharge = serializers.CharField(
        required=False, allow_blank=True, default="Stabilized / Discharged", max_length=120
    )
    outcome_notes = serializers.CharField(required=False, allow_blank=True, default="")


class IcuFlowsheetEntrySerializer(serializers.ModelSerializer):
    recorded_by_username = serializers.CharField(source="recorded_by.username", read_only=True)
    bed_code = serializers.CharField(source="bed.bed_code", read_only=True, allow_null=True)

    class Meta:
        model = IcuFlowsheetEntry
        fields = [
            "id",
            "entry_number",
            "icu_stay",
            "admission",
            "patient",
            "encounter",
            "bed",
            "bed_code",
            "nursing_assessment",
            "recorded_at",
            "shift_label",
            "temperature_c",
            "heart_rate_bpm",
            "respiratory_rate",
            "systolic_bp_mmhg",
            "diastolic_bp_mmhg",
            "mean_arterial_pressure",
            "spo2_percent",
            "cvp_cmh2o",
            "gcs_eye",
            "gcs_verbal",
            "gcs_motor",
            "gcs_total",
            "rass_score",
            "pain_score",
            "pupil_reactivity",
            "oxygen_delivery_mode",
            "fio2_percent",
            "peep_cmh2o",
            "tidal_volume_ml",
            "ventilator_mode",
            "hourly_urine_output_ml",
            "blood_glucose_mg_dl",
            "lactate_mmol_l",
            "vasopressor_support_summary",
            "nursing_observations",
            "clinical_alert_raised",
            "recorded_by",
            "recorded_by_username",
            "created_at",
        ]


class IcuDeviceMonitoringRecordSerializer(serializers.ModelSerializer):
    recorded_by_username = serializers.CharField(source="recorded_by.username", read_only=True)

    class Meta:
        model = IcuDeviceMonitoringRecord
        fields = [
            "id",
            "reading_number",
            "icu_stay",
            "flowsheet_entry",
            "device_type",
            "device_identifier",
            "device_vendor",
            "entry_mode",
            "vendor_spec_config_key",
            "recorded_at",
            "ventilator_mode",
            "fio2_percent",
            "peep_cmh2o",
            "tidal_volume_ml",
            "respiratory_rate_set",
            "minute_ventilation_l_min",
            "peak_airway_pressure_cmh2o",
            "parameters",
            "alarm_state",
            "notes",
            "recorded_by",
            "recorded_by_username",
            "created_at",
        ]


class IcuClinicalNoteSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = IcuClinicalNote
        fields = [
            "id",
            "note_number",
            "icu_stay",
            "admission",
            "patient",
            "encounter",
            "note_type",
            "recorded_at",
            "clinical_summary",
            "assessment",
            "care_plan_notes",
            "handoff_instructions",
            "ipd_progress_note",
            "emr_clinical_note",
            "author",
            "author_username",
            "author_role_code",
            "created_at",
        ]


class IcuEscalationEventSerializer(serializers.ModelSerializer):
    raised_by_username = serializers.CharField(source="raised_by.username", read_only=True)
    acknowledged_by_username = serializers.CharField(
        source="acknowledged_by.username", read_only=True, allow_null=True
    )
    resolved_by_username = serializers.CharField(
        source="resolved_by.username", read_only=True, allow_null=True
    )

    class Meta:
        model = IcuEscalationEvent
        fields = [
            "id",
            "escalation_number",
            "icu_stay",
            "admission",
            "patient",
            "flowsheet_entry",
            "trigger_source",
            "severity",
            "status",
            "reason",
            "triggered_rules",
            "policy_config_key",
            "raised_by",
            "raised_by_username",
            "raised_at",
            "acknowledged_by",
            "acknowledged_by_username",
            "acknowledged_at",
            "acknowledgement_note",
            "resolved_by",
            "resolved_by_username",
            "resolved_at",
            "resolution_note",
            "created_at",
        ]


class IcuStaySerializer(serializers.ModelSerializer):
    admission_number = serializers.CharField(source="admission.admission_number", read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    current_bed_code = serializers.CharField(
        source="current_bed.bed_code", read_only=True, allow_null=True
    )
    ward_name = serializers.CharField(
        source="current_bed.ward.name", read_only=True, allow_null=True
    )
    intensivist_name = serializers.SerializerMethodField()
    open_escalation_count = serializers.SerializerMethodField()
    latest_flowsheet = serializers.SerializerMethodField()

    class Meta:
        model = IcuStay
        fields = [
            "id",
            "stay_number",
            "hospital",
            "admission",
            "admission_number",
            "patient",
            "patient_uhid",
            "patient_name",
            "encounter",
            "department",
            "department_code",
            "department_name",
            "current_bed",
            "current_bed_code",
            "ward_name",
            "active_bed_allocation",
            "attending_intensivist",
            "intensivist_name",
            "admitting_doctor",
            "source_type",
            "acuity_level",
            "status",
            "isolation_required",
            "ventilator_dependent",
            "bed_exception_approved",
            "bed_exception_reason",
            "primary_diagnosis",
            "icu_indication",
            "apache_sofa_summary",
            "admitted_at",
            "stabilized_at",
            "step_down_planned_at",
            "discharged_at",
            "outcome_notes",
            "step_down_bed",
            "open_escalation_count",
            "latest_flowsheet",
            "version",
            "created_at",
            "updated_at",
        ]

    @extend_schema_field(str)
    def get_patient_name(self, obj: IcuStay) -> str:
        return obj.patient.full_name

    @extend_schema_field(str)
    def get_intensivist_name(self, obj: IcuStay) -> str:
        u = obj.attending_intensivist.user
        return f"{u.first_name} {u.last_name}".strip() or u.username

    @extend_schema_field(int)
    def get_open_escalation_count(self, obj: IcuStay) -> int:
        return obj.escalations.filter(status__in=["open", "acknowledged"]).count()

    @extend_schema_field(IcuFlowsheetEntrySerializer(allow_null=True))
    def get_latest_flowsheet(self, obj: IcuStay):
        entry = obj.flowsheet_entries.order_by("-recorded_at", "-created_at").first()
        return IcuFlowsheetEntrySerializer(entry).data if entry else None


class IcuStayDetailSerializer(IcuStaySerializer):
    escalations = IcuEscalationEventSerializer(many=True, read_only=True)
    clinical_notes = IcuClinicalNoteSerializer(many=True, read_only=True)
    device_readings = IcuDeviceMonitoringRecordSerializer(many=True, read_only=True)

    class Meta(IcuStaySerializer.Meta):
        fields = [
            *IcuStaySerializer.Meta.fields,
            "escalations",
            "clinical_notes",
            "device_readings",
        ]
