import uuid

from django.conf import settings
from django.db import models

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
