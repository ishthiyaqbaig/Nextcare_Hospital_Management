from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.administration.models import (
    Department,
    HospitalProfile,
    ServiceCatalog,
    Tariff,
)
from apps.appointments.models import Appointment, DoctorProfile
from apps.common.models import BaseUUIDModel
from apps.opd.models import Encounter
from apps.patients.models import Patient, PatientConsent


class NonDeletableTelQuerySet(models.QuerySet):
    """Block bulk hard deletion of auditable FR-TEL telemedicine records (POL-11)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-TEL)."
        )


class NonDeletableTelManager(models.Manager):
    def get_queryset(self):
        return NonDeletableTelQuerySet(self.model, using=self._db)


class TelemedicineBookingMode(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled Counter / Staff Booking"
    PORTAL_REQUESTED = "portal_requested", "Patient Portal Request"
    ASSISTED_RURAL = "assisted_rural", "Assisted Rural Intake (FR-RUR)"


class TelemedicineModality(models.TextChoices):
    VIDEO = "video", "Video Consultation"
    AUDIO_FALLBACK = "audio_fallback", "Audio / Low-Bandwidth Fallback"


class TelemedicineConsultationStatus(models.TextChoices):
    REQUESTED = "requested", "Requested (Pending Approval)"
    CONFIRMED = "confirmed", "Confirmed"
    READY = "ready", "Ready for Session"
    IN_SESSION = "in_session", "In Live Session"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
    NO_SHOW = "no_show", "No Show"
    FAILED = "failed", "Provider / Technical Failure"


class TelemedicineParticipantRole(models.TextChoices):
    DOCTOR = "doctor", "Practitioner (Doctor)"
    PATIENT = "patient", "Patient / Authorized Portal User"
    RURAL_COORDINATOR = "rural_coordinator", "Assisted Rural Coordinator"


class TelemedicineProviderConfig(BaseUUIDModel):
    """Hospital video provider metadata & regulatory approval status (never stores credentials)."""

    objects = NonDeletableTelManager()

    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="telemedicine_provider_configs",
    )
    provider_code = models.CharField(max_length=40)
    provider_name = models.CharField(max_length=160)
    adapter_key = models.CharField(max_length=60, default="fail_closed")
    is_active = models.BooleanField(default=True)
    is_regulatory_approved = models.BooleanField(default=False)
    regulatory_reference = models.CharField(max_length=160, blank=True, default="")
    supports_recording = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default="")
    version = models.PositiveIntegerField(default=1)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_telemedicine_configs",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_telemedicine_configs",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_telemedicine_configs",
    )

    class Meta:
        db_table = "tel_provider_configs"
        ordering = ["provider_code", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "provider_code"],
                name="uq_tel_provider_hosp_code",
            ),
            models.CheckConstraint(
                condition=~Q(provider_code="") & ~Q(provider_name="") & ~Q(adapter_key=""),
                name="ck_tel_provider_nonblank",
            ),
            models.CheckConstraint(
                condition=Q(is_regulatory_approved=False) | ~Q(regulatory_reference=""),
                name="ck_tel_provider_regulatory_ref",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "TelemedicineProviderConfig records cannot be hard-deleted (POL-11 / FR-TEL)."
        )


class TelemedicineConsultation(BaseUUIDModel):
    """Teleconsultation lifecycle anchored 1:1 to Appointment and (when active) Encounter."""

    objects = NonDeletableTelManager()

    consultation_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="telemedicine_consultations",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="telemedicine_consultations",
    )
    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="telemedicine_consultations",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="telemedicine_consultations",
    )
    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.PROTECT,
        related_name="telemedicine_consultation",
    )
    encounter = models.OneToOneField(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="telemedicine_consultation",
    )
    rural_request = models.OneToOneField(
        "rural_healthcare.AssistedTelemedicineRequest",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="telemedicine_consultation",
    )
    consent_record = models.ForeignKey(
        PatientConsent,
        on_delete=models.PROTECT,
        related_name="telemedicine_consultations",
    )
    provider_config = models.ForeignKey(
        TelemedicineProviderConfig,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="consultations",
    )
    service = models.ForeignKey(
        ServiceCatalog,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="telemedicine_consultations",
    )
    service_code = models.CharField(max_length=60, blank=True, default="")
    payer_category = models.CharField(max_length=40, default="SELF_PAY")
    booking_mode = models.CharField(
        max_length=24,
        choices=TelemedicineBookingMode.choices,
        default=TelemedicineBookingMode.SCHEDULED,
    )
    modality = models.CharField(
        max_length=24,
        choices=TelemedicineModality.choices,
        default=TelemedicineModality.VIDEO,
    )
    status = models.CharField(
        max_length=24,
        choices=TelemedicineConsultationStatus.choices,
        default=TelemedicineConsultationStatus.CONFIRMED,
    )
    provider_adapter_key = models.CharField(max_length=60, blank=True, default="")
    external_room_ref = models.CharField(max_length=120, blank=True, default="")
    chief_complaint = models.CharField(max_length=300, blank=True, default="")
    clinical_summary = models.TextField(blank=True, default="")
    cancellation_reason = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_telemedicine_consultations",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_telemedicine_consultations",
    )

    class Meta:
        db_table = "tel_consultations"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["hospital", "patient", "status"], name="idx_tel_pat_status"),
            models.Index(fields=["hospital", "doctor", "status"], name="idx_tel_doc_status"),
            models.Index(
                fields=["hospital", "department", "status"], name="idx_tel_dept_status"
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(consultation_number=""),
                name="ck_tel_consult_num_nonblank",
            ),
            models.CheckConstraint(
                condition=Q(ended_at__isnull=True)
                | Q(started_at__isnull=True)
                | Q(ended_at__gte=F("started_at")),
                name="ck_tel_consult_time_order",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "TelemedicineConsultation records cannot be hard-deleted (POL-11 / FR-TEL)."
        )


class TelemedicineParticipantAccess(BaseUUIDModel):
    """Auditable short-lived hashed participant access tokens (no plaintext tokens persisted)."""

    objects = NonDeletableTelManager()

    consultation = models.ForeignKey(
        TelemedicineConsultation,
        on_delete=models.PROTECT,
        related_name="participant_accesses",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="telemedicine_participant_accesses",
    )
    role_type = models.CharField(
        max_length=24, choices=TelemedicineParticipantRole.choices
    )
    token_digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    accessed_at = models.DateTimeField(null=True, blank=True)
    access_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="issued_telemedicine_accesses",
    )

    class Meta:
        db_table = "tel_participant_access"
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(token_digest=""),
                name="ck_tel_access_digest_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "TelemedicineParticipantAccess records cannot be hard-deleted (POL-11 / FR-TEL)."
        )


class TelemedicineChargeTrace(BaseUUIDModel):
    """Single-charge audit trace preventing duplicate billing.charge_requested.v1 emissions."""

    objects = NonDeletableTelManager()

    consultation = models.OneToOneField(
        TelemedicineConsultation,
        on_delete=models.PROTECT,
        related_name="charge_trace",
    )
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="telemedicine_charge_traces",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="telemedicine_charge_traces",
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        related_name="telemedicine_charge_traces",
    )
    service = models.ForeignKey(
        ServiceCatalog,
        on_delete=models.PROTECT,
        related_name="telemedicine_charge_traces",
    )
    service_code = models.CharField(max_length=60)
    tariff = models.ForeignKey(
        Tariff,
        on_delete=models.PROTECT,
        related_name="telemedicine_charge_traces",
    )
    charge_key = models.CharField(max_length=80, default="tel-consult")
    outbox_event_id = models.UUIDField()
    amount_snapshot = models.DecimalField(max_digits=12, decimal_places=2)
    is_reversed = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_telemedicine_charge_traces",
    )

    class Meta:
        db_table = "tel_charge_traces"
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["consultation", "charge_key"],
                condition=Q(is_reversed=False),
                name="uq_tel_active_charge_per_consult",
            ),
            models.CheckConstraint(
                condition=~Q(service_code="") & ~Q(charge_key=""),
                name="ck_tel_charge_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "TelemedicineChargeTrace records cannot be hard-deleted (POL-11 / FR-TEL)."
        )
