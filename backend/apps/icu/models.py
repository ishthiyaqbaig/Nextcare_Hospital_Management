from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile
from apps.appointments.models import DoctorProfile
from apps.beds.models import Bed, BedAllocation
from apps.common.models import BaseUUIDModel
from apps.ipd.models import Admission, AdmissionProgressNote
from apps.nursing.models import NursingAssessment
from apps.opd.models import Encounter
from apps.patients.models import Patient


class NonDeletableIcuQuerySet(models.QuerySet):
    """Block physical deletion of FR-ICU clinical, monitoring, and escalation records (POL-11)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-ICU)."
        )


class NonDeletableIcuManager(models.Manager):
    def get_queryset(self):
        return NonDeletableIcuQuerySet(self.model, using=self._db)


class IcuAdmissionSource(models.TextChoices):
    IPD_TRANSFER = "ipd_transfer", "IPD Ward Transfer"
    EMERGENCY_RESUSCITATION = "emergency_resuscitation", "Emergency / Casualty Resuscitation"
    OPD_DIRECT = "opd_direct", "OPD Urgent Critical Admission"
    POST_OPERATIVE = "post_operative", "Post-Operative Critical Monitoring"
    EXTERNAL_REFERRAL = "external_referral", "External Critical Care Referral"


class IcuAcuityLevel(models.TextChoices):
    LEVEL_1_HDU = "level_1_hdu", "Level 1 — High Dependency Unit (HDU)"
    LEVEL_2_STEP_DOWN = "level_2_step_down", "Level 2 — Step-Down / Intermediate"
    LEVEL_3_CRITICAL = "level_3_critical", "Level 3 — Full Intensive Care"


class IcuStayStatus(models.TextChoices):
    ADMITTED = "admitted", "Admitted in ICU"
    STABILIZED = "stabilized", "Stabilized"
    STEP_DOWN_PLANNED = "step_down_planned", "Step-Down Transfer Planned"
    TRANSFERRED_TO_WARD = "transferred_to_ward", "Transferred to Step-Down / IPD Ward"
    DISCHARGED = "discharged", "Discharged from Hospital"
    REFERRED_OUT = "referred_out", "Referred to Higher Center"
    LAMA = "lama", "Left Against Medical Advice (LAMA)"
    EXPIRED = "expired", "Expired"


ACTIVE_ICU_STAY_STATUSES = (
    IcuStayStatus.ADMITTED,
    IcuStayStatus.STABILIZED,
    IcuStayStatus.STEP_DOWN_PLANNED,
)

TERMINAL_ICU_STAY_STATUSES = (
    IcuStayStatus.TRANSFERRED_TO_WARD,
    IcuStayStatus.DISCHARGED,
    IcuStayStatus.REFERRED_OUT,
    IcuStayStatus.LAMA,
    IcuStayStatus.EXPIRED,
)


class OxygenDeliveryMode(models.TextChoices):
    ROOM_AIR = "room_air", "Room Air"
    NASAL_CANNULA = "nasal_cannula", "Nasal Cannula"
    FACE_MASK = "face_mask", "Simple / Non-Rebreather Mask"
    HFNC = "hfnc", "High-Flow Nasal Cannula (HFNC)"
    NIV_CPAP = "niv_cpap", "Non-Invasive Ventilation (CPAP)"
    NIV_BIPAP = "niv_bipap", "Non-Invasive Ventilation (BiPAP)"
    INVASIVE_VENTILATOR = "invasive_ventilator", "Invasive Mechanical Ventilation"


class IcuDeviceType(models.TextChoices):
    VENTILATOR = "ventilator", "Mechanical Ventilator"
    MULTIPARA_MONITOR = "multipara_monitor", "Multiparameter Bedside Monitor"
    INFUSION_PUMP = "infusion_pump", "Syringe / Volumetric Infusion Pump"
    CRRT_MACHINE = "crrt_machine", "CRRT / Renal Support Machine"
    HFNC = "hfnc", "High-Flow Oxygen Delivery System"


class IcuDeviceEntryMode(models.TextChoices):
    MANUAL_APPROVED_FIELDS = (
        "manual_approved_fields",
        "Manual Clinician Verification of Approved Bedside Fields",
    )
    AUTOMATED_VENDOR_FEED = (
        "automated_vendor_feed",
        "Automated Vendor Device Integration (Approved Spec Required)",
    )


class IcuNoteType(models.TextChoices):
    ICU_ROUNDS = "icu_rounds", "Intensivist / ICU Ward Round Note"
    INTENSIVIST_CONSULT = "intensivist_consult", "Critical Care Consultation Note"
    PROCEDURE_NOTE = "procedure_note", "ICU Bedside Procedure Note"
    NURSING_CRITICAL_NOTE = "nursing_critical_note", "ICU Critical Nursing Note"
    FAMILY_COUNSELING = "family_counseling", "Family Counseling & Prognosis Note"
    TRANSFER_HANDOFF = "transfer_handoff", "ICU Transfer / Step-Down Handoff"


class IcuEscalationTriggerSource(models.TextChoices):
    MANUAL_CLINICIAN = "manual_clinician", "Manual Clinician / Nurse Escalation"
    CONFIGURED_THRESHOLD = "configured_threshold", "Configured Policy Threshold Breach"
    NURSING_ALERT = "nursing_alert", "Nursing Escalation Flag"


class IcuEscalationSeverity(models.TextChoices):
    ROUTINE = "routine", "Routine Intensivist Review"
    URGENT = "urgent", "Urgent Escalation"
    CRITICAL = "critical", "Critical / Rapid Response"


class IcuEscalationStatus(models.TextChoices):
    OPEN = "open", "Open"
    ACKNOWLEDGED = "acknowledged", "Acknowledged"
    RESOLVED = "resolved", "Resolved"


class IcuStay(BaseUUIDModel):
    """Canonical FR-ICU critical-care stay anchored to an active IPD Admission & ICU Bed."""

    objects = NonDeletableIcuManager()

    stay_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="icu_stays"
    )
    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="icu_stays"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="icu_stays"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="icu_stays"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="icu_stays"
    )
    current_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="current_icu_stays",
    )
    active_bed_allocation = models.ForeignKey(
        BedAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="icu_stays",
    )
    attending_intensivist = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="intensivist_icu_stays",
    )
    admitting_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="admitted_icu_stays",
    )
    source_type = models.CharField(
        max_length=32,
        choices=IcuAdmissionSource.choices,
        default=IcuAdmissionSource.IPD_TRANSFER,
    )
    acuity_level = models.CharField(
        max_length=24,
        choices=IcuAcuityLevel.choices,
        default=IcuAcuityLevel.LEVEL_3_CRITICAL,
    )
    status = models.CharField(
        max_length=24,
        choices=IcuStayStatus.choices,
        default=IcuStayStatus.ADMITTED,
    )
    isolation_required = models.BooleanField(default=False)
    ventilator_dependent = models.BooleanField(default=False)
    bed_exception_approved = models.BooleanField(default=False)
    bed_exception_reason = models.CharField(max_length=300, blank=True, default="")
    primary_diagnosis = models.CharField(max_length=300)
    icu_indication = models.TextField()
    apache_sofa_summary = models.CharField(max_length=200, blank=True, default="")
    admitted_at = models.DateTimeField(default=timezone.now)
    stabilized_at = models.DateTimeField(null=True, blank=True)
    step_down_planned_at = models.DateTimeField(null=True, blank=True)
    discharged_at = models.DateTimeField(null=True, blank=True)
    outcome_notes = models.TextField(blank=True, default="")
    step_down_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="step_down_from_icu_stays",
    )
    discharged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="discharged_icu_stays",
    )
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_icu_stays",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_icu_stays",
    )

    class Meta:
        db_table = "icu_stays"
        ordering = ["-admitted_at", "-created_at"]
        indexes = [
            models.Index(fields=["hospital", "status", "admitted_at"], name="idx_icu_hosp_stat_adm"),
            models.Index(fields=["department", "status", "acuity_level"], name="idx_icu_dept_stat_acq"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["admission"],
                condition=Q(status__in=list(ACTIVE_ICU_STAY_STATUSES)),
                name="uq_icu_active_stay_per_admission",
            ),
            models.UniqueConstraint(
                fields=["patient"],
                condition=Q(status__in=list(ACTIVE_ICU_STAY_STATUSES)),
                name="uq_icu_active_stay_per_patient",
            ),
            models.CheckConstraint(
                condition=~Q(primary_diagnosis="") & ~Q(icu_indication=""),
                name="ck_icu_stay_dx_ind_nonblank",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status__in=list(TERMINAL_ICU_STAY_STATUSES))
                    | Q(current_bed__isnull=False)
                    | (Q(bed_exception_approved=True) & ~Q(bed_exception_reason=""))
                ),
                name="ck_icu_stay_bed_or_exception",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("IcuStay records cannot be hard-deleted (POL-11 / FR-ICU).")

    def __str__(self) -> str:
        return f"{self.stay_number} ({self.status})"


class IcuFlowsheetEntry(BaseUUIDModel):
    """Time-stamped ICU critical-care monitoring flowsheet & organ-support observation."""

    objects = NonDeletableIcuManager()

    entry_number = models.CharField(max_length=40, unique=True)
    icu_stay = models.ForeignKey(
        IcuStay, on_delete=models.PROTECT, related_name="flowsheet_entries"
    )
    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="icu_flowsheet_entries"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="icu_flowsheet_entries"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="icu_flowsheet_entries"
    )
    bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="icu_flowsheet_entries",
    )
    nursing_assessment = models.ForeignKey(
        NursingAssessment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="icu_flowsheet_entries",
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    shift_label = models.CharField(max_length=40, blank=True, default="")

    temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    heart_rate_bpm = models.PositiveSmallIntegerField(null=True, blank=True)
    respiratory_rate = models.PositiveSmallIntegerField(null=True, blank=True)
    systolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    diastolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    mean_arterial_pressure = models.PositiveSmallIntegerField(null=True, blank=True)
    spo2_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cvp_cmh2o = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    gcs_eye = models.PositiveSmallIntegerField(null=True, blank=True)
    gcs_verbal = models.PositiveSmallIntegerField(null=True, blank=True)
    gcs_motor = models.PositiveSmallIntegerField(null=True, blank=True)
    gcs_total = models.PositiveSmallIntegerField(null=True, blank=True)
    rass_score = models.SmallIntegerField(null=True, blank=True)
    pain_score = models.SmallIntegerField(null=True, blank=True)
    pupil_reactivity = models.CharField(max_length=80, blank=True, default="")

    oxygen_delivery_mode = models.CharField(
        max_length=32,
        choices=OxygenDeliveryMode.choices,
        default=OxygenDeliveryMode.ROOM_AIR,
    )
    fio2_percent = models.PositiveSmallIntegerField(null=True, blank=True)
    peep_cmh2o = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    tidal_volume_ml = models.PositiveSmallIntegerField(null=True, blank=True)
    ventilator_mode = models.CharField(max_length=60, blank=True, default="")

    hourly_urine_output_ml = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True
    )
    blood_glucose_mg_dl = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    lactate_mmol_l = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    vasopressor_support_summary = models.CharField(max_length=250, blank=True, default="")
    nursing_observations = models.TextField(blank=True, default="")
    clinical_alert_raised = models.BooleanField(default=False)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_icu_flowsheets",
    )

    class Meta:
        db_table = "icu_flowsheet_entries"
        ordering = ["-recorded_at", "-created_at"]
        indexes = [
            models.Index(fields=["icu_stay", "recorded_at"], name="idx_icu_flow_stay_rec"),
            models.Index(fields=["patient", "recorded_at"], name="idx_icu_flow_pat_rec"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(spo2_percent__isnull=True)
                | (Q(spo2_percent__gte=0) & Q(spo2_percent__lte=100)),
                name="ck_icu_flow_spo2_range",
            ),
            models.CheckConstraint(
                condition=Q(pain_score__isnull=True)
                | (Q(pain_score__gte=0) & Q(pain_score__lte=10)),
                name="ck_icu_flow_pain_range",
            ),
            models.CheckConstraint(
                condition=Q(heart_rate_bpm__isnull=True)
                | (Q(heart_rate_bpm__gte=20) & Q(heart_rate_bpm__lte=300)),
                name="ck_icu_flow_hr_range",
            ),
            models.CheckConstraint(
                condition=Q(respiratory_rate__isnull=True)
                | (Q(respiratory_rate__gte=4) & Q(respiratory_rate__lte=80)),
                name="ck_icu_flow_rr_range",
            ),
            models.CheckConstraint(
                condition=Q(systolic_bp_mmhg__isnull=True)
                | (Q(systolic_bp_mmhg__gte=30) & Q(systolic_bp_mmhg__lte=300)),
                name="ck_icu_flow_sbp_range",
            ),
            models.CheckConstraint(
                condition=Q(diastolic_bp_mmhg__isnull=True)
                | (Q(diastolic_bp_mmhg__gte=10) & Q(diastolic_bp_mmhg__lte=250)),
                name="ck_icu_flow_dbp_range",
            ),
            models.CheckConstraint(
                condition=Q(fio2_percent__isnull=True)
                | (Q(fio2_percent__gte=21) & Q(fio2_percent__lte=100)),
                name="ck_icu_flow_fio2_range",
            ),
            models.CheckConstraint(
                condition=Q(gcs_eye__isnull=True) | (Q(gcs_eye__gte=1) & Q(gcs_eye__lte=4)),
                name="ck_icu_flow_gcs_eye",
            ),
            models.CheckConstraint(
                condition=Q(gcs_verbal__isnull=True)
                | (Q(gcs_verbal__gte=1) & Q(gcs_verbal__lte=5)),
                name="ck_icu_flow_gcs_verbal",
            ),
            models.CheckConstraint(
                condition=Q(gcs_motor__isnull=True) | (Q(gcs_motor__gte=1) & Q(gcs_motor__lte=6)),
                name="ck_icu_flow_gcs_motor",
            ),
            models.CheckConstraint(
                condition=Q(gcs_total__isnull=True)
                | (Q(gcs_total__gte=3) & Q(gcs_total__lte=15)),
                name="ck_icu_flow_gcs_total",
            ),
            models.CheckConstraint(
                condition=Q(rass_score__isnull=True)
                | (Q(rass_score__gte=-5) & Q(rass_score__lte=4)),
                name="ck_icu_flow_rass_range",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "IcuFlowsheetEntry records cannot be hard-deleted (POL-11 / FR-ICU)."
        )


class IcuDeviceMonitoringRecord(BaseUUIDModel):
    """Approved ICU bedside device/ventilator monitoring fields (manual unless vendor-approved)."""

    objects = NonDeletableIcuManager()

    reading_number = models.CharField(max_length=40, unique=True)
    icu_stay = models.ForeignKey(
        IcuStay, on_delete=models.PROTECT, related_name="device_readings"
    )
    flowsheet_entry = models.ForeignKey(
        IcuFlowsheetEntry,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="device_readings",
    )
    device_type = models.CharField(
        max_length=28,
        choices=IcuDeviceType.choices,
        default=IcuDeviceType.VENTILATOR,
    )
    device_identifier = models.CharField(max_length=80)
    device_vendor = models.CharField(max_length=80, blank=True, default="")
    entry_mode = models.CharField(
        max_length=32,
        choices=IcuDeviceEntryMode.choices,
        default=IcuDeviceEntryMode.MANUAL_APPROVED_FIELDS,
    )
    vendor_spec_config_key = models.CharField(max_length=120, blank=True, default="")
    recorded_at = models.DateTimeField(default=timezone.now)
    ventilator_mode = models.CharField(max_length=60, blank=True, default="")
    fio2_percent = models.PositiveSmallIntegerField(null=True, blank=True)
    peep_cmh2o = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    tidal_volume_ml = models.PositiveSmallIntegerField(null=True, blank=True)
    respiratory_rate_set = models.PositiveSmallIntegerField(null=True, blank=True)
    minute_ventilation_l_min = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    peak_airway_pressure_cmh2o = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True
    )
    parameters = models.JSONField(default=dict, blank=True)
    alarm_state = models.CharField(max_length=80, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_icu_device_readings",
    )

    class Meta:
        db_table = "icu_device_readings"
        ordering = ["-recorded_at", "-created_at"]
        indexes = [
            models.Index(fields=["icu_stay", "recorded_at"], name="idx_icu_dev_stay_rec"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(device_identifier=""),
                name="ck_icu_dev_identifier_nonblank",
            ),
            models.CheckConstraint(
                condition=Q(fio2_percent__isnull=True)
                | (Q(fio2_percent__gte=21) & Q(fio2_percent__lte=100)),
                name="ck_icu_dev_fio2_range",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "IcuDeviceMonitoringRecord records cannot be hard-deleted (POL-11 / FR-ICU)."
        )


class IcuClinicalNote(BaseUUIDModel):
    """Time-stamped ICU clinical/nursing note synchronized with IPD progress notes and EMR."""

    objects = NonDeletableIcuManager()

    note_number = models.CharField(max_length=40, unique=True)
    icu_stay = models.ForeignKey(
        IcuStay, on_delete=models.PROTECT, related_name="clinical_notes"
    )
    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="icu_clinical_notes"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="icu_clinical_notes"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="icu_clinical_notes"
    )
    note_type = models.CharField(
        max_length=32,
        choices=IcuNoteType.choices,
        default=IcuNoteType.ICU_ROUNDS,
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    clinical_summary = models.TextField()
    assessment = models.TextField()
    care_plan_notes = models.TextField(blank=True, default="")
    handoff_instructions = models.TextField(blank=True, default="")
    ipd_progress_note = models.ForeignKey(
        AdmissionProgressNote,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="icu_notes",
    )
    emr_clinical_note = models.ForeignKey(
        "emr.ClinicalNote",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="icu_notes",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_icu_notes",
    )
    author_role_code = models.CharField(max_length=30, blank=True, default="")

    class Meta:
        db_table = "icu_clinical_notes"
        ordering = ["-recorded_at", "-created_at"]
        indexes = [
            models.Index(fields=["icu_stay", "recorded_at"], name="idx_icu_note_stay_rec"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(clinical_summary="") & ~Q(assessment=""),
                name="ck_icu_note_summary_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "IcuClinicalNote records cannot be hard-deleted (POL-11 / FR-ICU)."
        )


class IcuEscalationEvent(BaseUUIDModel):
    """Auditable ICU clinical escalation lifecycle (manual or configured policy rules)."""

    objects = NonDeletableIcuManager()

    escalation_number = models.CharField(max_length=40, unique=True)
    icu_stay = models.ForeignKey(
        IcuStay, on_delete=models.PROTECT, related_name="escalations"
    )
    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="icu_escalations"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="icu_escalations"
    )
    flowsheet_entry = models.ForeignKey(
        IcuFlowsheetEntry,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="escalations",
    )
    trigger_source = models.CharField(
        max_length=28,
        choices=IcuEscalationTriggerSource.choices,
        default=IcuEscalationTriggerSource.MANUAL_CLINICIAN,
    )
    severity = models.CharField(
        max_length=20,
        choices=IcuEscalationSeverity.choices,
        default=IcuEscalationSeverity.URGENT,
    )
    status = models.CharField(
        max_length=20,
        choices=IcuEscalationStatus.choices,
        default=IcuEscalationStatus.OPEN,
    )
    reason = models.TextField()
    triggered_rules = models.JSONField(default=list, blank=True)
    policy_config_key = models.CharField(max_length=120, blank=True, default="")
    raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="raised_icu_escalations",
    )
    raised_at = models.DateTimeField(default=timezone.now)
    acknowledged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="acknowledged_icu_escalations",
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledgement_note = models.CharField(max_length=300, blank=True, default="")
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="resolved_icu_escalations",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "icu_escalation_events"
        ordering = ["-raised_at", "-created_at"]
        indexes = [
            models.Index(fields=["icu_stay", "status", "raised_at"], name="idx_icu_esc_stay_stat"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(reason=""),
                name="ck_icu_esc_reason_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "IcuEscalationEvent records cannot be hard-deleted (POL-11 / FR-ICU)."
        )
