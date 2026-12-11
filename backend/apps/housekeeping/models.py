from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.administration.models import Department
from apps.common.models import BaseUUIDModel, DecoupledAuditableModel
from apps.hr.models import Employee


class AreaType(models.TextChoices):
    WARD = "ward", "Ward"
    ROOM = "room", "Room"
    BED = "bed", "Bed"
    OT = "ot", "Operation Theatre"
    ICU = "icu", "Intensive Care Unit"
    LAB = "lab", "Laboratory"
    RADIOLOGY = "radiology", "Radiology"
    PHARMACY = "pharmacy", "Pharmacy"
    COMMON = "common", "Common Area"
    OTHER = "other", "Other"


class ScheduleFrequency(models.TextChoices):
    ONCE = "once", "One-Time"
    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"


class TaskSource(models.TextChoices):
    MANUAL = "manual", "Manual Request"
    SCHEDULED = "scheduled", "Scheduled Cleaning"
    DISCHARGE = "discharge", "Patient Discharge"
    TRANSFER = "transfer", "Patient Transfer"
    DEPARTMENT_REQUEST = "department_request", "Department Request"
    EMERGENCY = "emergency", "Emergency Cleaning"


class TaskPriority(models.TextChoices):
    LOW = "low", "Low"
    NORMAL = "normal", "Normal"
    HIGH = "high", "High"
    URGENT = "urgent", "Urgent"


class TaskStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    ASSIGNED = "assigned", "Assigned"
    ACCEPTED = "accepted", "Accepted"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    VERIFICATION_PENDING = "verification_pending", "Verification Pending"
    VERIFIED = "verified", "Verified"
    REJECTED = "rejected", "Rejected"
    REOPENED = "reopened", "Reopened"
    CANCELLED = "cancelled", "Cancelled"


class BedCleaningStatus(models.TextChoices):
    NOT_APPLICABLE = "not_applicable", "Not Applicable"
    CLEANING_REQUESTED = "cleaning_requested", "Cleaning Requested"
    CLEANING_PENDING = "cleaning_pending", "Cleaning Pending"
    CLEANING_IN_PROGRESS = "cleaning_in_progress", "Cleaning In Progress"
    CLEANING_COMPLETED = "cleaning_completed", "Cleaning Completed"
    CLEANING_VERIFIED = "cleaning_verified", "Cleaning Verified"


class IncidentCategory(models.TextChoices):
    CLEANING_DELAY = "cleaning_delay", "Cleaning Delay"
    INCOMPLETE_CLEANING = "incomplete_cleaning", "Incomplete Cleaning"
    EQUIPMENT_DAMAGE = "equipment_damage", "Damaged Equipment"
    SUPPLY_SHORTAGE = "supply_shortage", "Supply Shortage"
    SPILL = "spill", "Spill Incident"
    MISSED_SCHEDULE = "missed_schedule", "Missed Schedule"
    INSPECTION_FAILURE = "inspection_failure", "Inspection Failure"
    COMPLAINT = "complaint", "Repeated Cleaning Complaint"


class IncidentStatus(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "In Progress"
    ESCALATED = "escalated", "Escalated"
    RESOLVED = "resolved", "Resolved"
    CLOSED = "closed", "Closed"


class LinenCategory(models.TextChoices):
    BED_SHEET = "bed_sheet", "Bed Sheet"
    PILLOW_COVER = "pillow_cover", "Pillow Cover"
    PATIENT_GOWN = "patient_gown", "Patient Gown"
    STAFF_UNIFORM = "staff_uniform", "Staff Uniform"
    OT_LINEN = "ot_linen", "OT Linen"
    ICU_LINEN = "icu_linen", "ICU Linen"
    TOWEL = "towel", "Towel"
    BLANKET = "blanket", "Blanket"
    CURTAIN = "curtain", "Curtain"
    OTHER = "other", "Other"


class LinenClassification(models.TextChoices):
    CLEAN = "clean", "Clean Linen"
    USED = "used", "Used Linen"
    SOILED = "soiled", "Soiled Linen"
    INFECTIOUS = "infectious", "Potentially Infectious Linen"
    REJECTED = "rejected", "Rejected Linen"
    DAMAGED = "damaged", "Damaged Linen"
    PENDING_INSPECTION = "pending_inspection", "Pending Inspection"


class LaundryBatchStatus(models.TextChoices):
    COLLECTED = "collected", "Collected"
    RECEIVED = "received", "Received"
    SORTING = "sorting", "Sorting"
    WASHING = "washing", "Washing"
    DRYING = "drying", "Drying"
    INSPECTION = "inspection", "Inspection"
    READY_FOR_DISTRIBUTION = "ready_for_distribution", "Ready for Distribution"
    DISPATCHED = "dispatched", "Dispatched"
    REJECTED = "rejected", "Rejected"


class LinenLossType(models.TextChoices):
    MISSING = "missing", "Missing Linen"
    DAMAGED = "damaged", "Damaged Linen"
    UNUSABLE = "unusable", "Unusable Linen"
    CONDEMNED = "condemned", "Condemned Linen"
    SENT_FOR_REPAIR = "sent_for_repair", "Sent for Repair"


class CleaningCategory(DecoupledAuditableModel):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    requires_verification = models.BooleanField(default=True)

    class Meta:
        db_table = "hsk_cleaning_categories"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class CleaningChecklist(DecoupledAuditableModel):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=160)
    category = models.ForeignKey(
        CleaningCategory, on_delete=models.PROTECT, related_name="checklists"
    )
    area_type = models.CharField(
        max_length=24, choices=AreaType.choices, default=AreaType.WARD
    )
    description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hsk_cleaning_checklists"
        ordering = ["name"]


class CleaningChecklistItem(DecoupledAuditableModel):
    checklist = models.ForeignKey(
        CleaningChecklist, on_delete=models.CASCADE, related_name="items"
    )
    sequence = models.PositiveSmallIntegerField(default=1)
    description = models.CharField(max_length=250)
    is_mandatory = models.BooleanField(default=True)
    requires_verification = models.BooleanField(default=True)

    class Meta:
        db_table = "hsk_cleaning_checklist_items"
        ordering = ["sequence", "id"]


class CleaningSchedule(DecoupledAuditableModel):
    title = models.CharField(max_length=160)
    category = models.ForeignKey(
        CleaningCategory, on_delete=models.PROTECT, related_name="schedules"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="hsk_schedules"
    )
    area_type = models.CharField(
        max_length=24, choices=AreaType.choices, default=AreaType.WARD
    )
    location_label = models.CharField(max_length=160)
    frequency = models.CharField(
        max_length=20, choices=ScheduleFrequency.choices, default=ScheduleFrequency.DAILY
    )
    scheduled_time = models.TimeField()
    next_run_date = models.DateField(db_index=True)
    assigned_team = models.CharField(max_length=80, blank=True, default="")
    default_assignee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hsk_schedules",
    )

    class Meta:
        db_table = "hsk_cleaning_schedules"
        ordering = ["next_run_date", "scheduled_time"]


class CleaningTask(DecoupledAuditableModel):
    task_code = models.CharField(max_length=30, unique=True)
    category = models.ForeignKey(
        CleaningCategory, on_delete=models.PROTECT, related_name="tasks"
    )
    checklist = models.ForeignKey(
        CleaningChecklist,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="hsk_tasks"
    )
    area_type = models.CharField(
        max_length=24, choices=AreaType.choices, default=AreaType.WARD
    )
    location_label = models.CharField(max_length=160)
    external_bed_id = models.UUIDField(null=True, blank=True, db_index=True)
    external_room_id = models.UUIDField(null=True, blank=True)
    source = models.CharField(
        max_length=24, choices=TaskSource.choices, default=TaskSource.MANUAL
    )
    source_event_id = models.CharField(max_length=120, blank=True, default="")
    priority = models.CharField(
        max_length=20, choices=TaskPriority.choices, default=TaskPriority.NORMAL
    )
    instructions = models.TextField(blank=True, default="")
    assigned_employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_tasks",
    )
    assigned_team = models.CharField(max_length=80, blank=True, default="")
    supervisor = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_supervised_tasks",
    )
    scheduled_at = models.DateTimeField(db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(
        max_length=24, choices=TaskStatus.choices, default=TaskStatus.PENDING, db_index=True
    )
    bed_readiness_status = models.CharField(
        max_length=24,
        choices=BedCleaningStatus.choices,
        default=BedCleaningStatus.NOT_APPLICABLE,
    )
    checklist_snapshot = models.JSONField(default=list, blank=True)
    completion_remarks = models.TextField(blank=True, default="")
    verification_remarks = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hsk_cleaning_tasks"
        ordering = ["-scheduled_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["source_event_id"],
                condition=~Q(source_event_id=""),
                name="uq_hsk_task_source_event",
            )
        ]
        indexes = [
            models.Index(fields=["department", "status"], name="idx_hsk_task_dept_stat"),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Housekeeping tasks cannot be hard-deleted.")


class CleaningTaskStatusHistory(BaseUUIDModel):
    task = models.ForeignKey(
        CleaningTask, on_delete=models.PROTECT, related_name="status_history"
    )
    from_status = models.CharField(max_length=24, blank=True, default="")
    to_status = models.CharField(max_length=24)
    changed_by_id = models.UUIDField(null=True, blank=True)
    assigned_to = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hsk_task_status_history"
        ordering = ["-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Task status history is immutable.")


class HousekeepingIncident(DecoupledAuditableModel):
    incident_code = models.CharField(max_length=30, unique=True)
    incident_category = models.CharField(
        max_length=32, choices=IncidentCategory.choices, default=IncidentCategory.CLEANING_DELAY
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="hsk_incidents"
    )
    location_label = models.CharField(max_length=160)
    related_task = models.ForeignKey(
        CleaningTask,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incidents",
    )
    priority = models.CharField(
        max_length=20, choices=TaskPriority.choices, default=TaskPriority.NORMAL
    )
    description = models.TextField()
    reported_by = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_reported_incidents",
    )
    assigned_supervisor = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_assigned_incidents",
    )
    status = models.CharField(
        max_length=20, choices=IncidentStatus.choices, default=IncidentStatus.OPEN, db_index=True
    )
    resolution_notes = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "hsk_incidents"
        ordering = ["-created_at"]


class LinenItem(DecoupledAuditableModel):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=160)
    category = models.CharField(
        max_length=24, choices=LinenCategory.choices, default=LinenCategory.BED_SHEET
    )
    unit_of_measure = models.CharField(max_length=20, default="PCS")
    total_stock = models.PositiveIntegerField(default=0)
    clean_stock = models.PositiveIntegerField(default=0)
    in_laundry_stock = models.PositiveIntegerField(default=0)
    damaged_stock = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hsk_linen_items"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class LinenCollection(DecoupledAuditableModel):
    collection_code = models.CharField(max_length=30, unique=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="hsk_linen_collections"
    )
    location_label = models.CharField(max_length=160, blank=True, default="")
    linen_item = models.ForeignKey(
        LinenItem, on_delete=models.PROTECT, related_name="collections"
    )
    quantity = models.PositiveIntegerField()
    classification = models.CharField(
        max_length=24, choices=LinenClassification.choices, default=LinenClassification.USED
    )
    bag_reference = models.CharField(max_length=60, blank=True, default="")
    collected_by = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_linen_collections",
    )
    received_by = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_linen_receipts",
    )
    collected_at = models.DateTimeField()
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hsk_linen_collections"
        ordering = ["-collected_at", "-created_at"]

    def clean(self):
        super().clean()
        if self.quantity <= 0:
            raise ValidationError({"quantity": "Collection quantity must be greater than zero."})


class LaundryBatch(DecoupledAuditableModel):
    batch_code = models.CharField(max_length=30, unique=True)
    linen_item = models.ForeignKey(
        LinenItem, on_delete=models.PROTECT, related_name="laundry_batches"
    )
    collection = models.ForeignKey(
        LinenCollection,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="batches",
    )
    received_quantity = models.PositiveIntegerField()
    processed_quantity = models.PositiveIntegerField(default=0)
    clean_quantity = models.PositiveIntegerField(default=0)
    rejected_quantity = models.PositiveIntegerField(default=0)
    damaged_quantity = models.PositiveIntegerField(default=0)
    dispatched_quantity = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=28,
        choices=LaundryBatchStatus.choices,
        default=LaundryBatchStatus.RECEIVED,
        db_index=True,
    )
    responsible_employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_laundry_batches",
    )
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hsk_laundry_batches"
        ordering = ["-created_at"]

    def clean(self):
        super().clean()
        if self.received_quantity <= 0:
            raise ValidationError({"received_quantity": "Received quantity must be positive."})
        if (
            self.clean_quantity + self.rejected_quantity + self.damaged_quantity
            > self.received_quantity
        ):
            raise ValidationError(
                {
                    "clean_quantity": (
                        "Sum of clean, rejected, and damaged quantities cannot exceed received quantity."
                    )
                }
            )
        if self.dispatched_quantity > self.clean_quantity:
            raise ValidationError(
                {"dispatched_quantity": "Dispatched quantity cannot exceed clean quantity."}
            )


class LinenDistribution(DecoupledAuditableModel):
    distribution_code = models.CharField(max_length=30, unique=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="hsk_linen_distributions"
    )
    linen_item = models.ForeignKey(
        LinenItem, on_delete=models.PROTECT, related_name="distributions"
    )
    batch = models.ForeignKey(
        LaundryBatch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="distributions",
    )
    quantity = models.PositiveIntegerField()
    issued_by = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_linen_issues",
    )
    received_by = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hsk_linen_received",
    )
    issued_at = models.DateTimeField()
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hsk_linen_distributions"
        ordering = ["-issued_at", "-created_at"]

    def clean(self):
        super().clean()
        if self.quantity <= 0:
            raise ValidationError({"quantity": "Distribution quantity must be greater than zero."})


class LinenDamageLossRecord(DecoupledAuditableModel):
    linen_item = models.ForeignKey(
        LinenItem, on_delete=models.PROTECT, related_name="damage_loss_records"
    )
    batch = models.ForeignKey(
        LaundryBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="damage_loss_records",
    )
    record_type = models.CharField(
        max_length=24, choices=LinenLossType.choices, default=LinenLossType.DAMAGED
    )
    quantity = models.PositiveIntegerField()
    reason = models.TextField()
    approved_by_id = models.UUIDField(null=True, blank=True)
    recorded_at = models.DateTimeField()

    class Meta:
        db_table = "hsk_linen_damage_loss"
        ordering = ["-recorded_at", "-created_at"]

    def clean(self):
        super().clean()
        if self.quantity <= 0:
            raise ValidationError({"quantity": "Quantity must be greater than zero."})
