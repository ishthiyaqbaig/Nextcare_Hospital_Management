from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.administration.models import HospitalProfile
from apps.common.models import BaseUUIDModel
from apps.ipd.models import Admission
from apps.patients.models import Patient


class NonDeletableMortuaryQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionError("Mortuary operational history cannot be hard-deleted.")


class NonDeletableMortuaryManager(models.Manager):
    def get_queryset(self):
        return NonDeletableMortuaryQuerySet(self.model, using=self._db)


class MortuaryRecordStatus(models.TextChoices):
    RECEIVED = "received", "Received"
    IN_STORAGE = "in_storage", "In Storage"
    RELEASED = "released", "Released"
    TRANSFERRED = "transferred", "Transferred"
    DISPOSED = "disposed", "Disposed"


class IdentificationStatus(models.TextChoices):
    PENDING = "pending", "Pending Identification"
    IDENTIFIED = "identified", "Identified"
    DISCREPANCY = "discrepancy", "Identification Discrepancy"
    INVESTIGATION = "investigation", "Under Investigation"


class RestrictedCaseStatus(models.TextChoices):
    NONE = "none", "Not Restricted"
    RESTRICTED = "restricted", "Restricted"
    AWAITING_CLEARANCE = "awaiting_clearance", "Awaiting Clearance"
    CLEARED = "cleared", "Cleared"
    AUTHORITY_HOLD = "authority_hold", "Under Authority Hold"


class DeathVerificationStatus(models.TextChoices):
    PENDING = "pending", "Pending Verification"
    VERIFIED = "verified", "Verified"
    REJECTED = "rejected", "Rejected"
    ADDITIONAL_DOCUMENTATION = "additional_documentation", "Requires Additional Documentation"


class MortuaryRecord(BaseUUIDModel):
    """Operational mortuary register; clinical death facts remain owned by MRD/clinical modules."""

    objects = NonDeletableMortuaryManager()

    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="mortuary_records")
    mortuary_number = models.CharField(max_length=40, unique=True)
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, null=True, blank=True, related_name="mortuary_records")
    admission = models.ForeignKey(Admission, on_delete=models.PROTECT, null=True, blank=True, related_name="mortuary_records")
    source_emergency_visit_id = models.UUIDField(null=True, blank=True, unique=True)
    source_encounter_id = models.UUIDField(null=True, blank=True, db_index=True)
    external_identity_name = models.CharField(max_length=200, blank=True, default="")
    external_identity_reference = models.CharField(max_length=100, blank=True, default="")
    patient_name_snapshot = models.CharField(max_length=300, blank=True, default="")
    hospital_number_snapshot = models.CharField(max_length=40, blank=True, default="")
    date_of_birth_snapshot = models.DateField(null=True, blank=True)
    age_years_snapshot = models.PositiveSmallIntegerField(null=True, blank=True)
    gender_snapshot = models.CharField(max_length=40, blank=True, default="")
    death_at = models.DateTimeField(null=True, blank=True)
    death_location = models.CharField(max_length=160, blank=True, default="")
    death_declaration_reference = models.CharField(max_length=100, blank=True, default="")
    declaring_professional_reference = models.CharField(max_length=100, blank=True, default="")
    external_death_verification_status = models.CharField(max_length=28, choices=DeathVerificationStatus.choices, default=DeathVerificationStatus.PENDING)
    external_death_verified_at = models.DateTimeField(null=True, blank=True)
    external_death_verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="verified_external_mortuary_declarations")
    external_death_verification_remarks = models.TextField(blank=True, default="")
    source_facility = models.CharField(max_length=180, blank=True, default="")
    received_at = models.DateTimeField()
    transferred_by_reference = models.CharField(max_length=120, blank=True, default="")
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mortuary_received_records")
    identification_tag = models.CharField(max_length=80, unique=True)
    identification_status = models.CharField(max_length=24, choices=IdentificationStatus.choices, default=IdentificationStatus.PENDING)
    identification_verified_at = models.DateTimeField(null=True, blank=True)
    identification_verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="mortuary_identity_verifications")
    identification_remarks = models.TextField(blank=True, default="")
    case_status = models.CharField(max_length=24, choices=RestrictedCaseStatus.choices, default=RestrictedCaseStatus.NONE)
    case_reference = models.CharField(max_length=100, blank=True, default="")
    responsible_authority = models.CharField(max_length=180, blank=True, default="")
    restriction_details = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=MortuaryRecordStatus.choices, default=MortuaryRecordStatus.RECEIVED)
    remarks = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_mortuary_records")

    class Meta:
        db_table = "mortuary_records"
        ordering = ["-received_at", "mortuary_number"]
        indexes = [models.Index(fields=["hospital", "status", "received_at"], name="idx_mor_record_status_rcv")]
        constraints = [
            models.CheckConstraint(condition=Q(patient__isnull=False) | ~Q(external_identity_name=""), name="ck_mor_record_identity"),
            models.CheckConstraint(condition=Q(age_years_snapshot__isnull=True) | Q(age_years_snapshot__lte=130), name="ck_mor_age_range"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Mortuary records are retained as historical records.")

    def __str__(self):
        return self.mortuary_number


class StorageUnitStatus(models.TextChoices):
    AVAILABLE = "available", "Available"
    OCCUPIED = "occupied", "Occupied"
    RESERVED = "reserved", "Reserved"
    MAINTENANCE = "maintenance", "Under Maintenance"
    UNAVAILABLE = "unavailable", "Unavailable"


class StorageUnit(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="mortuary_storage_units")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    room = models.CharField(max_length=120, blank=True, default="")
    unit_type = models.CharField(max_length=40, default="refrigerated_compartment")
    capacity = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=20, choices=StorageUnitStatus.choices, default=StorageUnitStatus.AVAILABLE)
    equipment_reference = models.CharField(max_length=100, blank=True, default="")
    maintenance_notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_mortuary_storage_units")

    class Meta:
        db_table = "mortuary_storage_units"
        ordering = ["room", "code"]
        constraints = [
            models.UniqueConstraint(fields=["hospital", "code"], name="uq_mor_unit_hospital_code"),
            models.CheckConstraint(condition=Q(capacity__gte=1), name="ck_mor_unit_capacity_pos"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Storage units are retained for occupancy history.")


class StorageAllocation(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    record = models.ForeignKey(MortuaryRecord, on_delete=models.PROTECT, related_name="storage_allocations")
    storage_unit = models.ForeignKey(StorageUnit, on_delete=models.PROTECT, related_name="allocations")
    allocated_at = models.DateTimeField()
    allocated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mortuary_allocations")
    released_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="mortuary_allocation_releases")
    release_reason = models.CharField(max_length=240, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "mortuary_storage_allocations"
        ordering = ["-allocated_at"]
        constraints = [
            models.UniqueConstraint(fields=["record"], condition=Q(is_active=True), name="uq_mor_active_alloc_record"),
            models.CheckConstraint(condition=(Q(is_active=True, released_at__isnull=True, released_by__isnull=True) | Q(is_active=False, released_at__isnull=False, released_by__isnull=False)), name="ck_mor_alloc_release_meta"),
        ]
        indexes = [models.Index(fields=["storage_unit", "is_active"], name="idx_mor_alloc_unit_active")]

    def delete(self, *args, **kwargs):
        raise PermissionError("Storage allocation history cannot be deleted.")


class PreservationInspection(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    class Result(models.TextChoices):
        NORMAL = "normal", "Normal"
        ALERT = "alert", "Alert"
        FAILED = "failed", "Failed"

    record = models.ForeignKey(MortuaryRecord, on_delete=models.PROTECT, related_name="inspections")
    storage_unit = models.ForeignKey(StorageUnit, on_delete=models.PROTECT, related_name="inspections")
    inspected_at = models.DateTimeField()
    temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    humidity_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    reading_source = models.CharField(max_length=20, default="manual", choices=[("manual", "Manual Reading"), ("sensor", "Connected Sensor")])
    condition = models.CharField(max_length=80)
    equipment_status = models.CharField(max_length=80)
    result = models.CharField(max_length=12, choices=Result.choices)
    observations = models.TextField(blank=True, default="")
    corrective_action = models.TextField(blank=True, default="")
    inspected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mortuary_inspections")

    class Meta:
        db_table = "mortuary_preservation_inspections"
        ordering = ["-inspected_at"]
        constraints = [
            models.CheckConstraint(condition=Q(temperature_c__isnull=True) | Q(temperature_c__gte=-100, temperature_c__lte=100), name="ck_mor_inspect_temp_range"),
            models.CheckConstraint(condition=Q(humidity_percent__isnull=True) | Q(humidity_percent__gte=0, humidity_percent__lte=100), name="ck_mor_inspect_humidity_range"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Preservation inspection history cannot be deleted.")


class PersonalBelonging(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    record = models.ForeignKey(MortuaryRecord, on_delete=models.PROTECT, related_name="belongings")
    description = models.CharField(max_length=240)
    quantity = models.PositiveSmallIntegerField(default=1)
    condition = models.CharField(max_length=120, blank=True, default="")
    secure_storage_reference = models.CharField(max_length=120, blank=True, default="")
    received_at = models.DateTimeField()
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="received_mortuary_belongings")
    handed_to_name = models.CharField(max_length=180, blank=True, default="")
    handover_reference = models.CharField(max_length=100, blank=True, default="")
    handed_over_at = models.DateTimeField(null=True, blank=True)
    witness_reference = models.CharField(max_length=120, blank=True, default="")
    acknowledgement = models.TextField(blank=True, default="")
    discrepancy = models.TextField(blank=True, default="")
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "mortuary_belongings"
        ordering = ["created_at"]
        constraints = [models.CheckConstraint(condition=Q(quantity__gte=1), name="ck_mor_belonging_qty_pos")]

    def delete(self, *args, **kwargs):
        raise PermissionError("Belongings custody history cannot be deleted.")


class AuthorizedContact(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    record = models.ForeignKey(MortuaryRecord, on_delete=models.PROTECT, related_name="authorized_contacts")
    full_name = models.CharField(max_length=180)
    relationship = models.CharField(max_length=80, blank=True, default="")
    phone = models.CharField(max_length=24, blank=True, default="")
    address = models.TextField(blank=True, default="")
    identity_document_reference = models.CharField(max_length=100, blank=True, default="")
    authorization_status = models.CharField(max_length=20, choices=[("pending", "Pending"), ("authorized", "Authorized"), ("rejected", "Rejected"), ("revoked", "Revoked")], default="pending")
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="verified_mortuary_contacts")
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "mortuary_authorized_contacts"
        ordering = ["full_name"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Mortuary contact authorization history cannot be deleted.")


class MortuaryDocumentReference(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    record = models.ForeignKey(MortuaryRecord, on_delete=models.PROTECT, related_name="documents")
    document_type = models.CharField(max_length=50)
    reference_number = models.CharField(max_length=100, blank=True, default="")
    issue_date = models.DateField(null=True, blank=True)
    issuing_authority = models.CharField(max_length=180, blank=True, default="")
    external_document_file_id = models.UUIDField(null=True, blank=True)
    verification_status = models.CharField(max_length=16, choices=[("pending", "Pending"), ("submitted", "Submitted"), ("under_review", "Under Review"), ("verified", "Verified"), ("rejected", "Rejected"), ("expired", "Expired")], default="pending")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="verified_mortuary_documents")
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_mortuary_documents")

    class Meta:
        db_table = "mortuary_document_references"
        ordering = ["-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Mortuary document history cannot be deleted.")


class ReleaseRequest(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    class Status(models.TextChoices):
        PENDING = "pending", "Pending Review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        ON_HOLD = "on_hold", "On Hold"
        COMPLETED = "completed", "Completed"

    record = models.ForeignKey(MortuaryRecord, on_delete=models.PROTECT, related_name="release_requests")
    recipient_contact = models.ForeignKey(AuthorizedContact, on_delete=models.PROTECT, related_name="release_requests")
    recipient_identity_reference = models.CharField(max_length=100, blank=True, default="")
    requested_at = models.DateTimeField()
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_mortuary_release_requests")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    decision_reason = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="decided_mortuary_release_requests")
    handed_over_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="completed_mortuary_releases")
    witness_reference = models.CharField(max_length=120, blank=True, default="")
    handover_acknowledgement = models.TextField(blank=True, default="")

    class Meta:
        db_table = "mortuary_release_requests"
        ordering = ["-requested_at"]
        constraints = [
            models.UniqueConstraint(fields=["record"], condition=Q(status__in=["pending", "approved", "on_hold"]), name="uq_mor_active_release_request"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Release request and handover history cannot be deleted.")


class MortuaryTransfer(BaseUUIDModel):
    objects = NonDeletableMortuaryManager()

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    record = models.ForeignKey(MortuaryRecord, on_delete=models.PROTECT, related_name="transfers")
    transfer_reference = models.CharField(max_length=50, unique=True)
    destination = models.CharField(max_length=180)
    reason = models.TextField()
    authorization_reference = models.CharField(max_length=120)
    transferred_at = models.DateTimeField(null=True, blank=True)
    responsible_staff = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mortuary_transfers")
    receiving_authority = models.CharField(max_length=180, blank=True, default="")
    handover_acknowledgement = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)

    class Meta:
        db_table = "mortuary_transfers"
        ordering = ["-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Transfer history cannot be deleted.")
