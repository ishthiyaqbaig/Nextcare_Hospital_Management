from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.common.models import BaseUUIDModel, DecoupledAuditableModel
from apps.hr.models import Employee
from apps.opd.models import Encounter
from apps.patients.models import Patient


class DietOrderPriority(models.TextChoices):
    ROUTINE = "routine", "Routine Diet"
    URGENT = "urgent", "Urgent Diet"
    STAT = "stat", "Immediate / STAT"


class DietOrderStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    SUPERSEDED = "superseded", "Superseded"
    DISCONTINUED = "discontinued", "Discontinued"
    CANCELLED = "cancelled", "Cancelled"
    COMPLETED = "completed", "Completed"


class MealSlot(models.TextChoices):
    BREAKFAST = "breakfast", "Breakfast"
    MORNING_SNACK = "morning_snack", "Morning Snack"
    LUNCH = "lunch", "Lunch"
    EVENING_SNACK = "evening_snack", "Evening Snack"
    DINNER = "dinner", "Dinner"
    SPECIAL = "special", "Special Meal"
    ADDITIONAL = "additional", "Additional Prescribed Meal"


class MealScheduleStatus(models.TextChoices):
    PLANNED = "planned", "Planned"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class KitchenBatchStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PLANNED = "planned", "Planned"
    PREPARING = "preparing", "Preparing"
    QUALITY_CHECK = "quality_check", "Quality Check"
    READY = "ready", "Ready for Dispatch"
    DISPATCHED = "dispatched", "Dispatched"
    DELIVERED = "delivered", "Delivered"
    REJECTED = "rejected", "Quality Rejected"
    CANCELLED = "cancelled", "Cancelled"


class QualityInspectionResult(models.TextChoices):
    PASS = "pass", "Pass"
    FAIL = "fail", "Fail"
    HOLD = "hold", "Hold"


class MealAllocationStatus(models.TextChoices):
    ALLOCATED = "allocated", "Allocated"
    DISPATCHED = "dispatched", "Dispatched"
    DELIVERED = "delivered", "Delivered"
    UNDELIVERED = "undelivered", "Undelivered"
    REFUSED = "refused", "Patient Refused"
    RETURNED = "returned", "Returned"
    CANCELLED = "cancelled", "Cancelled"


class WastageReason(models.TextChoices):
    SPOILAGE = "spoilage", "Spoilage / Expired"
    QUALITY_REJECTION = "quality_rejection", "Quality Inspection Rejection"
    OVERPRODUCTION = "overproduction", "Overproduction"
    PATIENT_REFUSAL = "patient_refusal", "Patient Refusal / Return"
    PREPARATION_ERROR = "preparation_error", "Preparation Error"


class DietCategory(DecoupledAuditableModel):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=140)
    description = models.TextField(blank=True, default="")
    is_npo = models.BooleanField(default=False)
    is_therapeutic = models.BooleanField(default=False)
    default_restrictions = models.TextField(blank=True, default="")

    class Meta:
        db_table = "die_categories"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class PatientDietaryProfile(DecoupledAuditableModel):
    """Patient dietary assessment & allergen profile linked to canonical Patient."""

    patient = models.OneToOneField(
        Patient, on_delete=models.PROTECT, related_name="dietary_profile"
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="dietary_profiles",
    )
    admission_reference = models.CharField(max_length=80, blank=True, default="")
    ward_label = models.CharField(max_length=120, blank=True, default="")
    bed_label = models.CharField(max_length=60, blank=True, default="")
    attending_doctor = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="attending_dietary_profiles",
    )
    preferred_diet_category = models.ForeignKey(
        DietCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="patient_profiles",
    )
    food_allergies = models.JSONField(default=list, blank=True)
    food_intolerances = models.JSONField(default=list, blank=True)
    medical_restrictions = models.TextField(blank=True, default="")
    cultural_preferences = models.TextField(blank=True, default="")
    nutrition_notes = models.TextField(blank=True, default="")
    assessment_summary = models.TextField(blank=True, default="")

    class Meta:
        db_table = "die_patient_profiles"
        ordering = ["-updated_at"]


class DietOrder(DecoupledAuditableModel):
    """Clinical diet order prescribed by authorized doctor/dietitian."""

    order_number = models.CharField(max_length=40, unique=True)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="diet_orders"
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="diet_orders",
    )
    admission_reference = models.CharField(max_length=80, blank=True, default="")
    ward_label = models.CharField(max_length=120, blank=True, default="")
    bed_label = models.CharField(max_length=60, blank=True, default="")
    diet_category = models.ForeignKey(
        DietCategory, on_delete=models.PROTECT, related_name="diet_orders"
    )
    ordering_doctor = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ordered_diets",
    )
    ordered_by_user_id = models.UUIDField(null=True, blank=True)
    meal_instructions = models.TextField(blank=True, default="")
    food_restrictions = models.TextField(blank=True, default="")
    allergy_warnings = models.TextField(blank=True, default="")
    nutritional_requirements = models.TextField(blank=True, default="")
    meal_frequency = models.CharField(max_length=80, blank=True, default="3 meals + 2 snacks")
    priority = models.CharField(
        max_length=16,
        choices=DietOrderPriority.choices,
        default=DietOrderPriority.ROUTINE,
    )
    effective_date = models.DateField(db_index=True)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=DietOrderStatus.choices,
        default=DietOrderStatus.ACTIVE,
        db_index=True,
    )
    clinical_notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "die_diet_orders"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["patient", "status"],
                name="idx_die_order_pat_stat",
            )
        ]

    def clean(self):
        super().clean()
        if self.end_at and self.start_at and self.end_at < self.start_at:
            raise ValidationError({"end_at": "Diet order end time cannot precede start time."})


class DietOrderHistory(BaseUUIDModel):
    diet_order = models.ForeignKey(
        DietOrder, on_delete=models.PROTECT, related_name="history"
    )
    previous_status = models.CharField(max_length=24, blank=True, default="")
    new_status = models.CharField(max_length=24)
    changed_by_id = models.UUIDField(null=True, blank=True)
    reason = models.TextField(blank=True, default="")
    snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "die_diet_order_history"
        ordering = ["-created_at"]


class MealSchedule(DecoupledAuditableModel):
    schedule_code = models.CharField(max_length=40, unique=True)
    service_date = models.DateField(db_index=True)
    meal_slot = models.CharField(
        max_length=24,
        choices=MealSlot.choices,
        default=MealSlot.LUNCH,
    )
    preparation_deadline = models.DateTimeField()
    dispatch_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=MealScheduleStatus.choices,
        default=MealScheduleStatus.PLANNED,
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "die_meal_schedules"
        ordering = ["-service_date", "meal_slot"]
        constraints = [
            models.UniqueConstraint(
                fields=["service_date", "meal_slot"],
                name="uq_die_schedule_date_slot",
            )
        ]


class MenuItem(DecoupledAuditableModel):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    meal_slot = models.CharField(
        max_length=24, choices=MealSlot.choices, default=MealSlot.LUNCH
    )
    diet_categories = models.ManyToManyField(DietCategory, related_name="menu_items")
    ingredients = models.JSONField(default=list, blank=True)
    allergen_tags = models.JSONField(default=list, blank=True)
    portion_size = models.CharField(max_length=80, blank=True, default="1 standard tray")
    calories_kcal = models.PositiveIntegerField(default=0)
    protein_grams = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal("0.00")
    )
    is_available = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "die_menu_items"
        ordering = ["code"]


class KitchenBatch(DecoupledAuditableModel):
    batch_number = models.CharField(max_length=40, unique=True)
    meal_schedule = models.ForeignKey(
        MealSchedule, on_delete=models.PROTECT, related_name="batches"
    )
    menu_item = models.ForeignKey(
        MenuItem, on_delete=models.PROTECT, related_name="batches"
    )
    diet_category = models.ForeignKey(
        DietCategory, on_delete=models.PROTECT, related_name="batches"
    )
    quantity_required = models.PositiveIntegerField(default=1)
    quantity_prepared = models.PositiveIntegerField(default=0)
    assigned_staff = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="kitchen_batches",
    )
    status = models.CharField(
        max_length=24,
        choices=KitchenBatchStatus.choices,
        default=KitchenBatchStatus.PENDING,
        db_index=True,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    preparation_notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "die_kitchen_batches"
        ordering = ["-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Kitchen preparation batches cannot be hard-deleted.")


class FoodQualityInspection(DecoupledAuditableModel):
    inspection_number = models.CharField(max_length=40, unique=True)
    batch = models.ForeignKey(
        KitchenBatch, on_delete=models.PROTECT, related_name="inspections"
    )
    temperature_celsius = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    hygiene_ok = models.BooleanField(default=True)
    observations = models.TextField(blank=True, default="")
    result = models.CharField(
        max_length=16,
        choices=QualityInspectionResult.choices,
        default=QualityInspectionResult.PASS,
    )
    rejection_reason = models.TextField(blank=True, default="")
    corrective_action = models.TextField(blank=True, default="")
    inspector_id = models.UUIDField(null=True, blank=True)
    inspected_at = models.DateTimeField()

    class Meta:
        db_table = "die_quality_inspections"
        ordering = ["-inspected_at"]


class MealAllocation(DecoupledAuditableModel):
    tray_number = models.CharField(max_length=40, unique=True)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="meal_allocations"
    )
    diet_order = models.ForeignKey(
        DietOrder, on_delete=models.PROTECT, related_name="meal_allocations"
    )
    meal_schedule = models.ForeignKey(
        MealSchedule, on_delete=models.PROTECT, related_name="allocations"
    )
    menu_item = models.ForeignKey(
        MenuItem, on_delete=models.PROTECT, related_name="allocations"
    )
    batch = models.ForeignKey(
        KitchenBatch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="allocations",
    )
    service_date = models.DateField(db_index=True)
    meal_slot = models.CharField(max_length=24, choices=MealSlot.choices)
    ward_label = models.CharField(max_length=120, blank=True, default="")
    bed_label = models.CharField(max_length=60, blank=True, default="")
    status = models.CharField(
        max_length=24,
        choices=MealAllocationStatus.choices,
        default=MealAllocationStatus.ALLOCATED,
        db_index=True,
    )
    dispatched_by_id = models.UUIDField(null=True, blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    delivered_by_id = models.UUIDField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    delivery_confirmed_by_name = models.CharField(max_length=120, blank=True, default="")
    exception_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "die_meal_allocations"
        ordering = ["-service_date", "meal_slot", "tray_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "service_date", "meal_slot"],
                condition=~models.Q(status=MealAllocationStatus.CANCELLED),
                name="uq_die_active_allocation_pat_date_slot",
            )
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Meal allocation records cannot be hard-deleted.")


class FoodWastageRecord(DecoupledAuditableModel):
    wastage_number = models.CharField(max_length=40, unique=True)
    batch = models.ForeignKey(
        KitchenBatch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="wastage_records",
    )
    menu_item = models.ForeignKey(
        MenuItem, on_delete=models.PROTECT, related_name="wastage_records"
    )
    ward_label = models.CharField(max_length=120, blank=True, default="")
    quantity_wasted = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    unit = models.CharField(max_length=30, default="trays")
    reason = models.CharField(
        max_length=32,
        choices=WastageReason.choices,
        default=WastageReason.OVERPRODUCTION,
    )
    inventory_adjustment_reference = models.CharField(max_length=80, blank=True, default="")
    recorded_by_id = models.UUIDField(null=True, blank=True)
    approved_by_id = models.UUIDField(null=True, blank=True)
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "die_wastage_records"
        ordering = ["-created_at"]
