import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.administration.models import Department
from apps.appointments.models import Appointment, DoctorProfile, VisitType
from apps.patients.models import Patient


class EncounterDeleteGuardQuerySet(models.QuerySet):
    """Block bulk physical deletion of clinical encounter records."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-OPD)."
        )


class NonDeletableEncounterManager(models.Manager):
    def get_queryset(self):
        return EncounterDeleteGuardQuerySet(self.model, using=self._db)


class EncounterStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"


class ConsultationServiceSnapshotStatus(models.TextChoices):
    CAPTURED = "captured", "Captured"
    UNCONFIGURED = "unconfigured", "Unconfigured"
    LEGACY_UNKNOWN = "legacy_unknown", "Legacy Unknown"


class Encounter(models.Model):
    """Canonical OPD Encounter anchor shared across B3 Check-in, B4 OPD, B5 EMR, and A NUR/RX."""

    objects = NonDeletableEncounterManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    encounter_number = models.CharField(max_length=30, unique=True)
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="encounters",
    )
    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encounter",
    )
    origin_queue_token = models.OneToOneField(
        "appointments.QueueToken",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="walkin_origin_encounter",
    )
    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encounters",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="encounters",
    )
    consultation_service = models.ForeignKey(
        "administration.ServiceCatalog",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="consultation_encounters",
    )
    consultation_service_code = models.CharField(
        max_length=60,
        null=True,
        blank=True,
        default=None,
    )
    consultation_service_name = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        default=None,
    )
    consultation_service_snapshot_status = models.CharField(
        max_length=20,
        choices=ConsultationServiceSnapshotStatus.choices,
        default=ConsultationServiceSnapshotStatus.LEGACY_UNKNOWN,
    )
    consultation_service_snapshot_at = models.DateTimeField(
        null=True,
        blank=True,
        default=None,
    )
    visit_type = models.CharField(
        max_length=30,
        choices=VisitType.choices,
        default=VisitType.NEW,
    )
    status = models.CharField(
        max_length=20,
        choices=EncounterStatus.choices,
        default=EncounterStatus.DRAFT,
    )
    reason = models.CharField(max_length=300, blank=True, default="")
    follow_up = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_encounters",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "encounters"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["patient", "created_at"], name="idx_enc_patient_created"),
            models.Index(
                fields=["department", "status", "created_at"],
                name="idx_enc_dept_status_created",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                name="ck_encounter_consultation_snapshot_invariants",
                condition=(
                    (
                        models.Q(
                            consultation_service_snapshot_status=ConsultationServiceSnapshotStatus.CAPTURED
                        )
                        & models.Q(consultation_service__isnull=False)
                        & models.Q(consultation_service_code__isnull=False)
                        & ~models.Q(consultation_service_code="")
                        & models.Q(consultation_service_name__isnull=False)
                        & ~models.Q(consultation_service_name="")
                        & models.Q(consultation_service_snapshot_at__isnull=False)
                    )
                    | (
                        models.Q(
                            consultation_service_snapshot_status=ConsultationServiceSnapshotStatus.UNCONFIGURED
                        )
                        & models.Q(consultation_service__isnull=True)
                        & models.Q(consultation_service_code__isnull=True)
                        & models.Q(consultation_service_name__isnull=True)
                        & models.Q(consultation_service_snapshot_at__isnull=False)
                    )
                    | (
                        models.Q(
                            consultation_service_snapshot_status=ConsultationServiceSnapshotStatus.LEGACY_UNKNOWN
                        )
                        & models.Q(consultation_service__isnull=True)
                        & models.Q(consultation_service_code__isnull=True)
                        & models.Q(consultation_service_name__isnull=True)
                        & models.Q(consultation_service_snapshot_at__isnull=True)
                    )
                ),
            )
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "Encounter records cannot be hard-deleted (POL-11 / FR-OPD)."
        )

    def __str__(self) -> str:
        return f"{self.encounter_number} ({self.status})"


class ReferralType(models.TextChoices):
    INTERNAL_DEPARTMENT = "internal_department", "Internal Department"
    INTERNAL_DOCTOR = "internal_doctor", "Internal Specialist"
    EXTERNAL = "external", "External Facility / Specialist"


class ReferralUrgency(models.TextChoices):
    ROUTINE = "routine", "Routine"
    URGENT = "urgent", "Urgent"
    EMERGENCY = "emergency", "Emergency"


class ReferralStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    ACCEPTED = "accepted", "Accepted"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class OpdReferral(models.Model):
    """Specialist or facility referral generated within an active OPD consultation (`FR-OPD`)."""

    objects = NonDeletableEncounterManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    referral_number = models.CharField(max_length=32, unique=True)
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        related_name="referrals",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="opd_referrals",
    )
    referring_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="issued_opd_referrals",
    )
    referring_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="outgoing_opd_referrals",
    )
    referral_type = models.CharField(
        max_length=30,
        choices=ReferralType.choices,
        default=ReferralType.INTERNAL_DEPARTMENT,
    )
    target_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_opd_referrals",
    )
    target_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="received_opd_referrals",
    )
    external_specialist_name = models.CharField(max_length=160, blank=True, default="")
    external_facility_name = models.CharField(max_length=200, blank=True, default="")
    urgency = models.CharField(
        max_length=20,
        choices=ReferralUrgency.choices,
        default=ReferralUrgency.ROUTINE,
    )
    reason = models.CharField(max_length=500)
    clinical_summary = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=ReferralStatus.choices,
        default=ReferralStatus.ACTIVE,
    )
    acknowledged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="acknowledged_opd_referrals",
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledgement_note = models.CharField(max_length=300, blank=True, default="")
    cancel_reason = models.CharField(max_length=300, blank=True, default="")
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancelled_opd_referrals",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_opd_referrals",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "opd_referrals"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["encounter", "status"], name="idx_opd_ref_enc_status"),
            models.Index(fields=["target_department", "status"], name="idx_opd_ref_tdept_status"),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(reason=""), name="ck_opd_ref_reason_nonblank"),
            models.CheckConstraint(
                condition=(
                    Q(referral_type=ReferralType.EXTERNAL)
                    & (~Q(external_facility_name="") | ~Q(external_specialist_name=""))
                )
                | (
                    Q(referral_type__in=[ReferralType.INTERNAL_DEPARTMENT, ReferralType.INTERNAL_DOCTOR])
                    & Q(target_department__isnull=False)
                ),
                name="ck_opd_ref_target_required",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("OpdReferral records cannot be hard-deleted (POL-11 / FR-OPD).")


class AdmissionType(models.TextChoices):
    ELECTIVE = "elective", "Elective"
    URGENT = "urgent", "Urgent"
    EMERGENCY = "emergency", "Emergency"
    DAY_CARE = "day_care", "Day Care"


class PreferredWardType(models.TextChoices):
    GENERAL = "general", "General Ward"
    SEMI_PRIVATE = "semi_private", "Semi-Private"
    PRIVATE = "private", "Private Room"
    ICU = "icu", "ICU / High Dependency"
    ISOLATION = "isolation", "Isolation"
    MATERNITY = "maternity", "Maternity"


class AdmissionRecommendationStatus(models.TextChoices):
    RECOMMENDED = "recommended", "Recommended"
    IPD_ACKNOWLEDGED = "ipd_acknowledged", "IPD Acknowledged"
    ADMITTED = "admitted", "Admitted"
    CANCELLED = "cancelled", "Cancelled"


ACTIVE_ADMISSION_REC_STATUSES = (
    AdmissionRecommendationStatus.RECOMMENDED,
    AdmissionRecommendationStatus.IPD_ACKNOWLEDGED,
    AdmissionRecommendationStatus.ADMITTED,
)


class OpdAdmissionRecommendation(models.Model):
    """OPD-to-IPD admission recommendation with single active recommendation guard (`FR-OPD`)."""

    objects = NonDeletableEncounterManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recommendation_number = models.CharField(max_length=32, unique=True)
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        related_name="admission_recommendations",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="opd_admission_recommendations",
    )
    recommended_by_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="opd_admission_recommendations",
    )
    originating_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="originated_admission_recommendations",
    )
    recommended_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="target_admission_recommendations",
    )
    admission_type = models.CharField(
        max_length=20,
        choices=AdmissionType.choices,
        default=AdmissionType.ELECTIVE,
    )
    preferred_ward_type = models.CharField(
        max_length=20,
        choices=PreferredWardType.choices,
        default=PreferredWardType.GENERAL,
    )
    provisional_diagnosis = models.CharField(max_length=300)
    clinical_indication = models.TextField()
    estimated_length_of_stay_days = models.PositiveSmallIntegerField(null=True, blank=True)
    isolation_required = models.BooleanField(default=False)
    status = models.CharField(
        max_length=24,
        choices=AdmissionRecommendationStatus.choices,
        default=AdmissionRecommendationStatus.RECOMMENDED,
    )
    cancel_reason = models.CharField(max_length=300, blank=True, default="")
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancelled_opd_admission_recommendations",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_opd_admission_recommendations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "opd_admission_recommendations"
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["encounter"],
                condition=Q(status__in=ACTIVE_ADMISSION_REC_STATUSES),
                name="uq_opd_adm_rec_active_encounter",
            ),
            models.CheckConstraint(
                condition=~Q(provisional_diagnosis="") & ~Q(clinical_indication=""),
                name="ck_opd_adm_rec_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "OpdAdmissionRecommendation records cannot be hard-deleted (POL-11 / FR-OPD)."
        )


class CertificateType(models.TextChoices):
    SICK_LEAVE = "sick_leave", "Medical / Sick Leave Certificate"
    FITNESS = "fitness", "Medical Fitness Certificate"
    ATTENDANCE = "attendance", "OPD Attendance Certificate"
    MEDICAL_UNFITNESS = "medical_unfitness", "Medical Unfitness / Rest Certificate"


class CertificateStatus(models.TextChoices):
    ISSUED = "issued", "Issued"
    CANCELLED = "cancelled", "Cancelled"


class OpdMedicalCertificate(models.Model):
    """Printable, snapshot-backed medical certificate linked to an OPD Encounter (`FR-OPD`)."""

    objects = NonDeletableEncounterManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    certificate_number = models.CharField(max_length=32, unique=True)
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        related_name="medical_certificates",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="opd_medical_certificates",
    )
    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="issued_opd_certificates",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="opd_certificates",
    )
    certificate_type = models.CharField(
        max_length=24,
        choices=CertificateType.choices,
        default=CertificateType.SICK_LEAVE,
    )
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)
    rest_days = models.PositiveSmallIntegerField(null=True, blank=True)
    fitness_status = models.CharField(max_length=160, blank=True, default="")
    clinical_remarks = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=CertificateStatus.choices,
        default=CertificateStatus.ISSUED,
    )
    doctor_name_snapshot = models.CharField(max_length=200)
    doctor_registration_snapshot = models.CharField(max_length=80, blank=True, default="")
    department_name_snapshot = models.CharField(max_length=160)
    issued_at = models.DateTimeField(default=timezone.now)
    cancel_reason = models.CharField(max_length=300, blank=True, default="")
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancelled_opd_certificates",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_opd_certificates",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "opd_medical_certificates"
        ordering = ["-issued_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(valid_to__isnull=True) | Q(valid_to__gte=F("valid_from")),
                name="ck_opd_cert_valid_range",
            ),
            models.CheckConstraint(
                condition=~Q(clinical_remarks=""),
                name="ck_opd_cert_remarks_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "OpdMedicalCertificate records cannot be hard-deleted (POL-11 / FR-OPD)."
        )


class FollowUpPlanStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class OpdFollowUpPlan(models.Model):
    """Structured follow-up schedule & warning-sign guidance anchored to Encounter (`FR-OPD`)."""

    objects = NonDeletableEncounterManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    encounter = models.OneToOneField(
        Encounter,
        on_delete=models.PROTECT,
        related_name="follow_up_plan",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="opd_follow_up_plans",
    )
    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="opd_follow_up_plans",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="opd_follow_up_plans",
    )
    follow_up_date = models.DateField()
    follow_up_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="scheduled_follow_up_plans",
    )
    instructions = models.TextField()
    warning_signs = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=FollowUpPlanStatus.choices,
        default=FollowUpPlanStatus.SCHEDULED,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_opd_follow_up_plans",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_opd_follow_up_plans",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "opd_follow_up_plans"
        ordering = ["follow_up_date", "-updated_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(instructions=""),
                name="ck_opd_followup_instructions_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "OpdFollowUpPlan records cannot be hard-deleted (POL-11 / FR-OPD)."
        )
