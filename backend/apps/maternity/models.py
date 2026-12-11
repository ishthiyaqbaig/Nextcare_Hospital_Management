from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile, ServiceCatalog
from apps.appointments.models import DoctorProfile
from apps.beds.models import Bed, BedAllocation
from apps.billing.models import CHARGE_KEY_VALIDATOR
from apps.blood_bank.models import BloodRequest
from apps.common.models import BaseUUIDModel
from apps.emr.models import ClinicalNote
from apps.ipd.models import Admission, AdmissionProgressNote
from apps.nursing.models import NursingAssessment
from apps.opd.models import Encounter
from apps.patients.models import BloodGroup, Patient, PatientGuardian, SexAtRegistration


class NonDeletableMaternityQuerySet(models.QuerySet):
    """Block physical deletion of FR-MAT maternal, delivery, and newborn records (POL-11)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-MAT)."
        )


class NonDeletableMaternityManager(models.Manager):
    def get_queryset(self):
        return NonDeletableMaternityQuerySet(self.model, using=self._db)


class MaternityRiskCategory(models.TextChoices):
    LOW_RISK = "low_risk", "Low Risk Pregnancy"
    MODERATE_RISK = "moderate_risk", "Moderate Risk Pregnancy"
    HIGH_RISK = "high_risk", "High Risk Pregnancy"
    CRITICAL = "critical", "Critical Obstetric Escalation"


class MaternityEpisodeStatus(models.TextChoices):
    ANTENATAL_ADMITTED = "antenatal_admitted", "Antenatal Admitted"
    IN_LABOUR = "in_labour", "In Labour / Delivery Room"
    DELIVERED_POSTNATAL = "delivered_postnatal", "Delivered / Postnatal Care"
    DISCHARGED = "discharged", "Discharged"
    REFERRED_OUT = "referred_out", "Referred to Higher Center"
    CANCELLED = "cancelled", "Cancelled"


ACTIVE_MATERNITY_EPISODE_STATUSES = (
    MaternityEpisodeStatus.ANTENATAL_ADMITTED,
    MaternityEpisodeStatus.IN_LABOUR,
    MaternityEpisodeStatus.DELIVERED_POSTNATAL,
)

TERMINAL_MATERNITY_EPISODE_STATUSES = (
    MaternityEpisodeStatus.DISCHARGED,
    MaternityEpisodeStatus.REFERRED_OUT,
    MaternityEpisodeStatus.CANCELLED,
)


class MaternalRhStatus(models.TextChoices):
    POSITIVE = "positive", "Rh Positive"
    NEGATIVE = "negative", "Rh Negative"
    UNKNOWN = "unknown", "Unknown / Pending Grouping"


class LabourOnsetType(models.TextChoices):
    SPONTANEOUS = "spontaneous", "Spontaneous Onset"
    INDUCED = "induced", "Induced Labour"
    ELECTIVE_CAESAREAN = "elective_caesarean", "Elective Caesarean Section"
    EMERGENCY_CAESAREAN = "emergency_caesarean", "Emergency Caesarean Section"
    PRECIPITATE = "precipitate", "Precipitate Labour"


class DeliveryMode(models.TextChoices):
    NORMAL_VAGINAL = "normal_vaginal", "Normal Vaginal Delivery (NVD)"
    ASSISTED_VAGINAL_VACUUM = "assisted_vaginal_vacuum", "Assisted Vaginal (Vacuum)"
    ASSISTED_VAGINAL_FORCEPS = "assisted_vaginal_forceps", "Assisted Vaginal (Forceps)"
    LSCS_ELECTIVE = "lscs_elective", "Elective LSCS"
    LSCS_EMERGENCY = "lscs_emergency", "Emergency LSCS"
    VBAC = "vbac", "Vaginal Birth After Caesarean (VBAC)"


class MaternalDeliveryOutcome(models.TextChoices):
    STABLE = "stable", "Maternal Condition Stable"
    POSTPARTUM_HEMORRHAGE = "postpartum_hemorrhage", "Postpartum Hemorrhage (PPH)"
    PREECLAMPSIA_ESCALATION = "preeclampsia_escalation", "Severe Pre-eclampsia / Eclampsia"
    ICU_TRANSFER_NEEDED = "icu_transfer_needed", "Maternal Critical / ICU Transfer Indicated"
    EXPIRED = "expired", "Maternal Mortality"


class NewbornDeliveryOutcome(models.TextChoices):
    LIVE_BIRTH = "live_birth", "Live Birth"
    STILLBIRTH_FRESH = "stillbirth_fresh", "Fresh Stillbirth"
    STILLBIRTH_MACERATED = "stillbirth_macerated", "Macerated Stillbirth"
    NEONATAL_RESUSCITATION_REQUIRED = (
        "neonatal_resuscitation_required",
        "Live Birth Requiring Resuscitation",
    )


class NewbornCareStatus(models.TextChoices):
    ROOMING_IN_STABLE = "rooming_in_stable", "Rooming-In with Mother (Stable)"
    OBSERVATION_NURSERY = "observation_nursery", "Neonatal Observation Nursery"
    NICU_ADMITTED = "nicu_admitted", "NICU Admitted"
    DISCHARGED = "discharged", "Discharged with Mother / Follow-Up"
    REFERRED_OUT = "referred_out", "Referred to Higher Neonatal Center"
    EXPIRED = "expired", "Neonatal Mortality"


class NewbornFeedingMethod(models.TextChoices):
    BREASTFEEDING = "breastfeeding", "Exclusive Breastfeeding"
    EXPRESSED_BREASTMILK = "expressed_breastmilk", "Expressed Breast Milk"
    FORMULA_MEDICALLY_INDICATED = (
        "formula_medically_indicated",
        "Formula (Medically Indicated)",
    )
    NPO_NICU = "npo_nicu", "Nil Per Oral / NICU Support"


class PostnatalSubjectType(models.TextChoices):
    MATERNAL = "maternal", "Maternal Postnatal Assessment"
    NEWBORN = "newborn", "Newborn Assessment"


class MaternityBloodIndication(models.TextChoices):
    PPH = "pph", "Postpartum Hemorrhage / Active Bleeding"
    PLACENTA_PREVIA = "placenta_previa", "Placenta Previa / Abruption"
    ANAEMIA_SEVERE = "anaemia_severe", "Severe Maternal Anaemia"
    SURGICAL_STANDBY = "surgical_standby", "LSCS / Operative Blood Standby"
    OTHER = "other", "Other Obstetric Indication"


class MaternityEpisode(BaseUUIDModel):
    """Canonical FR-MAT maternal admission and antenatal context anchored to IPD Admission."""

    objects = NonDeletableMaternityManager()

    episode_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="maternity_episodes"
    )
    mother_patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="maternity_episodes"
    )
    admission = models.OneToOneField(
        Admission, on_delete=models.PROTECT, related_name="maternity_episode"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="maternity_episodes"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="maternity_episodes"
    )
    attending_obstetrician = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="obstetric_maternity_episodes",
    )
    current_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="current_maternity_episodes",
    )
    active_bed_allocation = models.ForeignKey(
        BedAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="maternity_episodes",
    )
    gravida = models.PositiveSmallIntegerField(default=1)
    para = models.PositiveSmallIntegerField(default=0)
    living_children = models.PositiveSmallIntegerField(default=0)
    abortions = models.PositiveSmallIntegerField(default=0)
    lmp_date = models.DateField(null=True, blank=True)
    edd_date = models.DateField(null=True, blank=True)
    gestational_age_weeks = models.PositiveSmallIntegerField(null=True, blank=True)
    gestational_age_days = models.PositiveSmallIntegerField(null=True, blank=True)
    fetus_count_expected = models.PositiveSmallIntegerField(default=1)
    presentation = models.CharField(max_length=60, blank=True, default="")
    maternal_blood_group = models.CharField(
        max_length=5, choices=BloodGroup.choices, null=True, blank=True
    )
    rh_status = models.CharField(
        max_length=16, choices=MaternalRhStatus.choices, default=MaternalRhStatus.UNKNOWN
    )
    risk_category = models.CharField(
        max_length=24,
        choices=MaternityRiskCategory.choices,
        default=MaternityRiskCategory.LOW_RISK,
    )
    high_risk_factors = models.TextField(blank=True, default="")
    antenatal_notes = models.TextField(blank=True, default="")
    admission_indication = models.CharField(max_length=300)
    status = models.CharField(
        max_length=24,
        choices=MaternityEpisodeStatus.choices,
        default=MaternityEpisodeStatus.ANTENATAL_ADMITTED,
    )
    admitted_at = models.DateTimeField(default=timezone.now)
    labour_started_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    discharged_at = models.DateTimeField(null=True, blank=True)
    discharge_notes = models.TextField(blank=True, default="")
    follow_up_date = models.DateField(null=True, blank=True)
    discharged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="discharged_maternity_episodes",
    )
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_maternity_episodes",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_maternity_episodes",
    )

    class Meta:
        db_table = "maternity_episodes"
        ordering = ["-admitted_at", "-created_at"]
        indexes = [
            models.Index(
                fields=["hospital", "status", "admitted_at"],
                name="idx_mat_ep_hosp_stat_adm",
            ),
            models.Index(
                fields=["department", "status"], name="idx_mat_ep_dept_stat"
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["mother_patient"],
                condition=Q(status__in=list(ACTIVE_MATERNITY_EPISODE_STATUSES)),
                name="uq_mat_active_episode_per_mother",
            ),
            models.CheckConstraint(
                condition=Q(gravida__gte=1) & Q(fetus_count_expected__gte=1),
                name="ck_mat_ep_gravida_fetus_pos",
            ),
            models.CheckConstraint(
                condition=~Q(admission_indication=""),
                name="ck_mat_ep_indication_nonblank",
            ),
            models.CheckConstraint(
                condition=Q(gestational_age_weeks__isnull=True)
                | (Q(gestational_age_weeks__gte=0) & Q(gestational_age_weeks__lte=45)),
                name="ck_mat_ep_ga_weeks_range",
            ),
            models.CheckConstraint(
                condition=Q(gestational_age_days__isnull=True)
                | (Q(gestational_age_days__gte=0) & Q(gestational_age_days__lte=6)),
                name="ck_mat_ep_ga_days_range",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "MaternityEpisode records cannot be hard-deleted (POL-11 / FR-MAT)."
        )

    def __str__(self) -> str:
        return f"{self.episode_number} ({self.status})"


class LabourDeliveryRecord(BaseUUIDModel):
    """Intrapartum labour progression & maternal delivery record synced to IPD/EMR."""

    objects = NonDeletableMaternityManager()

    delivery_number = models.CharField(max_length=40, unique=True)
    episode = models.OneToOneField(
        MaternityEpisode, on_delete=models.PROTECT, related_name="labour_record"
    )
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="maternity_deliveries"
    )
    mother_patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="labour_deliveries"
    )
    labour_onset_type = models.CharField(
        max_length=28,
        choices=LabourOnsetType.choices,
        default=LabourOnsetType.SPONTANEOUS,
    )
    labour_started_at = models.DateTimeField(default=timezone.now)
    membranes_ruptured_at = models.DateTimeField(null=True, blank=True)
    full_dilation_at = models.DateTimeField(null=True, blank=True)
    delivery_completed_at = models.DateTimeField(null=True, blank=True)
    delivery_mode = models.CharField(
        max_length=32, choices=DeliveryMode.choices, null=True, blank=True
    )
    partogram_summary = models.JSONField(default=dict, blank=True)
    oxytocin_used = models.BooleanField(default=False)
    analgesia_type = models.CharField(max_length=80, blank=True, default="")
    episiotomy_performed = models.BooleanField(default=False)
    estimated_blood_loss_ml = models.PositiveIntegerField(null=True, blank=True)
    placenta_delivered_complete = models.BooleanField(default=True)
    third_stage_notes = models.TextField(blank=True, default="")
    maternal_outcome = models.CharField(
        max_length=32,
        choices=MaternalDeliveryOutcome.choices,
        default=MaternalDeliveryOutcome.STABLE,
    )
    delivered_by = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="attended_deliveries",
    )
    assisted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assisted_deliveries",
    )
    emr_clinical_note = models.ForeignKey(
        ClinicalNote,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="maternity_deliveries",
    )
    ipd_progress_note = models.ForeignKey(
        AdmissionProgressNote,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="maternity_deliveries",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_labour_deliveries",
    )

    class Meta:
        db_table = "maternity_labour_deliveries"
        ordering = ["-labour_started_at", "-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "LabourDeliveryRecord cannot be hard-deleted (POL-11 / FR-MAT)."
        )


class NewbornRecord(BaseUUIDModel):
    """Delivery outcome and newborn clinical record 1:1 linked to canonical Patient UHID & mother."""

    objects = NonDeletableMaternityManager()

    newborn_record_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="newborn_records"
    )
    episode = models.ForeignKey(
        MaternityEpisode, on_delete=models.PROTECT, related_name="newborns"
    )
    labour_record = models.ForeignKey(
        LabourDeliveryRecord,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="newborns",
    )
    mother_patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="delivered_newborns"
    )
    newborn_patient = models.OneToOneField(
        Patient, on_delete=models.PROTECT, related_name="birth_record"
    )
    newborn_encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="newborn_records"
    )
    mother_guardian_record = models.ForeignKey(
        PatientGuardian,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="newborn_birth_links",
    )
    birth_order = models.PositiveSmallIntegerField(default=1)
    plurality_total = models.PositiveSmallIntegerField(default=1)
    delivery_outcome = models.CharField(
        max_length=40,
        choices=NewbornDeliveryOutcome.choices,
        default=NewbornDeliveryOutcome.LIVE_BIRTH,
    )
    sex = models.CharField(
        max_length=20,
        choices=SexAtRegistration.choices,
        default=SexAtRegistration.UNSPECIFIED,
    )
    delivered_at = models.DateTimeField(default=timezone.now)
    birth_weight_grams = models.PositiveIntegerField(null=True, blank=True)
    birth_length_cm = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True
    )
    head_circumference_cm = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True
    )
    apgar_1_min = models.PositiveSmallIntegerField(null=True, blank=True)
    apgar_5_min = models.PositiveSmallIntegerField(null=True, blank=True)
    resuscitation_notes = models.TextField(blank=True, default="")
    congenital_anomalies_notes = models.TextField(blank=True, default="")
    vitamin_k_given = models.BooleanField(default=False)
    bcg_given = models.BooleanField(default=False)
    opv_zero_given = models.BooleanField(default=False)
    hep_b_zero_given = models.BooleanField(default=False)
    feeding_initiated = models.CharField(
        max_length=32,
        choices=NewbornFeedingMethod.choices,
        default=NewbornFeedingMethod.BREASTFEEDING,
    )
    crib_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="newborn_crib_records",
    )
    crib_allocation = models.ForeignKey(
        BedAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="newborn_records",
    )
    care_status = models.CharField(
        max_length=32,
        choices=NewbornCareStatus.choices,
        default=NewbornCareStatus.ROOMING_IN_STABLE,
    )
    discharge_notes = models.TextField(blank=True, default="")
    follow_up_date = models.DateField(null=True, blank=True)
    discharged_at = models.DateTimeField(null=True, blank=True)
    discharged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="discharged_newborns",
    )
    emr_clinical_note = models.ForeignKey(
        ClinicalNote,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="newborn_records",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_newborns",
    )
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "maternity_newborn_records"
        ordering = ["birth_order", "-delivered_at"]
        indexes = [
            models.Index(
                fields=["mother_patient", "delivered_at"],
                name="idx_mat_nb_mother_time",
            ),
            models.Index(
                fields=["hospital", "care_status"], name="idx_mat_nb_hosp_stat"
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["episode", "birth_order"],
                name="uq_mat_newborn_episode_birth_order",
            ),
            models.CheckConstraint(
                condition=Q(birth_order__gte=1) & Q(plurality_total__gte=F("birth_order")),
                name="ck_mat_nb_birth_order_valid",
            ),
            models.CheckConstraint(
                condition=Q(apgar_1_min__isnull=True)
                | (Q(apgar_1_min__gte=0) & Q(apgar_1_min__lte=10)),
                name="ck_mat_nb_apgar_1_range",
            ),
            models.CheckConstraint(
                condition=Q(apgar_5_min__isnull=True)
                | (Q(apgar_5_min__gte=0) & Q(apgar_5_min__lte=10)),
                name="ck_mat_nb_apgar_5_range",
            ),
            models.CheckConstraint(
                condition=Q(birth_weight_grams__isnull=True)
                | (Q(birth_weight_grams__gte=200) & Q(birth_weight_grams__lte=8000)),
                name="ck_mat_nb_weight_range",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "NewbornRecord cannot be hard-deleted (POL-11 / FR-MAT)."
        )

    def __str__(self) -> str:
        return f"{self.newborn_record_number} -> {self.newborn_patient.uhid}"


class MaternityPostnatalCheck(BaseUUIDModel):
    """Postnatal clinical check for mother or newborn, optionally synced to NursingAssessment."""

    objects = NonDeletableMaternityManager()

    check_number = models.CharField(max_length=40, unique=True)
    episode = models.ForeignKey(
        MaternityEpisode, on_delete=models.PROTECT, related_name="postnatal_checks"
    )
    newborn = models.ForeignKey(
        NewbornRecord,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="postnatal_checks",
    )
    subject_type = models.CharField(
        max_length=16,
        choices=PostnatalSubjectType.choices,
        default=PostnatalSubjectType.MATERNAL,
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    temperature_c = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    pulse_bpm = models.PositiveSmallIntegerField(null=True, blank=True)
    respiratory_rate = models.PositiveSmallIntegerField(null=True, blank=True)
    systolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    diastolic_bp_mmhg = models.PositiveSmallIntegerField(null=True, blank=True)
    spo2_percent = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    fundus_status = models.CharField(max_length=120, blank=True, default="")
    lochia_status = models.CharField(max_length=120, blank=True, default="")
    wound_status = models.CharField(max_length=120, blank=True, default="")
    newborn_jaundice_checked = models.BooleanField(default=False)
    newborn_cord_clean = models.BooleanField(default=True)
    feeding_adequacy_notes = models.TextField(blank=True, default="")
    clinical_observations = models.TextField(blank=True, default="")
    escalation_needed = models.BooleanField(default=False)
    nursing_assessment = models.ForeignKey(
        NursingAssessment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="maternity_postnatal_checks",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_maternity_postnatal_checks",
    )

    class Meta:
        db_table = "maternity_postnatal_checks"
        ordering = ["-recorded_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(subject_type=PostnatalSubjectType.MATERNAL, newborn__isnull=True)
                    | Q(subject_type=PostnatalSubjectType.NEWBORN, newborn__isnull=False)
                ),
                name="ck_mat_pn_subject_newborn_match",
            )
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "MaternityPostnatalCheck cannot be hard-deleted (POL-11 / FR-MAT)."
        )


class MaternityBillingTrace(BaseUUIDModel):
    """Idempotent maternity & newborn billing trace linked to IPD/billing outbox."""

    objects = NonDeletableMaternityManager()

    episode = models.ForeignKey(
        MaternityEpisode, on_delete=models.PROTECT, related_name="billing_traces"
    )
    newborn = models.ForeignKey(
        NewbornRecord,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="billing_traces",
    )
    charge_key = models.CharField(max_length=80, validators=[CHARGE_KEY_VALIDATOR])
    service = models.ForeignKey(
        ServiceCatalog, on_delete=models.PROTECT, related_name="maternity_billing_traces"
    )
    quantity = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal("1.000")
    )
    description = models.CharField(max_length=240)
    outbox_event_id = models.UUIDField()
    ordered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ordered_maternity_charges",
    )

    class Meta:
        db_table = "maternity_billing_traces"
        constraints = [
            models.UniqueConstraint(
                fields=["episode", "charge_key"],
                name="uq_mat_episode_charge_key",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=Decimal("0")),
                name="ck_mat_charge_qty_pos",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "MaternityBillingTrace cannot be hard-deleted (POL-11 / FR-MAT)."
        )


class MaternityBloodBankLink(BaseUUIDModel):
    """Traceable link between MaternityEpisode and FR-BBK BloodRequest intake."""

    objects = NonDeletableMaternityManager()

    episode = models.ForeignKey(
        MaternityEpisode, on_delete=models.PROTECT, related_name="blood_requests"
    )
    blood_request = models.OneToOneField(
        BloodRequest, on_delete=models.PROTECT, related_name="maternity_link"
    )
    indication_category = models.CharField(
        max_length=30,
        choices=MaternityBloodIndication.choices,
        default=MaternityBloodIndication.OTHER,
    )
    notes = models.TextField(blank=True, default="")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="maternity_blood_requests",
    )

    class Meta:
        db_table = "maternity_blood_bank_links"
        ordering = ["-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "MaternityBloodBankLink cannot be hard-deleted (POL-11 / FR-MAT)."
        )
