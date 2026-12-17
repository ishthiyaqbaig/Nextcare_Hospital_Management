from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile, ServiceCatalog
from apps.appointments.models import DoctorProfile
from apps.beds.models import Bed, BedAllocation
from apps.billing.models import CHARGE_KEY_VALIDATOR
from apps.common.models import BaseUUIDModel
from apps.opd.models import Encounter, OpdAdmissionRecommendation
from apps.patients.models import Patient


class NonDeletableIpdQuerySet(models.QuerySet):
    """Block physical deletion of inpatient clinical and billing ledger records (POL-11 / FR-IPD)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-IPD)."
        )


class NonDeletableIpdManager(models.Manager):
    def get_queryset(self):
        return NonDeletableIpdQuerySet(self.model, using=self._db)


class AdmissionSource(models.TextChoices):
    OPD_RECOMMENDATION = "opd_recommendation", "OPD Admission Recommendation"
    EMERGENCY_REFERRAL = "emergency_referral", "Emergency / Casualty Referral"
    DIRECT_INPATIENT = "direct_inpatient", "Direct Planned Admission"


class AdmissionCategory(models.TextChoices):
    MEDICAL = "medical", "Medical"
    SURGICAL = "surgical", "Surgical"
    ICU = "icu", "Critical Care / ICU"
    MATERNITY = "maternity", "Maternity"
    PEDIATRIC = "pediatric", "Pediatric"
    OBSERVATION = "observation", "Short Stay / Observation"
    ISOLATION = "isolation", "Isolation Care"


class AdmissionStatus(models.TextChoices):
    ADMITTED = "admitted", "Admitted"
    TRANSFER_PENDING = "transfer_pending", "Transfer Pending"
    DISCHARGE_INITIATED = "discharge_initiated", "Discharge Initiated"
    DISCHARGED = "discharged", "Discharged"
    CANCELLED = "cancelled", "Cancelled"


ACTIVE_ADMISSION_STATUSES = (
    AdmissionStatus.ADMITTED,
    AdmissionStatus.TRANSFER_PENDING,
    AdmissionStatus.DISCHARGE_INITIATED,
)


class InsurancePreauthStatus(models.TextChoices):
    NOT_APPLICABLE = "not_applicable", "Not Applicable / Self-Pay"
    PENDING = "pending", "Pre-Auth Pending"
    APPROVED = "approved", "Pre-Auth Approved"
    REJECTED = "rejected", "Pre-Auth Rejected"
    SETTLED = "settled", "Settled"


class DischargeType(models.TextChoices):
    ROUTINE = "routine", "Routine Medical Discharge"
    LAMA = "lama", "Left Against Medical Advice (LAMA)"
    REFERRED = "referred", "Referred to Higher Center"
    ABSCONDED = "absconded", "Absconded"
    EXPIRED = "expired", "Expired"
    TRANSFER_OUT = "transfer_out", "Transferred Out"


class AdmissionTeamRole(models.TextChoices):
    PRIMARY_DOCTOR = "primary_doctor", "Primary Attending Doctor"
    CONSULTING_DOCTOR = "consulting_doctor", "Consulting Specialist"
    DUTY_DOCTOR = "duty_doctor", "Duty Medical Officer"
    PRIMARY_NURSE = "primary_nurse", "Primary Ward Nurse"
    SPECIALTY_CONSULTANT = "specialty_consultant", "Specialty Team Liaison"


class IpdProgressNoteType(models.TextChoices):
    ROUND_NOTE = "round_note", "Doctor Ward Round"
    NURSING_NOTE = "nursing_note", "Inpatient Nursing Note"
    ICU_NOTE = "icu_note", "ICU Clinical Progress"
    CONSULTANT_REVIEW = "consultant_review", "Specialist Consultation Review"
    CLINICAL_PROGRESS = "clinical_progress", "Clinical Progress Note"
    PROCEDURE_NOTE = "procedure_note", "Inpatient Procedure Note"


class InpatientOrderCategory(models.TextChoices):
    LABORATORY = "laboratory", "Laboratory Investigation"
    RADIOLOGY = "radiology", "Radiology / Imaging"
    MEDICATION = "medication", "Inpatient Medication / Pharmacy"
    NURSING_TASK = "nursing_task", "Nursing Care Task"
    ICU_CONSULT = "icu_consult", "ICU Transfer / Consult"
    OT_PROCEDURE = "ot_procedure", "Operation Theatre Procedure"
    MATERNITY_CARE = "maternity_care", "Maternity / Obstetric Care"
    DIETARY = "dietary", "Dietary / Nutrition"
    PHYSIOTHERAPY = "physiotherapy", "Physiotherapy"
    OTHER = "other", "Other Clinical Order"


class InpatientOrderPriority(models.TextChoices):
    ROUTINE = "routine", "Routine"
    URGENT = "urgent", "Urgent"
    STAT = "stat", "STAT / Immediate"


class InpatientOrderStatus(models.TextChoices):
    ORDERED = "ordered", "Ordered"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class IpdChargeType(models.TextChoices):
    BED_DAILY = "bed_daily", "Daily Bed & Room Charge"
    NURSING_CARE = "nursing_care", "Inpatient Nursing Care"
    DOCTOR_VISIT = "doctor_visit", "Inpatient Doctor / Round Fee"
    PROCEDURE = "procedure", "Bedside / Clinical Procedure"
    INPATIENT_ORDER = "inpatient_order", "Inpatient Order Service"
    CONSUMABLE = "consumable", "Inpatient Consumable"
    ADMISSION_FEE = "admission_fee", "IPD Admission Administration Fee"
    OTHER = "other", "Other Approved IPD Charge"


class Admission(BaseUUIDModel):
    """Canonical FR-IPD inpatient episode linked to Patient, Encounter, and BedAllocation."""

    objects = NonDeletableIpdManager()

    admission_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="ipd_admissions"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="ipd_admissions"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="ipd_admissions"
    )
    admission_recommendation = models.OneToOneField(
        OpdAdmissionRecommendation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ipd_admission",
    )
    er_referral_reference = models.CharField(max_length=80, blank=True, default="")
    admission_source = models.CharField(
        max_length=28,
        choices=AdmissionSource.choices,
        default=AdmissionSource.OPD_RECOMMENDATION,
    )
    admission_category = models.CharField(
        max_length=24,
        choices=AdmissionCategory.choices,
        default=AdmissionCategory.MEDICAL,
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="ipd_admissions"
    )
    admitting_doctor = models.ForeignKey(
        DoctorProfile, on_delete=models.PROTECT, related_name="admitted_ipd_cases"
    )
    attending_doctor = models.ForeignKey(
        DoctorProfile, on_delete=models.PROTECT, related_name="attending_ipd_cases"
    )
    current_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="current_ipd_admissions",
    )
    active_bed_allocation = models.ForeignKey(
        BedAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ipd_admissions",
    )
    bed_exception_approved = models.BooleanField(default=False)
    bed_exception_reason = models.CharField(max_length=300, blank=True, default="")
    bed_exception_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_ipd_bed_exceptions",
    )
    insurance_payer_category = models.CharField(max_length=40, default="SELF_PAY")
    insurance_preauth_reference = models.CharField(max_length=80, blank=True, default="")
    insurance_preauth_status = models.CharField(
        max_length=24,
        choices=InsurancePreauthStatus.choices,
        default=InsurancePreauthStatus.NOT_APPLICABLE,
    )
    provisional_diagnosis = models.CharField(max_length=300)
    chief_complaint = models.TextField(blank=True, default="")
    clinical_summary = models.TextField(blank=True, default="")
    isolation_required = models.BooleanField(default=False)
    status = models.CharField(
        max_length=28,
        choices=AdmissionStatus.choices,
        default=AdmissionStatus.ADMITTED,
    )
    admitted_at = models.DateTimeField(default=timezone.now)
    expected_discharge_date = models.DateField(null=True, blank=True)
    discharge_initiated_at = models.DateTimeField(null=True, blank=True)
    discharge_initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="initiated_ipd_discharges",
    )
    discharged_at = models.DateTimeField(null=True, blank=True)
    discharged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="completed_ipd_discharges",
    )
    discharge_type = models.CharField(
        max_length=24,
        choices=DischargeType.choices,
        null=True,
        blank=True,
    )
    discharge_notes = models.TextField(blank=True, default="")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancelled_ipd_admissions",
    )
    cancel_reason = models.CharField(max_length=300, blank=True, default="")
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_ipd_admissions",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_ipd_admissions",
    )

    class Meta:
        db_table = "ipd_admissions"
        ordering = ["-admitted_at", "id"]
        indexes = [
            models.Index(fields=["hospital", "status", "admitted_at"], name="idx_ipd_hosp_stat_adm"),
            models.Index(fields=["department", "status"], name="idx_ipd_dept_status"),
            models.Index(fields=["patient", "status"], name="idx_ipd_patient_status"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["patient"],
                condition=Q(status__in=list(ACTIVE_ADMISSION_STATUSES)),
                name="uq_ipd_single_active_admission_per_patient",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status__in=list(ACTIVE_ADMISSION_STATUSES))
                    | (Q(current_bed__isnull=False) & Q(active_bed_allocation__isnull=False))
                    | (
                        Q(bed_exception_approved=True)
                        & ~Q(bed_exception_reason="")
                        & Q(bed_exception_approved_by__isnull=False)
                    )
                ),
                name="ck_ipd_admission_bed_or_exception",
            ),
            models.CheckConstraint(
                condition=~Q(status=AdmissionStatus.DISCHARGED)
                | (Q(discharged_at__isnull=False) & Q(discharged_by__isnull=False)),
                name="ck_ipd_admission_discharged_meta",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1),
                name="ck_ipd_admission_version_pos",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Admission records cannot be hard-deleted (POL-11 / FR-IPD).")

    def __str__(self) -> str:
        return f"{self.admission_number} ({self.status})"


class AdmissionTeamMember(BaseUUIDModel):
    """Treating clinical team assignments (doctors/nurses) for an inpatient admission."""

    objects = NonDeletableIpdManager()

    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="team_members"
    )
    role_in_team = models.CharField(
        max_length=28,
        choices=AdmissionTeamRole.choices,
        default=AdmissionTeamRole.CONSULTING_DOCTOR,
    )
    doctor_profile = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ipd_team_assignments",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ipd_team_assignments",
    )
    is_primary = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    assigned_at = models.DateTimeField(default=timezone.now)
    removed_at = models.DateTimeField(null=True, blank=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_ipd_team_members",
    )
    notes = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        db_table = "ipd_admission_team_members"
        ordering = ["-is_primary", "assigned_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["admission", "user", "role_in_team"],
                condition=Q(is_active=True),
                name="uq_ipd_active_team_member_role",
            )
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "AdmissionTeamMember records cannot be hard-deleted (POL-11 / FR-IPD)."
        )


class AdmissionProgressNote(BaseUUIDModel):
    """Ward round, nursing progress, and specialty review notes inside FR-IPD."""

    objects = NonDeletableIpdManager()

    note_number = models.CharField(max_length=40, unique=True)
    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="progress_notes"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="ipd_progress_notes"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="ipd_progress_notes"
    )
    note_type = models.CharField(
        max_length=28,
        choices=IpdProgressNoteType.choices,
        default=IpdProgressNoteType.ROUND_NOTE,
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    subjective = models.TextField(blank=True, default="")
    objective = models.TextField(blank=True, default="")
    assessment = models.TextField()
    plan = models.TextField(blank=True, default="")
    vitals_snapshot = models.JSONField(default=dict, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_ipd_progress_notes",
    )
    author_role_code = models.CharField(max_length=30, blank=True, default="")
    emr_clinical_note = models.ForeignKey(
        "emr.ClinicalNote",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ipd_progress_notes",
    )
    is_finalized = models.BooleanField(default=True)

    class Meta:
        db_table = "ipd_progress_notes"
        ordering = ["-recorded_at", "-created_at"]
        indexes = [
            models.Index(fields=["admission", "recorded_at"], name="idx_ipd_note_adm_rec"),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(assessment=""), name="ck_ipd_note_assess_nonblank"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "AdmissionProgressNote records cannot be hard-deleted (POL-11 / FR-IPD)."
        )


class InpatientOrder(BaseUUIDModel):
    """Unified inpatient order tracking with Lab, Radiology, Pharmacy, Nursing, ICU, OT & Maternity links."""

    objects = NonDeletableIpdManager()

    order_number = models.CharField(max_length=40, unique=True)
    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="inpatient_orders"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="inpatient_orders"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="inpatient_orders"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="inpatient_orders"
    )
    order_category = models.CharField(
        max_length=28,
        choices=InpatientOrderCategory.choices,
        default=InpatientOrderCategory.NURSING_TASK,
    )
    priority = models.CharField(
        max_length=16,
        choices=InpatientOrderPriority.choices,
        default=InpatientOrderPriority.ROUTINE,
    )
    status = models.CharField(
        max_length=20,
        choices=InpatientOrderStatus.choices,
        default=InpatientOrderStatus.ORDERED,
    )
    service = models.ForeignKey(
        ServiceCatalog,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inpatient_orders",
    )
    title = models.CharField(max_length=200)
    instructions = models.TextField(blank=True, default="")
    target_specialty_code = models.CharField(max_length=40, blank=True, default="")
    linked_resource_type = models.CharField(max_length=60, blank=True, default="")
    linked_resource_id = models.UUIDField(null=True, blank=True)
    ordered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ordered_ipd_orders",
    )
    ordered_at = models.DateTimeField(default=timezone.now)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="completed_ipd_orders",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancelled_ipd_orders",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        db_table = "ipd_inpatient_orders"
        ordering = ["-ordered_at", "-created_at"]
        indexes = [
            models.Index(fields=["admission", "order_category", "status"], name="idx_ipd_ord_adm_cat"),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(title=""), name="ck_ipd_order_title_nonblank"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("InpatientOrder records cannot be hard-deleted (POL-11 / FR-IPD).")


class AdmissionChargeRecord(BaseUUIDModel):
    """Idempotent IPD charge ledger preventing duplicate daily bed & inpatient service charges."""

    objects = NonDeletableIpdManager()

    admission = models.ForeignKey(
        Admission, on_delete=models.PROTECT, related_name="charge_records"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="ipd_charge_records"
    )
    charge_type = models.CharField(
        max_length=24, choices=IpdChargeType.choices, default=IpdChargeType.BED_DAILY
    )
    charge_date = models.DateField()
    charge_key = models.CharField(max_length=80, validators=[CHARGE_KEY_VALIDATOR])
    service = models.ForeignKey(
        ServiceCatalog, on_delete=models.PROTECT, related_name="ipd_charge_records"
    )
    service_code = models.CharField(max_length=60)
    bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ipd_charge_records",
    )
    inpatient_order = models.ForeignKey(
        InpatientOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="charge_records",
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("1.000"))
    discount_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    description = models.CharField(max_length=240)
    outbox_event_id = models.UUIDField()
    ordered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ordered_ipd_charges",
    )
    is_reversed = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_ipd_charges",
    )

    class Meta:
        db_table = "ipd_charge_records"
        ordering = ["-charge_date", "-created_at"]
        indexes = [
            models.Index(fields=["admission", "charge_date"], name="idx_ipd_chg_adm_date"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["admission", "charge_date", "charge_key"],
                condition=Q(is_reversed=False),
                name="uq_ipd_charge_admission_date_key",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=Decimal("0.000"))
                & Q(discount_amount__gte=Decimal("0.00")),
                name="ck_ipd_charge_qty_disc_valid",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "AdmissionChargeRecord records cannot be hard-deleted (POL-11 / FR-IPD)."
        )


class DischargeSummary(BaseUUIDModel):
    """Canonical finalized inpatient discharge summary linked to Admission & EMR."""

    objects = NonDeletableIpdManager()

    summary_number = models.CharField(max_length=40, unique=True)
    admission = models.OneToOneField(
        Admission, on_delete=models.PROTECT, related_name="discharge_summary"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="ipd_discharge_summaries"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="ipd_discharge_summaries"
    )
    discharge_type = models.CharField(
        max_length=24, choices=DischargeType.choices, default=DischargeType.ROUTINE
    )
    final_diagnosis = models.CharField(max_length=500)
    hospital_course = models.TextField()
    procedures_performed = models.TextField(blank=True, default="")
    discharge_medications_note = models.TextField(blank=True, default="")
    follow_up_instructions = models.TextField(blank=True, default="")
    follow_up_date = models.DateField(null=True, blank=True)
    condition_at_discharge = models.CharField(max_length=200, blank=True, default="Stable")
    emr_clinical_note = models.ForeignKey(
        "emr.ClinicalNote",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ipd_discharge_summaries",
    )
    is_finalized = models.BooleanField(default=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approved_ipd_discharge_summaries",
    )
    approved_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_ipd_discharge_summaries",
    )

    class Meta:
        db_table = "ipd_discharge_summaries"
        ordering = ["-approved_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(final_diagnosis="") & ~Q(hospital_course=""),
                name="ck_ipd_dsum_nonblank",
            )
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "DischargeSummary records cannot be hard-deleted (POL-11 / FR-IPD)."
        )
