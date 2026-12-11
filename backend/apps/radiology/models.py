"""FR-RAD's clinical records.  Final reports are versioned, never overwritten."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile, ServiceCatalog
from apps.common.models import BaseUUIDModel
from apps.opd.models import Encounter
from apps.patients.models import Patient


class ImagingPriority(models.TextChoices):
    ROUTINE = "routine", "Routine"
    URGENT = "urgent", "Urgent"
    STAT = "stat", "STAT"


class ImagingOrderStatus(models.TextChoices):
    ORDERED = "ordered", "Ordered"
    SCHEDULED = "scheduled", "Scheduled"
    PREPARED = "prepared", "Prepared"
    IN_PROGRESS = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"
    REPORTED = "reported", "Reported"
    APPROVED = "approved", "Approved"
    RELEASED = "released", "Released"
    CANCELLED = "cancelled", "Cancelled"


class ImagingReportStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    APPROVED = "approved", "Approved"
    RELEASED = "released", "Released"
    SUPERSEDED = "superseded", "Superseded"


class AttachmentStatus(models.TextChoices):
    QUARANTINED = "quarantined", "Quarantined"
    SAFE = "safe", "Safe"
    REJECTED = "rejected", "Rejected"


class ImagingModality(BaseUUIDModel):
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="imaging_modalities"
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_imaging_modalities",
    )

    class Meta:
        db_table = "rad_modalities"
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "code"], name="uq_rad_modality_hospital_code"
            )
        ]
        ordering = ["code"]


class ImagingProcedure(BaseUUIDModel):
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="imaging_procedures"
    )
    modality = models.ForeignKey(
        ImagingModality, on_delete=models.PROTECT, related_name="procedures"
    )
    service = models.ForeignKey(
        ServiceCatalog, on_delete=models.PROTECT, related_name="imaging_procedures"
    )
    code = models.CharField(max_length=60)
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    preparation_instructions = models.TextField(blank=True, default="")
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_imaging_procedures",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_imaging_procedures",
    )

    class Meta:
        db_table = "rad_procedures"
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "code"], name="uq_rad_procedure_hospital_code"
            ),
            models.CheckConstraint(
                condition=Q(duration_minutes__isnull=True) | Q(duration_minutes__gt=0),
                name="ck_rad_proc_duration_positive",
            ),
        ]
        ordering = ["code"]

    def clean(self):
        if self.modality_id and self.modality.hospital_id != self.hospital_id:
            raise ValidationError(
                {"modality": "Modality must belong to the same hospital."}
            )


class ImagingOrder(BaseUUIDModel):
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="imaging_orders"
    )
    order_number = models.CharField(max_length=40)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="imaging_orders"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="imaging_orders"
    )
    procedure = models.ForeignKey(
        ImagingProcedure, on_delete=models.PROTECT, related_name="orders"
    )
    ordered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ordered_imaging",
    )
    ordering_department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="requested_imaging"
    )
    radiology_department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="received_imaging"
    )
    priority = models.CharField(
        max_length=20, choices=ImagingPriority.choices, default=ImagingPriority.ROUTINE
    )
    status = models.CharField(
        max_length=20,
        choices=ImagingOrderStatus.choices,
        default=ImagingOrderStatus.ORDERED,
    )
    clinical_indication = models.TextField()
    instructions = models.TextField(blank=True, default="")
    scheduled_for = models.DateTimeField(null=True, blank=True)
    preparation_status = models.CharField(max_length=16, default="pending")
    preparation_notes = models.TextField(blank=True, default="")
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="completed_imaging",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="cancelled_imaging",
    )
    cancellation_reason = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(max_length=120)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_imaging_orders",
    )

    class Meta:
        db_table = "rad_orders"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "order_number"], name="uq_rad_order_hospital_number"
            ),
            models.UniqueConstraint(
                fields=["hospital", "idempotency_key"],
                name="uq_rad_order_hospital_idempotency",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="cancelled", cancelled_at__isnull=False)
                    & ~Q(cancellation_reason="")
                )
                | (~Q(status="cancelled") & Q(cancelled_at__isnull=True)),
                name="ck_rad_cancel_metadata",
            ),
        ]
        indexes = [
            models.Index(
                fields=["hospital", "radiology_department", "status", "scheduled_for"],
                name="idx_rad_worklist",
            )
        ]

    def clean(self):
        if self.patient_id and self.patient.hospital_id != self.hospital_id:
            raise ValidationError({"patient": "Patient must belong to this hospital."})
        if self.encounter_id and (
            self.encounter.patient_id != self.patient_id
            or self.encounter.department.hospital_id != self.hospital_id
        ):
            raise ValidationError(
                {"encounter": "Encounter must match patient and hospital."}
            )
        if self.procedure_id and self.procedure.hospital_id != self.hospital_id:
            raise ValidationError(
                {"procedure": "Procedure must belong to this hospital."}
            )


class ImagingOrderEvent(BaseUUIDModel):
    order = models.ForeignKey(
        ImagingOrder, on_delete=models.PROTECT, related_name="events"
    )
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status = models.CharField(max_length=20, choices=ImagingOrderStatus.choices)
    reason = models.TextField(blank=True, default="")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    occurred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "rad_order_events"
        ordering = ["occurred_at", "id"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Radiology lifecycle events are append-only.")
        return super().save(*args, **kwargs)


class ImagingReport(BaseUUIDModel):
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="imaging_reports"
    )
    order = models.OneToOneField(
        ImagingOrder, on_delete=models.PROTECT, related_name="report"
    )
    report_number = models.CharField(max_length=40, unique=True)
    status = models.CharField(
        max_length=20,
        choices=ImagingReportStatus.choices,
        default=ImagingReportStatus.DRAFT,
    )
    current_version = models.PositiveIntegerField(default=1)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="approved_imaging_reports",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="released_imaging_reports",
    )
    released_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_imaging_reports",
    )

    class Meta:
        db_table = "rad_reports"
        ordering = ["-created_at"]


class ImagingReportVersion(BaseUUIDModel):
    report = models.ForeignKey(
        ImagingReport, on_delete=models.PROTECT, related_name="versions"
    )
    version = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20,
        choices=ImagingReportStatus.choices,
        default=ImagingReportStatus.DRAFT,
    )
    technique = models.TextField(blank=True, default="")
    findings = models.TextField()
    impression = models.TextField()
    recommendations = models.TextField(blank=True, default="")
    amendment_reason = models.TextField(blank=True, default="")
    authored_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_imaging_reports",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="approved_imaging_versions",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rad_report_versions"
        constraints = [
            models.UniqueConstraint(
                fields=["report", "version"], name="uq_rad_report_version"
            )
        ]
        ordering = ["-version"]


class ImagingAttachment(BaseUUIDModel):
    """Metadata only; actual bytes remain private and quarantined until an external scanner clears them."""

    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="imaging_attachments"
    )
    order = models.ForeignKey(
        ImagingOrder, on_delete=models.PROTECT, related_name="attachments"
    )
    report = models.ForeignKey(
        ImagingReport,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="attachments",
    )
    storage_key = models.CharField(max_length=500, unique=True)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    byte_size = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    status = models.CharField(
        max_length=20,
        choices=AttachmentStatus.choices,
        default=AttachmentStatus.QUARANTINED,
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_imaging_attachments",
    )
    scanned_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rad_attachments"
        indexes = [
            models.Index(
                fields=["hospital", "order", "status"], name="idx_rad_attachment_access"
            )
        ]
