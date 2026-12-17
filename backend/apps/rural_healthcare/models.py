from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile
from apps.appointments.models import Appointment, DoctorProfile
from apps.common.models import BaseUUIDModel
from apps.opd.models import Encounter, OpdReferral
from apps.patients.models import Patient, PatientConsent, PreferredLanguage


class NonDeletableRurQuerySet(models.QuerySet):
    """Block bulk hard deletion on FR-RUR clinical outreach & reconciliation records."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class NonDeletableRurManager(models.Manager):
    def get_queryset(self):
        return NonDeletableRurQuerySet(self.model, using=self._db)


class HealthCampStatus(models.TextChoices):
    PLANNED = "planned", "Planned"
    ACTIVE = "active", "Active"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class RuralReferralStatus(models.TextChoices):
    PENDING_ARRIVAL = "pending_arrival", "Pending Hospital Arrival"
    ARRIVED_CHECKED_IN = "arrived_checked_in", "Arrived & Checked In"
    COMPLETED = "completed", "Consultation / Care Completed"
    LOST_TO_FOLLOWUP = "lost_to_followup", "Lost to Follow-up"
    CANCELLED = "cancelled", "Cancelled"


class ConcessionCategory(models.TextChoices):
    BPL_CARD = "bpl_card", "BPL Ration / Socioeconomic Card"
    SENIOR_CITIZEN = "senior_citizen", "Senior Citizen Assisted Concession"
    GOVT_SCHEME_BENEFICIARY = "govt_scheme_beneficiary", "Government Scheme Beneficiary Tag"
    CAMP_WAIVER = "camp_waiver", "Outreach Health Camp Screening Tag"
    HOSPITAL_CHARITY = "hospital_charity", "Hospital Trust Charity Review"


class ConcessionVerificationStatus(models.TextChoices):
    PENDING_FR_GOV_VERIFICATION = (
        "pending_fr_gov_verification",
        "Pending External FR-GOV Verification",
    )
    DOCUMENTED_PENDING_BILLING = (
        "documented_pending_billing",
        "Documented / Pending Billing Authorization",
    )
    VERIFIED_EXTERNAL_GOV = "verified_external_gov", "Verified via FR-GOV"
    REJECTED = "rejected", "Rejected"


class TelemedicineAssistStatus(models.TextChoices):
    PENDING_FR_TEL_DISPATCH = (
        "pending_fr_tel_dispatch",
        "Pending Telemedicine Module Dispatch",
    )
    DISPATCHED = "dispatched", "Dispatched to Telemedicine"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class DowntimeBatchStatus(models.TextChoices):
    RECEIVED = "received", "Received"
    RECONCILED = "reconciled", "Reconciled"
    PARTIAL_CONFLICTS = "partial_conflicts", "Reconciled With Conflicts"
    FAILED = "failed", "Failed"


class DowntimeItemType(models.TextChoices):
    ASSISTED_PATIENT = "assisted_patient_registration", "Assisted Patient Registration"
    CAMP_REGISTRATION = "camp_registration", "Health Camp Registration"
    RURAL_REFERRAL = "rural_referral", "Rural Outreach Referral"


class DowntimeItemStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    CREATED_NEW = "created_new", "Created New Canonical Record"
    RECONCILED_EXISTING = "reconciled_existing", "Matched Canonical Existing Record"
    CONFLICT_REVIEW_REQUIRED = "conflict_review_required", "Conflict / Manual Review Required"
    MANUALLY_RECONCILED = "manually_reconciled", "Manually Reconciled by Staff"
    REJECTED_DUPLICATE = "rejected_duplicate", "Rejected Duplicate"


class GovernmentSchemeInfo(BaseUUIDModel):
    """Hospital-configured government scheme information reference (FR-GOV not invented)."""

    objects = NonDeletableRurManager()

    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_scheme_infos",
    )
    scheme_code = models.CharField(max_length=40)
    name_en = models.CharField(max_length=180)
    name_te = models.CharField(max_length=180, blank=True, default="")
    official_authority = models.CharField(max_length=160)
    eligibility_summary_en = models.TextField()
    eligibility_summary_te = models.TextField(blank=True, default="")
    required_documents = models.JSONField(default=list, blank=True)
    helpline_number = models.CharField(max_length=30, blank=True, default="")
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approved_rural_scheme_infos",
    )
    approved_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_rural_scheme_infos",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_rural_scheme_infos",
    )

    class Meta:
        db_table = "rur_government_scheme_info"
        ordering = ["scheme_code", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "scheme_code"],
                name="uq_rur_scheme_hosp_code",
            ),
            models.CheckConstraint(
                condition=~Q(scheme_code="") & ~Q(name_en="") & ~Q(eligibility_summary_en=""),
                name="ck_rur_scheme_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "GovernmentSchemeInfo records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class HealthCamp(BaseUUIDModel):
    """Rural health camp outreach session anchored on canonical Hospital & Department."""

    objects = NonDeletableRurManager()

    camp_code = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_health_camps",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="rural_health_camps",
    )
    title_en = models.CharField(max_length=180)
    title_te = models.CharField(max_length=180, blank=True, default="")
    village_or_locality = models.CharField(max_length=120)
    mandal_or_taluk = models.CharField(max_length=120, blank=True, default="")
    district = models.CharField(max_length=100)
    state = models.CharField(max_length=100, default="Andhra Pradesh")
    scheduled_date = models.DateField()
    lead_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="led_rural_health_camps",
    )
    status = models.CharField(
        max_length=20,
        choices=HealthCampStatus.choices,
        default=HealthCampStatus.PLANNED,
    )
    is_downtime_enabled = models.BooleanField(default=True)
    notes = models.TextField(blank=True, default="")
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_rural_health_camps",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_rural_health_camps",
    )

    class Meta:
        db_table = "rur_health_camps"
        ordering = ["-scheduled_date", "camp_code", "id"]
        indexes = [
            models.Index(
                fields=["hospital", "district", "village_or_locality"],
                name="idx_rur_camp_geo",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(camp_code="") & ~Q(title_en="") & ~Q(village_or_locality=""),
                name="ck_rur_camp_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "HealthCamp records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class HealthCampRegistration(BaseUUIDModel):
    """Patient enrollment in a rural health camp without duplicate enrollments."""

    objects = NonDeletableRurManager()

    registration_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_camp_registrations",
    )
    camp = models.ForeignKey(
        HealthCamp,
        on_delete=models.PROTECT,
        related_name="registrations",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="rural_camp_registrations",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="rural_camp_registrations",
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_camp_registrations",
    )
    preferred_language = models.CharField(
        max_length=10,
        choices=PreferredLanguage.choices,
        default=PreferredLanguage.TE,
    )
    is_assisted = models.BooleanField(default=True)
    chief_complaint = models.CharField(max_length=300, blank=True, default="")
    registered_at = models.DateTimeField(default=timezone.now)
    created_via_batch_id = models.UUIDField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_rural_camp_registrations",
    )

    class Meta:
        db_table = "rur_health_camp_registrations"
        ordering = ["-registered_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["camp", "patient"],
                name="uq_rur_camp_patient",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "HealthCampRegistration records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class RuralReferralTrack(BaseUUIDModel):
    """Tracks rural/camp patient referrals into hospital departments and follow-up outcomes."""

    objects = NonDeletableRurManager()

    tracking_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_referrals",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="rural_referrals",
    )
    camp = models.ForeignKey(
        HealthCamp,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="referrals",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="rural_referrals",
    )
    target_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="inbound_rural_referrals",
    )
    opd_referral = models.ForeignKey(
        OpdReferral,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_referral_tracks",
    )
    linked_appointment = models.ForeignKey(
        Appointment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_referral_tracks",
    )
    linked_encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_referral_tracks",
    )
    referral_reason = models.TextField()
    instructions_en = models.TextField(blank=True, default="")
    instructions_te = models.TextField(blank=True, default="")
    preferred_visit_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=RuralReferralStatus.choices,
        default=RuralReferralStatus.PENDING_ARRIVAL,
    )
    arrived_at = models.DateTimeField(null=True, blank=True)
    outcome_notes = models.TextField(blank=True, default="")
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_rural_referrals",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_rural_referrals",
    )

    class Meta:
        db_table = "rur_referral_tracks"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["patient", "status"], name="idx_rur_ref_pat_status"),
            models.Index(fields=["target_department", "status"], name="idx_rur_ref_dept_stat"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(referral_reason=""),
                name="ck_rur_ref_reason_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "RuralReferralTrack records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class RuralConcessionTag(BaseUUIDModel):
    """Non-invented concession & government-scheme documentation tag pending Billing/FR-GOV."""

    objects = NonDeletableRurManager()

    tag_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_concession_tags",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="rural_concession_tags",
    )
    camp = models.ForeignKey(
        HealthCamp,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="concession_tags",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_concession_tags",
    )
    scheme_info = models.ForeignKey(
        GovernmentSchemeInfo,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="patient_concession_tags",
    )
    concession_category = models.CharField(
        max_length=32, choices=ConcessionCategory.choices
    )
    supporting_reference_number = models.CharField(max_length=80, blank=True, default="")
    verification_status = models.CharField(
        max_length=36,
        choices=ConcessionVerificationStatus.choices,
        default=ConcessionVerificationStatus.DOCUMENTED_PENDING_BILLING,
    )
    notes = models.TextField(blank=True, default="")
    tagged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="tagged_rural_concessions",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_rural_concessions",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rur_concession_tags"
        ordering = ["-created_at", "id"]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "RuralConcessionTag records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class AssistedTelemedicineRequest(BaseUUIDModel):
    """Consented rural/assisted telemedicine intake awaiting FR-TEL session orchestration."""

    objects = NonDeletableRurManager()

    request_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_telemedicine_requests",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="rural_telemedicine_requests",
    )
    camp = models.ForeignKey(
        HealthCamp,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="telemedicine_requests",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="rural_telemedicine_requests",
    )
    preferred_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_telemedicine_requests",
    )
    consent_record = models.ForeignKey(
        PatientConsent,
        on_delete=models.PROTECT,
        related_name="rural_telemedicine_requests",
    )
    preferred_language = models.CharField(
        max_length=10,
        choices=PreferredLanguage.choices,
        default=PreferredLanguage.TE,
    )
    clinical_summary = models.TextField()
    coordinator_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="coordinated_rural_telemedicine_requests",
    )
    status = models.CharField(
        max_length=32,
        choices=TelemedicineAssistStatus.choices,
        default=TelemedicineAssistStatus.PENDING_FR_TEL_DISPATCH,
    )

    class Meta:
        db_table = "rur_assisted_telemedicine_requests"
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(clinical_summary=""),
                name="ck_rur_tel_summary_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "AssistedTelemedicineRequest records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class DowntimeSyncBatch(BaseUUIDModel):
    """Offline / low-bandwidth outreach batch reconciliation header."""

    objects = NonDeletableRurManager()

    batch_number = models.CharField(max_length=40, unique=True)
    batch_client_id = models.CharField(max_length=80)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_sync_batches",
    )
    camp = models.ForeignKey(
        HealthCamp,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sync_batches",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_sync_batches",
    )
    source_device_label = models.CharField(max_length=120)
    captured_offline_at = models.DateTimeField()
    status = models.CharField(
        max_length=24,
        choices=DowntimeBatchStatus.choices,
        default=DowntimeBatchStatus.RECEIVED,
    )
    total_items = models.PositiveIntegerField(default=0)
    created_new_count = models.PositiveIntegerField(default=0)
    reconciled_existing_count = models.PositiveIntegerField(default=0)
    conflict_count = models.PositiveIntegerField(default=0)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_rural_sync_batches",
    )

    class Meta:
        db_table = "rur_downtime_sync_batches"
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "batch_client_id"],
                name="uq_rur_sync_batch_client_id",
            ),
            models.CheckConstraint(
                condition=~Q(batch_client_id="") & ~Q(source_device_label=""),
                name="ck_rur_sync_batch_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "DowntimeSyncBatch records cannot be hard-deleted (POL-11 / FR-RUR)."
        )


class DowntimeSyncItem(BaseUUIDModel):
    """Per-entry offline reconciliation outcome & conflict provenance."""

    objects = NonDeletableRurManager()

    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="rural_sync_items",
    )
    batch = models.ForeignKey(
        DowntimeSyncBatch,
        on_delete=models.PROTECT,
        related_name="items",
    )
    client_entry_id = models.CharField(max_length=80)
    item_type = models.CharField(max_length=36, choices=DowntimeItemType.choices)
    payload = models.JSONField(default=dict)
    payload_sha256 = models.CharField(max_length=64)
    status = models.CharField(
        max_length=32,
        choices=DowntimeItemStatus.choices,
        default=DowntimeItemStatus.PENDING,
    )
    reconciled_patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rural_sync_items",
    )
    candidate_patient_ids = models.JSONField(default=list, blank=True)
    conflict_reason = models.CharField(max_length=300, blank=True, default="")
    created_camp_registration = models.ForeignKey(
        HealthCampRegistration,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sync_items",
    )
    created_referral = models.ForeignKey(
        RuralReferralTrack,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sync_items",
    )
    reconciled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reconciled_rural_sync_items",
    )
    reconciled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rur_downtime_sync_items"
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "client_entry_id"],
                name="uq_rur_sync_hospital_client_entry",
            ),
            models.CheckConstraint(
                condition=~Q(client_entry_id=""),
                name="ck_rur_sync_item_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "DowntimeSyncItem records cannot be hard-deleted (POL-11 / FR-RUR)."
        )
