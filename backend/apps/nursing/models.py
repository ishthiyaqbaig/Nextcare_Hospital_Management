import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.administration.models import Department
from apps.appointments.models import DoctorProfile
from apps.opd.models import Encounter
from apps.patients.models import Patient


class NursingAssessmentDeleteGuardQuerySet(models.QuerySet):
    """Block bulk physical deletion of nursing assessment records."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-NUR)."
        )


class NonDeletableNursingManager(models.Manager):
    def get_queryset(self):
        return NursingAssessmentDeleteGuardQuerySet(self.model, using=self._db)


class NursingAssessmentStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    COMPLETED = "completed", "Completed"


class AssessmentType(models.TextChoices):
    OUTPATIENT_VITALS = "outpatient_vitals", "Outpatient Vitals & Assessment"
    INPATIENT_ADMISSION = "inpatient_admission", "Inpatient Admission Nursing Assessment"
    WARD_SHIFT_VITALS = "ward_shift_vitals", "Ward Shift Vitals & Observation"
    ICU_MONITORING = "icu_monitoring", "ICU Intensive Nursing Observation"


class CareSetting(models.TextChoices):
    OUTPATIENT = "outpatient", "Outpatient"
    WARD = "ward", "Inpatient Ward"
    ICU = "icu", "Intensive Care Unit (ICU)"


class NursingAssessment(models.Model):
    """Canonical outpatient nursing vitals, observation, and doctor handoff record."""

    objects = NonDeletableNursingManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment_number = models.CharField(max_length=30, unique=True)
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        related_name="nursing_assessments",
    )
    admission = models.ForeignKey(
        "ipd.Admission",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="nursing_assessments",
    )
    care_context = models.CharField(
        max_length=20,
        choices=CareSetting.choices,
        default=CareSetting.OUTPATIENT,
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="nursing_assessments",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="nursing_assessments",
    )
    assigned_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="nursing_assessments",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_nursing_assessments",
    )
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="completed_nursing_assessments",
    )
    assessment_type = models.CharField(
        max_length=40,
        choices=AssessmentType.choices,
        default=AssessmentType.OUTPATIENT_VITALS,
    )
    status = models.CharField(
        max_length=20,
        choices=NursingAssessmentStatus.choices,
        default=NursingAssessmentStatus.DRAFT,
    )

    # Vital signs (nullable; missing measurements remain SQL NULL, never zero)
    temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pulse_bpm = models.PositiveSmallIntegerField(null=True, blank=True)
    respiratory_rate = models.PositiveSmallIntegerField(null=True, blank=True)
    systolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    diastolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    spo2_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    pain_score = models.SmallIntegerField(null=True, blank=True)

    observations = models.TextField(blank=True, default="")
    escalation_flag = models.BooleanField(default=False)
    escalation_note = models.TextField(blank=True, default="")
    handoff_confirmed = models.BooleanField(default=False)
    handoff_note = models.TextField(blank=True, default="")

    recorded_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nursing_assessments"
        ordering = ["-recorded_at", "-created_at"]
        indexes = [
            models.Index(
                fields=["patient", "recorded_at"],
                name="idx_nur_patient_recorded",
            ),
            models.Index(
                fields=["encounter", "recorded_at"],
                name="idx_nur_enc_recorded",
            ),
            models.Index(
                fields=["department", "status", "recorded_at"],
                name="idx_nur_dept_status_rec",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(spo2_percent__isnull=True)
                | (Q(spo2_percent__gte=0) & Q(spo2_percent__lte=100)),
                name="ck_nursing_spo2_range",
            ),
            models.CheckConstraint(
                condition=Q(pain_score__isnull=True)
                | (Q(pain_score__gte=0) & Q(pain_score__lte=10)),
                name="ck_nursing_pain_range",
            ),
            models.CheckConstraint(
                condition=Q(pulse_bpm__isnull=True)
                | (Q(pulse_bpm__gte=20) & Q(pulse_bpm__lte=300)),
                name="ck_nursing_pulse_range",
            ),
            models.CheckConstraint(
                condition=Q(respiratory_rate__isnull=True)
                | (Q(respiratory_rate__gte=4) & Q(respiratory_rate__lte=80)),
                name="ck_nursing_resp_range",
            ),
            models.CheckConstraint(
                condition=Q(systolic_bp_mmhg__isnull=True)
                | (Q(systolic_bp_mmhg__gte=30) & Q(systolic_bp_mmhg__lte=300)),
                name="ck_nursing_sys_bp_range",
            ),
            models.CheckConstraint(
                condition=Q(diastolic_bp_mmhg__isnull=True)
                | (Q(diastolic_bp_mmhg__gte=10) & Q(diastolic_bp_mmhg__lte=250)),
                name="ck_nursing_dia_bp_range",
            ),
            models.CheckConstraint(
                condition=Q(weight_kg__isnull=True) | Q(weight_kg__gt=0),
                name="ck_nursing_weight_positive",
            ),
            models.CheckConstraint(
                condition=Q(height_cm__isnull=True) | Q(height_cm__gt=0),
                name="ck_nursing_height_positive",
            ),
            models.CheckConstraint(
                condition=Q(temperature_c__isnull=True)
                | (Q(temperature_c__gte=25) & Q(temperature_c__lte=45)),
                name="ck_nursing_temp_range",
            ),
            models.CheckConstraint(
                condition=Q(systolic_bp_mmhg__isnull=True)
                | Q(diastolic_bp_mmhg__isnull=True)
                | Q(systolic_bp_mmhg__gt=F("diastolic_bp_mmhg")),
                name="ck_nursing_bp_order",
            ),
            models.CheckConstraint(
                condition=~Q(status="completed")
                | (Q(completed_at__isnull=False) & Q(completed_by__isnull=False)),
                name="ck_nursing_completed_meta",
            ),
        ]

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        if "status" in field_names:
            instance._initial_status = values[field_names.index("status")]
        else:
            instance._initial_status = None
        return instance

    def save(self, *args, **kwargs):
        if (
            not self._state.adding
            and getattr(self, "_initial_status", None) == NursingAssessmentStatus.COMPLETED
        ):
            raise PermissionError(
                "Completed nursing assessments cannot be modified (POL-11 / FR-NUR)."
            )
        super().save(*args, **kwargs)
        self._initial_status = self.status

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "NursingAssessment records cannot be hard-deleted (POL-11 / FR-NUR)."
        )

    def __str__(self) -> str:
        return f"{self.assessment_number} ({self.status})"


class CarePlanStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    UNDER_REVIEW = "under_review", "Under Senior Review"
    COMPLETED = "completed", "Completed"
    DISCONTINUED = "discontinued", "Discontinued"


class CareTaskStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    SKIPPED = "skipped", "Skipped"


class MarAdministrationStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    ADMINISTERED = "administered", "Administered"
    MISSED = "missed", "Missed"
    REFUSED = "refused", "Refused by Patient"
    HELD = "held", "Held Clinically"
    EXCEPTION_PENDING = "exception_pending", "Pending Senior Approval"


class IoEntryType(models.TextChoices):
    INTAKE = "intake", "Fluid Intake"
    OUTPUT = "output", "Fluid Output"


class IoCategory(models.TextChoices):
    ORAL = "oral", "Oral Fluid"
    IV_FLUID = "iv_fluid", "IV Fluid / Infusion"
    BLOOD_PRODUCT = "blood_product", "Blood / Blood Product"
    ENTERAL_FEED = "enteral_feed", "Enteral / NG Feed"
    URINE = "urine", "Urine Output"
    DRAIN = "drain", "Surgical / Chest Drain"
    EMESIS = "emesis", "Emesis / Suction"
    STOOL = "stool", "Liquid Stool"
    OTHER = "other", "Other"


class ShiftCode(models.TextChoices):
    MORNING = "morning", "Morning Shift"
    EVENING = "evening", "Evening Shift"
    NIGHT = "night", "Night Shift"


class ShiftHandoverStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    ACKNOWLEDGED = "acknowledged", "Acknowledged by Incoming Nurse"
    SENIOR_APPROVED = "senior_approved", "Approved by Senior Nurse"
    REJECTED = "rejected", "Returned for Clarification"


class SeniorApprovalRequestType(models.TextChoices):
    MAR_EXCEPTION = "mar_exception", "MAR Administration Exception"
    ALLERGY_OVERRIDE = "allergy_override", "Allergy Conflict Clinical Override"
    HIGH_ALERT_ADMINISTRATION = "high_alert_administration", "High-Alert Medication Verification"
    MISSED_DOSE_ESCALATION = "missed_dose_escalation", "Missed / Refused Dose Escalation"
    CARE_PLAN_REVIEW = "care_plan_review", "Care Plan Senior Review"
    SHIFT_HANDOVER_SIGNOFF = "shift_handover_signoff", "Shift Handover Sign-Off"
    CLINICAL_ESCALATION = "clinical_escalation", "Ward / ICU Clinical Escalation"


class SeniorApprovalStatus(models.TextChoices):
    PENDING = "pending", "Pending Senior Nurse Review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class EscalationLevel(models.TextChoices):
    ROUTINE = "routine", "Routine"
    URGENT = "urgent", "Urgent"
    CRITICAL = "critical", "Critical / Immediate"


class NursingCarePlan(models.Model):
    """Structured ward/ICU nursing care plan linked to an inpatient admission."""

    objects = NonDeletableNursingManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan_number = models.CharField(max_length=40, unique=True)
    admission = models.ForeignKey(
        "ipd.Admission", on_delete=models.PROTECT, related_name="nursing_care_plans"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="nursing_care_plans"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="nursing_care_plans"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="nursing_care_plans"
    )
    care_setting = models.CharField(
        max_length=20, choices=CareSetting.choices, default=CareSetting.WARD
    )
    problem_statement = models.CharField(max_length=300)
    nursing_diagnosis = models.CharField(max_length=300)
    goal_description = models.TextField()
    interventions = models.TextField()
    status = models.CharField(
        max_length=24, choices=CarePlanStatus.choices, default=CarePlanStatus.ACTIVE
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_nursing_care_plans",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_nursing_care_plans",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nursing_care_plans"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["admission", "status"], name="idx_nur_cp_adm_stat"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(problem_statement="") & ~Q(nursing_diagnosis=""),
                name="ck_nur_cp_nonblank",
            )
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "NursingCarePlan records cannot be hard-deleted (POL-11 / FR-NUR)."
        )


class NursingCareTask(models.Model):
    """Assigned inpatient nursing intervention / shift care task under a NursingCarePlan."""

    objects = NonDeletableNursingManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    care_plan = models.ForeignKey(
        NursingCarePlan, on_delete=models.PROTECT, related_name="tasks"
    )
    admission = models.ForeignKey(
        "ipd.Admission", on_delete=models.PROTECT, related_name="nursing_tasks"
    )
    title = models.CharField(max_length=200)
    instructions = models.TextField(blank=True, default="")
    frequency_label = models.CharField(max_length=80, blank=True, default="")
    scheduled_for = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assigned_nursing_tasks",
    )
    status = models.CharField(
        max_length=20, choices=CareTaskStatus.choices, default=CareTaskStatus.PENDING
    )
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="completed_nursing_tasks",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    outcome_note = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_nursing_tasks",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nursing_care_tasks"
        ordering = ["scheduled_for", "created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=~Q(title=""), name="ck_nur_task_title_nonblank"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "NursingCareTask records cannot be hard-deleted (POL-11 / FR-NUR)."
        )


class MedicationAdministrationRecord(models.Model):
    """Canonical FR-NUR inpatient MAR linked strictly to finalized FR-RX prescriptions."""

    objects = NonDeletableNursingManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mar_number = models.CharField(max_length=40, unique=True)
    admission = models.ForeignKey(
        "ipd.Admission", on_delete=models.PROTECT, related_name="mar_entries"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="mar_entries"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="mar_entries"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="mar_entries"
    )
    prescription = models.ForeignKey(
        "prescriptions.Prescription", on_delete=models.PROTECT, related_name="mar_entries"
    )
    prescription_item = models.ForeignKey(
        "prescriptions.PrescriptionItem", on_delete=models.PROTECT, related_name="mar_entries"
    )
    care_setting = models.CharField(
        max_length=20, choices=CareSetting.choices, default=CareSetting.WARD
    )
    dose_slot_key = models.CharField(max_length=60)
    scheduled_for = models.DateTimeField()
    administration_status = models.CharField(
        max_length=24,
        choices=MarAdministrationStatus.choices,
        default=MarAdministrationStatus.SCHEDULED,
    )
    administered_dose = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True
    )
    dose_unit = models.CharField(max_length=40, blank=True, default="")
    route = models.CharField(max_length=40, blank=True, default="")
    batch_number = models.CharField(max_length=60, blank=True, default="")
    allergy_checked = models.BooleanField(default=False)
    allergy_override_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_mar_allergy_overrides",
    )
    exception_reason = models.TextField(blank=True, default="")
    escalation_required = models.BooleanField(default=False)
    escalation_note = models.TextField(blank=True, default="")
    administered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="administered_mar_entries",
    )
    administered_at = models.DateTimeField(null=True, blank=True)
    witnessed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="witnessed_mar_entries",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_mar_entries",
    )
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nursing_mar_entries"
        ordering = ["-scheduled_for", "-created_at"]
        indexes = [
            models.Index(fields=["admission", "administration_status"], name="idx_nur_mar_adm_stat"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["prescription_item", "dose_slot_key"],
                condition=Q(administration_status=MarAdministrationStatus.ADMINISTERED),
                name="uq_nur_mar_unique_administered_slot",
            ),
            models.UniqueConstraint(
                fields=["prescription_item", "scheduled_for", "dose_slot_key"],
                name="uq_nur_mar_presc_item_slot",
            ),
            models.CheckConstraint(
                condition=~Q(administration_status=MarAdministrationStatus.ADMINISTERED)
                | (
                    Q(administered_at__isnull=False)
                    & Q(administered_by__isnull=False)
                    & Q(allergy_checked=True)
                ),
                name="ck_nur_mar_administered_meta",
            ),
            models.CheckConstraint(
                condition=~Q(
                    administration_status__in=[
                        MarAdministrationStatus.MISSED,
                        MarAdministrationStatus.REFUSED,
                        MarAdministrationStatus.HELD,
                    ]
                )
                | ~Q(exception_reason=""),
                name="ck_nur_mar_exception_reason",
            ),
            models.CheckConstraint(
                condition=Q(administered_dose__isnull=True) | Q(administered_dose__gt=0),
                name="ck_nur_mar_dose_positive",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "MedicationAdministrationRecord records cannot be hard-deleted (POL-11 / FR-NUR)."
        )


class IntakeOutputRecord(models.Model):
    """Inpatient fluid intake/output measurement ledger."""

    objects = NonDeletableNursingManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    record_number = models.CharField(max_length=40, unique=True)
    admission = models.ForeignKey(
        "ipd.Admission", on_delete=models.PROTECT, related_name="intake_output_records"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="intake_output_records"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="intake_output_records"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="intake_output_records"
    )
    care_setting = models.CharField(
        max_length=20, choices=CareSetting.choices, default=CareSetting.WARD
    )
    entry_type = models.CharField(max_length=16, choices=IoEntryType.choices)
    category = models.CharField(max_length=24, choices=IoCategory.choices)
    route_or_site = models.CharField(max_length=80, blank=True, default="")
    volume_ml = models.DecimalField(max_digits=9, decimal_places=2)
    recorded_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_io_entries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "nursing_intake_output_records"
        ordering = ["-recorded_at", "-created_at"]
        indexes = [
            models.Index(fields=["admission", "recorded_at"], name="idx_nur_io_adm_rec"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(volume_ml__gt=Decimal("0.00")),
                name="ck_nur_io_volume_positive",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "IntakeOutputRecord records cannot be hard-deleted (POL-11 / FR-NUR)."
        )


class ShiftHandover(models.Model):
    """Ward/ICU shift handover preserving pending tasks, alerts, and continuity of care."""

    objects = NonDeletableNursingManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    handover_number = models.CharField(max_length=40, unique=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="nursing_shift_handovers"
    )
    ward = models.ForeignKey(
        "beds.Ward",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="nursing_shift_handovers",
    )
    admission = models.ForeignKey(
        "ipd.Admission",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="nursing_shift_handovers",
    )
    care_setting = models.CharField(
        max_length=20, choices=CareSetting.choices, default=CareSetting.WARD
    )
    shift_code = models.CharField(max_length=20, choices=ShiftCode.choices)
    shift_date = models.DateField()
    hr_shift_reference = models.CharField(max_length=80, blank=True, default="")
    outgoing_nurse = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="outgoing_shift_handovers",
    )
    incoming_nurse = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_shift_handovers",
    )
    pending_tasks_snapshot = models.JSONField(default=list, blank=True)
    clinical_alerts = models.JSONField(default=list, blank=True)
    summary_notes = models.TextField()
    status = models.CharField(
        max_length=24, choices=ShiftHandoverStatus.choices, default=ShiftHandoverStatus.SUBMITTED
    )
    submitted_at = models.DateTimeField(default=timezone.now)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    senior_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="senior_reviewed_handovers",
    )
    senior_reviewed_at = models.DateTimeField(null=True, blank=True)
    senior_review_note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nursing_shift_handovers"
        ordering = ["-shift_date", "-submitted_at"]
        constraints = [
            models.CheckConstraint(condition=~Q(summary_notes=""), name="ck_nur_handover_nonblank"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "ShiftHandover records cannot be hard-deleted (POL-11 / FR-NUR)."
        )


class SeniorNursingApproval(models.Model):
    """Senior nurse review & approval state machine enforcing four-eyes non-self-approval."""

    objects = NonDeletableNursingManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    approval_number = models.CharField(max_length=40, unique=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="senior_nursing_approvals"
    )
    admission = models.ForeignKey(
        "ipd.Admission",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="senior_nursing_approvals",
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="senior_nursing_approvals"
    )
    request_type = models.CharField(
        max_length=40, choices=SeniorApprovalRequestType.choices
    )
    target_resource_type = models.CharField(max_length=60)
    target_resource_id = models.UUIDField(db_index=True)
    clinical_justification = models.TextField()
    escalation_level = models.CharField(
        max_length=20, choices=EscalationLevel.choices, default=EscalationLevel.URGENT
    )
    status = models.CharField(
        max_length=24, choices=SeniorApprovalStatus.choices, default=SeniorApprovalStatus.PENDING
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_senior_nursing_approvals",
    )
    requested_at = models.DateTimeField(default=timezone.now)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_senior_nursing_approvals",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_decision_note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nursing_senior_approvals"
        ordering = ["-requested_at", "-created_at"]
        indexes = [
            models.Index(fields=["department", "status"], name="idx_nur_sa_dept_stat"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(clinical_justification=""),
                name="ck_nur_sa_justif_nonblank",
            ),
            models.CheckConstraint(
                condition=~Q(
                    status__in=[SeniorApprovalStatus.APPROVED, SeniorApprovalStatus.REJECTED]
                )
                | (
                    Q(reviewed_by__isnull=False)
                    & Q(reviewed_at__isnull=False)
                    & ~Q(reviewed_by=F("requested_by"))
                ),
                name="ck_nur_sa_no_self_approval",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "SeniorNursingApproval records cannot be hard-deleted (POL-11 / FR-NUR)."
        )
