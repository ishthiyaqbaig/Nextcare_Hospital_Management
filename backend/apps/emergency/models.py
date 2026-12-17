from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile
from apps.appointments.models import DoctorProfile
from apps.beds.models import Bed, BedAllocation
from apps.common.models import BaseUUIDModel
from apps.ipd.models import Admission
from apps.laboratory.models import LabOrder
from apps.nursing.models import NursingAssessment
from apps.opd.models import Encounter, OpdReferral
from apps.patients.models import Patient, PatientIdentityMerge
from apps.prescriptions.models import Prescription
from apps.radiology.models import ImagingOrder


class NonDeletableErQuerySet(models.QuerySet):
    """Block physical deletion of FR-ER clinical, billing, and reconciliation records (POL-11)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-ER)."
        )


class NonDeletableErManager(models.Manager):
    def get_queryset(self):
        return NonDeletableErQuerySet(self.model, using=self._db)


class ErArrivalMode(models.TextChoices):
    WALK_IN = "walk_in", "Walk-In"
    AMBULANCE = "ambulance", "Ambulance"
    POLICE_ESCORT = "police_escort", "Police Escort / MLC"
    REFERRED = "referred", "Referred from Outside Facility"
    BROUGHT_UNCONSCIOUS = "brought_unconscious", "Brought Unconscious / Unknown"
    OTHER = "other", "Other"


class ErTriageCategory(models.TextChoices):
    RED = "red", "Red — Resuscitation / Immediate"
    ORANGE = "orange", "Orange — Very Urgent"
    YELLOW = "yellow", "Yellow — Urgent"
    GREEN = "green", "Green — Standard"
    BLACK = "black", "Black — Expectant / Deceased"


class ErVisitStatus(models.TextChoices):
    REGISTERED = "registered", "Registered"
    TRIAGED = "triaged", "Triaged"
    IN_TREATMENT = "in_treatment", "In Treatment"
    UNDER_OBSERVATION = "under_observation", "Under Observation"
    ADMITTED_TO_IPD = "admitted_to_ipd", "Admitted to IPD"
    REFERRED_OUT = "referred_out", "Referred Out"
    DISCHARGED = "discharged", "Discharged"
    LAMA = "lama", "Left Against Medical Advice (LAMA)"
    EXPIRED = "expired", "Expired"
    ABSCONDED = "absconded", "Absconded"


ACTIVE_ER_VISIT_STATUSES = (
    ErVisitStatus.REGISTERED,
    ErVisitStatus.TRIAGED,
    ErVisitStatus.IN_TREATMENT,
    ErVisitStatus.UNDER_OBSERVATION,
)

TERMINAL_ER_DISPOSITION_STATUSES = (
    ErVisitStatus.ADMITTED_TO_IPD,
    ErVisitStatus.REFERRED_OUT,
    ErVisitStatus.DISCHARGED,
    ErVisitStatus.LAMA,
    ErVisitStatus.EXPIRED,
    ErVisitStatus.ABSCONDED,
)


class ErReconciliationStatus(models.TextChoices):
    NOT_REQUIRED = "not_required", "Permanent Identity Confirmed at Registration"
    PENDING_RECONCILIATION = "pending_reconciliation", "Temporary Identity — Pending Reconciliation"
    PENDING_MERGE_APPROVAL = "pending_merge_approval", "Merge Requested — Pending Verification"
    RECONCILED_PROMOTED = "reconciled_promoted", "Reconciled — Promoted to Permanent UHID"
    RECONCILED_MERGED = "reconciled_merged", "Reconciled — Merged into Permanent UHID"


class ErReconciliationMode(models.TextChoices):
    PROMOTE_NEW_PERMANENT = "promote_new_permanent", "Promote Temporary Record to New Permanent Patient"
    MERGE_INTO_EXISTING = "merge_into_existing", "Verify & Merge Temporary Record into Existing Patient"


class ErReconciliationDecisionStatus(models.TextChoices):
    PENDING_APPROVAL = "pending_approval", "Pending Verification Approval"
    EXECUTED = "executed", "Executed"
    REJECTED = "rejected", "Rejected"


class ErStatOrderType(models.TextChoices):
    LABORATORY = "laboratory", "STAT Laboratory Order"
    RADIOLOGY = "radiology", "STAT Radiology Order"
    MEDICATION = "medication", "STAT Medication Prescription"
    PROCEDURE = "procedure", "STAT Emergency Procedure"


class ErStatOrderStatus(models.TextChoices):
    ORDERED = "ordered", "Ordered"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class ErBillingExceptionType(models.TextChoices):
    DEFERRED_EMERGENCY_CARE = "deferred_emergency_care", "Deferred Advance Payment (Urgent Care)"
    UNIDENTIFIED_PATIENT_HOLD = "unidentified_patient_hold", "Unidentified Temporary Identity Billing Hold"
    EMERGENCY_STAT_WAIVER_REVIEW = "emergency_stat_waiver_review", "Emergency STAT Waiver / Concession Review"
    POST_STABILIZATION_SETTLEMENT = "post_stabilization_settlement", "Post-Stabilization Billing Settlement"


class ErBillingExceptionStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    CONVERTED_TO_CHARGES = "converted_to_charges", "Converted to Billing Charges"
    SETTLED = "settled", "Settled"
    REVOKED = "revoked", "Revoked"


class ErDispositionType(models.TextChoices):
    ADMIT_IPD = "admit_ipd", "Admit to IPD"
    REFER_INTERNAL_OPD = "refer_internal_opd", "Refer to Internal Specialist / OPD"
    REFER_EXTERNAL = "refer_external", "Refer to External Facility"
    DISCHARGE_HOME = "discharge_home", "Discharge Home"
    LAMA = "lama", "Left Against Medical Advice (LAMA)"
    ABSCONDED = "absconded", "Absconded"
    EXPIRED = "expired", "Expired"


class EmergencyVisit(BaseUUIDModel):
    """Canonical FR-ER Emergency & Casualty visit anchored to Patient and opd.Encounter."""

    objects = NonDeletableErManager()

    visit_number = models.CharField(max_length=40)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="er_visits"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="er_visits"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="er_visits"
    )
    temporary_patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="temporary_er_visits",
    )
    encounter = models.OneToOneField(
        Encounter, on_delete=models.PROTECT, related_name="er_visit"
    )
    attending_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_visits",
    )
    triage_nurse = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="triaged_er_visits",
    )

    is_temporary_identity = models.BooleanField(default=False)
    reconciliation_status = models.CharField(
        max_length=32,
        choices=ErReconciliationStatus.choices,
        default=ErReconciliationStatus.NOT_REQUIRED,
    )
    identity_merge = models.ForeignKey(
        PatientIdentityMerge,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_visits",
    )
    reconciled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reconciled_er_visits",
    )
    reconciled_at = models.DateTimeField(null=True, blank=True)

    arrival_mode = models.CharField(
        max_length=32, choices=ErArrivalMode.choices, default=ErArrivalMode.WALK_IN
    )
    arrived_at = models.DateTimeField(default=timezone.now)
    chief_complaint = models.CharField(max_length=300)
    unknown_patient_descriptor = models.CharField(max_length=240, blank=True, default="")
    brought_by_name = models.CharField(max_length=160, blank=True, default="")
    brought_by_contact = models.CharField(max_length=30, blank=True, default="")
    is_mlc = models.BooleanField(default=False)
    mlc_reference = models.CharField(max_length=80, blank=True, default="")

    current_triage_category = models.CharField(
        max_length=16, choices=ErTriageCategory.choices, null=True, blank=True
    )
    current_priority_score = models.PositiveSmallIntegerField(default=3)
    triage_escalated = models.BooleanField(default=False)
    triage_completed_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(
        max_length=24, choices=ErVisitStatus.choices, default=ErVisitStatus.REGISTERED
    )
    observation_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_observation_visits",
    )
    observation_bed_allocation = models.ForeignKey(
        BedAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_visits",
    )

    disposition_type = models.CharField(
        max_length=30, choices=ErDispositionType.choices, null=True, blank=True
    )
    disposition_notes = models.TextField(blank=True, default="")
    disposition_destination = models.CharField(max_length=200, blank=True, default="")
    disposition_decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="decided_er_dispositions",
    )
    disposition_decided_at = models.DateTimeField(null=True, blank=True)
    admitted_admission = models.ForeignKey(
        Admission,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_source_visits",
    )
    opd_referral = models.ForeignKey(
        OpdReferral,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_source_visits",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_er_visits",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_er_visits",
    )
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "er_visits"
        ordering = ["current_priority_score", "-arrived_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "visit_number"],
                name="uq_er_visit_hospital_number",
            ),
            models.UniqueConstraint(
                fields=["patient"],
                condition=Q(status__in=list(ACTIVE_ER_VISIT_STATUSES)),
                name="uq_er_single_active_visit_per_patient",
            ),
            models.CheckConstraint(
                condition=Q(is_temporary_identity=False) | Q(temporary_patient__isnull=False),
                name="ck_er_temp_identity_link",
            ),
            models.CheckConstraint(
                condition=Q(current_priority_score__gte=1) & Q(current_priority_score__lte=5),
                name="ck_er_visit_priority_range",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=list(TERMINAL_ER_DISPOSITION_STATUSES))
                | (
                    Q(disposition_type__isnull=False)
                    & Q(disposition_decided_at__isnull=False)
                    & Q(disposition_decided_by__isnull=False)
                ),
                name="ck_er_terminal_disposition_meta",
            ),
        ]
        indexes = [
            models.Index(
                fields=["hospital", "department", "status", "current_priority_score"],
                name="idx_er_visit_worklist",
            ),
            models.Index(
                fields=["hospital", "reconciliation_status", "arrived_at"],
                name="idx_er_visit_reconcile",
            ),
        ]

    def clean(self):
        super().clean()
        if self.department_id and self.hospital_id and self.department.hospital_id != self.hospital_id:
            raise ValidationError({"department": "Department must belong to the active hospital."})
        if self.patient_id and self.hospital_id and self.patient.hospital_id != self.hospital_id:
            raise ValidationError({"patient": "Patient must belong to the active hospital."})
        if self.is_temporary_identity and not self.temporary_patient_id:
            raise ValidationError(
                {"temporary_patient": "temporary_patient is required for temporary ER visits."}
            )

    def delete(self, *args, **kwargs):
        raise PermissionError("EmergencyVisit records cannot be hard-deleted (POL-11 / FR-ER).")

    def __str__(self) -> str:
        return f"{self.visit_number} ({self.status})"


class EmergencyTriage(BaseUUIDModel):
    """Append-only ER triage and re-triage vitals assessment linked to canonical NursingAssessment."""

    objects = NonDeletableErManager()

    triage_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="er_triages"
    )
    emergency_visit = models.ForeignKey(
        EmergencyVisit, on_delete=models.PROTECT, related_name="triages"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="er_triages"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="er_triages"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="er_triages"
    )
    triage_category = models.CharField(max_length=16, choices=ErTriageCategory.choices)
    priority_score = models.PositiveSmallIntegerField()
    is_retriage = models.BooleanField(default=False)
    policy_source = models.CharField(max_length=80, blank=True, default="er_default_acuity_map")

    temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pulse_bpm = models.PositiveSmallIntegerField(null=True, blank=True)
    respiratory_rate = models.PositiveSmallIntegerField(null=True, blank=True)
    systolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    diastolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    spo2_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    gcs_score = models.PositiveSmallIntegerField(null=True, blank=True)
    pain_score = models.SmallIntegerField(null=True, blank=True)
    blood_glucose_mg_dl = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )

    airway_status = models.CharField(max_length=120, blank=True, default="")
    breathing_status = models.CharField(max_length=120, blank=True, default="")
    circulation_status = models.CharField(max_length=120, blank=True, default="")
    presenting_complaints = models.TextField(blank=True, default="")
    clinical_notes = models.TextField(blank=True, default="")
    escalation_flag = models.BooleanField(default=False)
    escalation_reason = models.TextField(blank=True, default="")

    nursing_assessment = models.ForeignKey(
        NursingAssessment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_triages",
    )
    triaged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_er_triages"
    )
    triaged_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "er_triages"
        ordering = ["-triaged_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(priority_score__gte=1) & Q(priority_score__lte=5),
                name="ck_er_triage_priority_range",
            ),
            models.CheckConstraint(
                condition=Q(systolic_bp_mmhg__isnull=True)
                | Q(diastolic_bp_mmhg__isnull=True)
                | Q(systolic_bp_mmhg__gt=F("diastolic_bp_mmhg")),
                name="ck_er_triage_bp_pair",
            ),
            models.CheckConstraint(
                condition=Q(gcs_score__isnull=True) | (Q(gcs_score__gte=3) & Q(gcs_score__lte=15)),
                name="ck_er_triage_gcs_range",
            ),
            models.CheckConstraint(
                condition=Q(pain_score__isnull=True) | (Q(pain_score__gte=0) & Q(pain_score__lte=10)),
                name="ck_er_triage_pain_range",
            ),
            models.CheckConstraint(
                condition=Q(escalation_flag=False) | ~Q(escalation_reason=""),
                name="ck_er_triage_escalation_note",
            ),
        ]
        indexes = [
            models.Index(
                fields=["emergency_visit", "triaged_at"], name="idx_er_triage_visit_time"
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            # Allow patient FK relinking solely during reconciliation without altering clinical data
            update_fields = set(kwargs.get("update_fields") or ())
            if update_fields != {"patient"} and update_fields != {"patient_id"}:
                raise PermissionError(
                    "EmergencyTriage records are immutable; record a re-triage instead."
                )
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("EmergencyTriage records cannot be hard-deleted (POL-11 / FR-ER).")


class EmergencyClinicalAssessment(BaseUUIDModel):
    """ER physician primary/secondary clinical assessment, treatment & EMR linkage."""

    objects = NonDeletableErManager()

    emergency_visit = models.ForeignKey(
        EmergencyVisit, on_delete=models.PROTECT, related_name="assessments"
    )
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="er_assessments"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="er_assessments"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="er_assessments"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="er_assessments"
    )
    clinician = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_assessments",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_er_assessments",
    )
    assessment_summary = models.TextField()
    primary_survey_notes = models.TextField(blank=True, default="")
    treatment_given = models.TextField(blank=True, default="")
    provisional_diagnosis_text = models.CharField(max_length=300, blank=True, default="")
    escalation_required = models.BooleanField(default=False)
    escalation_note = models.TextField(blank=True, default="")
    clinical_note = models.ForeignKey(
        "emr.ClinicalNote",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_assessments",
    )
    clinical_diagnosis = models.ForeignKey(
        "emr.ClinicalDiagnosis",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_assessments",
    )
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "er_assessments"
        ordering = ["-recorded_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(assessment_summary=""),
                name="ck_er_assessment_summary_nonempty",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "EmergencyClinicalAssessment records cannot be hard-deleted (POL-11 / FR-ER)."
        )


class EmergencyBillingException(BaseUUIDModel):
    """Approved emergency billing exception enabling urgent STAT care without advance billing delay."""

    objects = NonDeletableErManager()

    exception_number = models.CharField(max_length=40)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="er_billing_exceptions"
    )
    emergency_visit = models.ForeignKey(
        EmergencyVisit, on_delete=models.PROTECT, related_name="billing_exceptions"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="er_billing_exceptions"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="er_billing_exceptions"
    )
    exception_type = models.CharField(
        max_length=40,
        choices=ErBillingExceptionType.choices,
        default=ErBillingExceptionType.DEFERRED_EMERGENCY_CARE,
    )
    status = models.CharField(
        max_length=30,
        choices=ErBillingExceptionStatus.choices,
        default=ErBillingExceptionStatus.ACTIVE,
    )
    clinical_urgency_reason = models.TextField()
    notes = models.TextField(blank=True, default="")
    charge_amount_deferred = models.BooleanField(default=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approved_er_billing_exceptions",
    )
    approved_at = models.DateTimeField(default=timezone.now)
    settled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="settled_er_billing_exceptions",
    )
    settled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "er_billing_exceptions"
        ordering = ["-approved_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "exception_number"],
                name="uq_er_bil_exc_hospital_number",
            ),
            models.CheckConstraint(
                condition=~Q(clinical_urgency_reason=""),
                name="ck_er_bil_exc_reason_nonempty",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "EmergencyBillingException records cannot be hard-deleted (POL-11 / FR-ER)."
        )


class EmergencyStatOrder(BaseUUIDModel):
    """Canonical FR-ER STAT diagnostic, medication, or procedure order linked to downstream modules."""

    objects = NonDeletableErManager()

    stat_order_number = models.CharField(max_length=40)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="er_stat_orders"
    )
    emergency_visit = models.ForeignKey(
        EmergencyVisit, on_delete=models.PROTECT, related_name="stat_orders"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="er_stat_orders"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="er_stat_orders"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="er_stat_orders"
    )
    order_type = models.CharField(max_length=24, choices=ErStatOrderType.choices)
    status = models.CharField(
        max_length=24, choices=ErStatOrderStatus.choices, default=ErStatOrderStatus.ORDERED
    )
    priority = models.CharField(max_length=16, default="stat")
    clinical_indication = models.TextField()
    instructions = models.TextField(blank=True, default="")
    service_code = models.CharField(max_length=60, blank=True, default="")

    billing_exception = models.ForeignKey(
        EmergencyBillingException,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stat_orders",
    )
    billing_bypass_applied = models.BooleanField(default=True)
    billing_charge_status = models.CharField(
        max_length=40, default="deferred_emergency_exception"
    )

    lab_order = models.ForeignKey(
        LabOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_stat_orders",
    )
    imaging_order = models.ForeignKey(
        ImagingOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_stat_orders",
    )
    prescription = models.ForeignKey(
        Prescription,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_stat_orders",
    )

    ordered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ordered_er_stat_orders"
    )
    ordered_at = models.DateTimeField(default=timezone.now)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancelled_er_stat_orders",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "er_stat_orders"
        ordering = ["-ordered_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "stat_order_number"],
                name="uq_er_stat_hospital_number",
            ),
            models.CheckConstraint(
                condition=~Q(clinical_indication=""),
                name="ck_er_stat_indication_nonempty",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="cancelled", cancelled_at__isnull=False, cancelled_by__isnull=False)
                    & ~Q(cancellation_reason="")
                )
                | (~Q(status="cancelled") & Q(cancelled_at__isnull=True)),
                name="ck_er_stat_cancel_meta",
            ),
        ]
        indexes = [
            models.Index(
                fields=["emergency_visit", "order_type", "status"],
                name="idx_er_stat_visit_type",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("EmergencyStatOrder records cannot be hard-deleted (POL-11 / FR-ER).")


class EmergencyReconciliationRecord(BaseUUIDModel):
    """Auditable reconciliation workflow linking temporary ER patient records to permanent UHID."""

    objects = NonDeletableErManager()

    reconciliation_number = models.CharField(max_length=40)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="er_reconciliations"
    )
    emergency_visit = models.ForeignKey(
        EmergencyVisit, on_delete=models.PROTECT, related_name="reconciliation_records"
    )
    temporary_patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="er_reconciliations_as_temp"
    )
    target_patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="er_reconciliations_as_target"
    )
    mode = models.CharField(max_length=32, choices=ErReconciliationMode.choices)
    status = models.CharField(
        max_length=24,
        choices=ErReconciliationDecisionStatus.choices,
        default=ErReconciliationDecisionStatus.PENDING_APPROVAL,
    )
    identity_merge = models.ForeignKey(
        PatientIdentityMerge,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="er_reconciliations",
    )
    verification_method = models.CharField(max_length=80)
    verification_evidence = models.TextField()
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_er_reconciliations",
    )
    requested_at = models.DateTimeField(default=timezone.now)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_er_reconciliations",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    repointed_records_summary = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "er_reconciliations"
        ordering = ["-requested_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "reconciliation_number"],
                name="uq_er_reconcile_hospital_number",
            ),
            models.CheckConstraint(
                condition=~Q(mode=ErReconciliationMode.MERGE_INTO_EXISTING)
                | ~Q(status=ErReconciliationDecisionStatus.EXECUTED)
                | (Q(approved_by__isnull=False) & ~Q(requested_by=F("approved_by"))),
                name="ck_er_reconcile_merge_distinct_actor",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "EmergencyReconciliationRecord records cannot be hard-deleted (POL-11 / FR-ER)."
        )
