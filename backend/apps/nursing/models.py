import uuid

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
