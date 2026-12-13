import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile, ServiceCatalog
from apps.common.models import BaseUUIDModel
from apps.patients.models import Patient


class NonDeletableBedQuerySet(models.QuerySet):
    """Block hard deletion of ward/room/bed/allocation clinical & audit history (POL-11)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-BED)."
        )


class NonDeletableBedManager(models.Manager):
    def get_queryset(self):
        return NonDeletableBedQuerySet(self.model, using=self._db)


class WardType(models.TextChoices):
    GENERAL = "general", "General Ward"
    SEMI_PRIVATE = "semi_private", "Semi-Private"
    PRIVATE = "private", "Private"
    ICU = "icu", "ICU"
    NICU_PICU = "nicu_picu", "NICU / PICU"
    MATERNITY = "maternity", "Maternity"
    EMERGENCY = "emergency", "Emergency / Observation"
    ISOLATION = "isolation", "Isolation"
    DAY_CARE = "day_care", "Day Care"


class WardGenderPolicy(models.TextChoices):
    ANY = "any", "Any / Mixed"
    MALE = "male", "Male Only"
    FEMALE = "female", "Female Only"
    PEDIATRIC = "pediatric", "Pediatric"
    MATERNITY = "maternity", "Maternity"


class RoomType(models.TextChoices):
    GENERAL_BAY = "general_bay", "General Ward Bay"
    SEMI_PRIVATE = "semi_private", "Semi-Private Room"
    PRIVATE_SUITE = "private_suite", "Private Room / Suite"
    ICU_BAY = "icu_bay", "ICU Bay"
    ISOLATION_NEGATIVE = "isolation_negative", "Negative Pressure Isolation Room"
    ISOLATION_STANDARD = "isolation_standard", "Standard Isolation Room"
    OBSERVATION_ER = "observation_er", "Emergency Observation Bay"


class BedType(models.TextChoices):
    STANDARD = "standard", "Standard Ward Bed"
    ELECTRIC = "electric", "Electric Motorized Bed"
    ICU_VENTILATOR = "icu_ventilator", "ICU / Ventilator Bed"
    PEDIATRIC = "pediatric", "Pediatric Cot / Bed"
    MATERNITY = "maternity", "Maternity / Delivery Bed"
    ER_TROLLEY = "er_trolley", "ER Observation Bed / Trolley"


class BedStatus(models.TextChoices):
    AVAILABLE = "available", "Available (Clean)"
    RESERVED = "reserved", "Reserved"
    OCCUPIED = "occupied", "Occupied"
    CLEANING_REQUIRED = "cleaning_required", "Cleaning Required"
    CLEANING_IN_PROGRESS = "cleaning_in_progress", "Cleaning In Progress"
    ISOLATION_BLOCKED = "isolation_blocked", "Isolation Hold"
    OUT_OF_SERVICE = "out_of_service", "Out of Service / Maintenance"


CLEAN_BED_STATUSES = (
    BedStatus.AVAILABLE,
    BedStatus.RESERVED,
    BedStatus.OCCUPIED,
)
UNCLEAN_BED_STATUSES = (
    BedStatus.CLEANING_REQUIRED,
    BedStatus.CLEANING_IN_PROGRESS,
)


class AllocationSourceContext(models.TextChoices):
    IPD_ADMISSION = "ipd_admission", "IPD Admission"
    OPD_RECOMMENDATION = "opd_recommendation", "OPD Admission Recommendation"
    EMERGENCY = "emergency", "Emergency / Casualty"
    DIRECT_TRANSFER = "direct_transfer", "Intra-Hospital Transfer"


class BedAllocationStatus(models.TextChoices):
    RESERVED = "reserved", "Reserved"
    ACTIVE = "active", "Active"
    TRANSFERRED_OUT = "transferred_out", "Transferred Out"
    RELEASED = "released", "Released"
    CANCELLED = "cancelled", "Cancelled"


ACTIVE_RESERVATION_OR_ALLOCATION_STATUSES = (
    BedAllocationStatus.RESERVED,
    BedAllocationStatus.ACTIVE,
)


class BedEventType(models.TextChoices):
    RESERVED = "reserved", "Reserved"
    ALLOCATED = "allocated", "Allocated"
    TRANSFERRED = "transferred", "Transferred"
    RELEASED = "released", "Released"
    RESERVATION_CANCELLED = "reservation_cancelled", "Reservation Cancelled"
    CLEANING_REQUESTED = "cleaning_requested", "Cleaning Requested"
    CLEANING_STARTED = "cleaning_started", "Cleaning Started"
    CLEANING_COMPLETED = "cleaning_completed", "Cleaning Completed"
    ISOLATION_SET = "isolation_set", "Isolation Hold Placed"
    ISOLATION_CLEARED = "isolation_cleared", "Isolation Hold Cleared"
    MAINTENANCE_SET = "maintenance_set", "Marked Out of Service"
    MAINTENANCE_CLEARED = "maintenance_cleared", "Returned From Maintenance"


class Ward(BaseUUIDModel):
    """Canonical hospital ward configuration anchored to Department (`FR-BED`)."""

    objects = NonDeletableBedManager()

    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="wards"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="wards"
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=140)
    ward_type = models.CharField(
        max_length=24, choices=WardType.choices, default=WardType.GENERAL
    )
    floor_label = models.CharField(max_length=40, blank=True, default="")
    gender_policy = models.CharField(
        max_length=20, choices=WardGenderPolicy.choices, default=WardGenderPolicy.ANY
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_wards",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_wards",
    )

    class Meta:
        db_table = "bed_wards"
        ordering = ["name", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "code"], name="uq_bed_ward_hospital_code"
            ),
            models.CheckConstraint(condition=~Q(name=""), name="ck_bed_ward_name_nonblank"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Ward records cannot be hard-deleted (POL-11 / FR-BED).")

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Room(BaseUUIDModel):
    """Ward room / bay configuration (`FR-BED`)."""

    objects = NonDeletableBedManager()

    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="ward_rooms"
    )
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="rooms")
    room_number = models.CharField(max_length=40)
    room_type = models.CharField(
        max_length=30, choices=RoomType.choices, default=RoomType.GENERAL_BAY
    )
    floor_label = models.CharField(max_length=40, blank=True, default="")
    bed_capacity = models.PositiveSmallIntegerField(default=1)
    is_isolation_room = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_ward_rooms",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_ward_rooms",
    )

    class Meta:
        db_table = "bed_rooms"
        ordering = ["ward__name", "room_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["ward", "room_number"], name="uq_bed_room_ward_number"
            ),
            models.CheckConstraint(condition=Q(bed_capacity__gte=1), name="ck_bed_room_capacity_pos"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Room records cannot be hard-deleted (POL-11 / FR-BED).")

    def __str__(self) -> str:
        return f"{self.ward.code}/{self.room_number}"


class Bed(BaseUUIDModel):
    """Canonical physical hospital bed with strict cleanliness & locking lifecycle (`FR-BED`)."""

    objects = NonDeletableBedManager()

    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="beds"
    )
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="beds")
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="beds")
    bed_code = models.CharField(max_length=40)
    bed_label = models.CharField(max_length=80)
    bed_type = models.CharField(
        max_length=24, choices=BedType.choices, default=BedType.STANDARD
    )
    status = models.CharField(
        max_length=28, choices=BedStatus.choices, default=BedStatus.AVAILABLE
    )
    is_clean = models.BooleanField(default=True)
    is_isolation_bed = models.BooleanField(default=False)
    status_reason = models.CharField(max_length=300, blank=True, default="")
    cleaning_request_event_id = models.UUIDField(null=True, blank=True, db_index=True)
    last_cleaned_at = models.DateTimeField(null=True, blank=True)
    last_cleaned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cleaned_beds",
    )
    daily_charge_service = models.ForeignKey(
        ServiceCatalog,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="beds_using_service",
    )
    version = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_beds",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_beds",
    )

    class Meta:
        db_table = "beds"
        ordering = ["ward__name", "room__room_number", "bed_code"]
        indexes = [
            models.Index(fields=["hospital", "status", "is_active"], name="idx_bed_hosp_stat_act"),
            models.Index(fields=["ward", "status"], name="idx_bed_ward_status"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "bed_code"], name="uq_bed_hospital_code"
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="ck_bed_version_pos"),
            models.CheckConstraint(
                condition=(
                    (Q(status__in=[BedStatus.CLEANING_REQUIRED, BedStatus.CLEANING_IN_PROGRESS]) & Q(is_clean=False))
                    | (Q(status__in=[BedStatus.AVAILABLE, BedStatus.RESERVED, BedStatus.OCCUPIED]) & Q(is_clean=True))
                    | Q(status__in=[BedStatus.ISOLATION_BLOCKED, BedStatus.OUT_OF_SERVICE])
                ),
                name="ck_bed_cleanliness_state_sync",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Bed records cannot be hard-deleted (POL-11 / FR-BED).")

    def __str__(self) -> str:
        return f"{self.bed_code} ({self.status})"


class BedAllocation(BaseUUIDModel):
    """Exclusive patient bed reservation or active occupancy record (`FR-BED`)."""

    objects = NonDeletableBedManager()

    allocation_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="bed_allocations"
    )
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="allocations")
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="bed_allocations"
    )
    # Forward-compatible anchor for Phase 3 FR-IPD Admission without migration dependency cycle
    admission_id = models.UUIDField(null=True, blank=True, db_index=True)
    admission_recommendation = models.ForeignKey(
        "opd.OpdAdmissionRecommendation",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bed_allocations",
    )
    encounter = models.ForeignKey(
        "opd.Encounter",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bed_allocations",
    )
    source_context = models.CharField(
        max_length=28,
        choices=AllocationSourceContext.choices,
        default=AllocationSourceContext.IPD_ADMISSION,
    )
    allocation_status = models.CharField(
        max_length=24,
        choices=BedAllocationStatus.choices,
        default=BedAllocationStatus.ACTIVE,
    )
    reserved_at = models.DateTimeField(null=True, blank=True)
    allocated_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    expected_discharge_at = models.DateTimeField(null=True, blank=True)
    isolation_precaution = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default="")
    release_reason = models.CharField(max_length=300, blank=True, default="")
    cancel_reason = models.CharField(max_length=300, blank=True, default="")
    allocated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="allocated_bed_records",
    )
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="released_bed_records",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_bed_allocations",
    )

    class Meta:
        db_table = "bed_allocations"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["patient", "allocation_status"], name="idx_bed_alloc_pat_status"),
            models.Index(fields=["bed", "allocation_status"], name="idx_bed_alloc_bed_status"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["bed"],
                condition=Q(allocation_status__in=list(ACTIVE_RESERVATION_OR_ALLOCATION_STATUSES)),
                name="uq_bed_single_active_or_reserved_bed",
            ),
            models.UniqueConstraint(
                fields=["patient"],
                condition=Q(allocation_status=BedAllocationStatus.ACTIVE),
                name="uq_bed_single_active_per_patient",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        Q(
                            allocation_status__in=[
                                BedAllocationStatus.ACTIVE,
                                BedAllocationStatus.TRANSFERRED_OUT,
                                BedAllocationStatus.RELEASED,
                            ]
                        )
                        & Q(allocated_at__isnull=False)
                    )
                    | (
                        Q(allocation_status__in=[BedAllocationStatus.RESERVED, BedAllocationStatus.CANCELLED])
                        & Q(reserved_at__isnull=False)
                    )
                ),
                name="ck_bed_alloc_status_timestamps",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("BedAllocation records cannot be hard-deleted (POL-11 / FR-BED).")


class BedTransferHistory(models.Model):
    """Immutable audit/transfer ledger of bed allocations, transfers, cleaning, & state changes."""

    objects = NonDeletableBedManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transfer_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="bed_transfer_history"
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bed_transfer_history",
    )
    admission_id = models.UUIDField(null=True, blank=True, db_index=True)
    from_allocation = models.ForeignKey(
        BedAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outgoing_events",
    )
    to_allocation = models.ForeignKey(
        BedAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_events",
    )
    from_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outgoing_transfer_history",
    )
    to_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_transfer_history",
    )
    event_type = models.CharField(max_length=32, choices=BedEventType.choices)
    from_status = models.CharField(max_length=28, blank=True, default="")
    to_status = models.CharField(max_length=28, blank=True, default="")
    reason = models.CharField(max_length=300, blank=True, default="")
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="performed_bed_events",
    )
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "bed_transfer_history"
        ordering = ["-occurred_at", "-id"]
        indexes = [
            models.Index(fields=["from_bed", "occurred_at"], name="idx_bed_hist_from_time"),
            models.Index(fields=["to_bed", "occurred_at"], name="idx_bed_hist_to_time"),
            models.Index(fields=["patient", "occurred_at"], name="idx_bed_hist_pat_time"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("BedTransferHistory cannot be hard-deleted (POL-11 / FR-BED).")
