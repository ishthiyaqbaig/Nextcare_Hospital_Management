from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.administration.models import Department
from apps.common.models import BaseUUIDModel, DecoupledAuditableModel
from apps.hr.models import Employee


class AcquisitionSource(models.TextChoices):
    PURCHASE = "purchase", "Purchase"
    DONATION = "donation", "Donation"
    LEASE = "lease", "Lease"
    TRANSFER = "transfer", "Inter-Organization Transfer"
    OTHER = "other", "Other"


class AssetStatus(models.TextChoices):
    AVAILABLE = "available", "Available"
    ALLOCATED = "allocated", "Allocated"
    OPERATIONAL = "operational", "Operational"
    UNDER_MAINTENANCE = "under_maintenance", "Under Maintenance"
    UNDER_REPAIR = "under_repair", "Under Repair"
    OUT_OF_SERVICE = "out_of_service", "Out of Service"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable", "Temporarily Unavailable"
    QUARANTINED = "quarantined", "Quarantined"
    RETIRED = "retired", "Retired"
    DISPOSED = "disposed", "Disposed"


class AssetCondition(models.TextChoices):
    EXCELLENT = "excellent", "Excellent"
    GOOD = "good", "Good"
    FAIR = "fair", "Fair"
    POOR = "poor", "Poor"
    DAMAGED = "damaged", "Damaged"
    UNUSABLE = "unusable", "Unusable"


class DepreciationMethod(models.TextChoices):
    NONE = "none", "Non-Depreciable / Policy Exempt"
    STRAIGHT_LINE = "straight_line", "Straight Line (SLM)"
    WRITTEN_DOWN_VALUE = "written_down_value", "Written Down Value (WDV)"


class TransferStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    REQUESTED = "requested", "Requested"
    PENDING_APPROVAL = "pending_approval", "Pending Approval"
    APPROVED = "approved", "Approved"
    IN_TRANSIT = "in_transit", "In Transit"
    RECEIVED = "received", "Received"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class MaintenanceFrequency(models.TextChoices):
    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"
    QUARTERLY = "quarterly", "Quarterly"
    HALF_YEARLY = "half_yearly", "Half-Yearly"
    ANNUAL = "annual", "Annual"
    USAGE_BASED = "usage_based", "Usage Based"


class MaintenanceType(models.TextChoices):
    PREVENTIVE = "preventive", "Preventive Maintenance"
    CORRECTIVE = "corrective", "Corrective Maintenance"
    CALIBRATION = "calibration", "Calibration"
    INSPECTION = "inspection", "Safety Inspection"


class MaintenancePriority(models.TextChoices):
    LOW = "low", "Low Priority"
    MEDIUM = "medium", "Medium Priority"
    HIGH = "high", "High Priority"
    CRITICAL = "critical", "Critical Priority"


class BreakdownStatus(models.TextChoices):
    REPORTED = "reported", "Reported"
    ASSIGNED = "assigned", "Assigned"
    DIAGNOSIS = "diagnosis", "Under Diagnosis"
    REPAIR_IN_PROGRESS = "repair_in_progress", "Repair in Progress"
    AWAITING_PARTS = "awaiting_parts", "Awaiting Spare Parts"
    AWAITING_EXTERNAL = "awaiting_external_service", "Awaiting External Service"
    RESOLVED = "resolved", "Resolved"
    VERIFIED = "verified", "Verified"
    CLOSED = "closed", "Closed"


class WorkOrderStatus(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "In Progress"
    AWAITING_PARTS = "awaiting_parts", "Awaiting Parts"
    COMPLETED = "completed", "Completed"
    VERIFIED = "verified", "Verified"
    CLOSED = "closed", "Closed"
    CANCELLED = "cancelled", "Cancelled"


class CalibrationResult(models.TextChoices):
    PASSED = "passed", "Passed"
    FAILED = "failed", "Failed (Quarantine)"
    CONDITIONAL = "conditional", "Conditional Pass"


class ContractType(models.TextChoices):
    WARRANTY = "warranty", "Manufacturer Warranty"
    AMC = "amc", "Annual Maintenance Contract (AMC)"
    CMC = "cmc", "Comprehensive Maintenance Contract (CMC)"


class ContractStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    EXPIRING_SOON = "expiring_soon", "Expiring Soon"
    EXPIRED = "expired", "Expired"
    RENEWED = "renewed", "Renewed"
    CANCELLED = "cancelled", "Cancelled"


class VerificationOutcome(models.TextChoices):
    VERIFIED = "verified", "Verified"
    LOCATION_MISMATCH = "location_mismatch", "Location Mismatch"
    CONDITION_MISMATCH = "condition_mismatch", "Condition Mismatch"
    NOT_FOUND = "not_found", "Not Found / Missing"
    DAMAGED = "damaged", "Damaged"
    UNREGISTERED_ASSET = "unregistered_asset", "Unregistered Asset"


class DisposalMethod(models.TextChoices):
    SALE = "sale", "Sale"
    SCRAP = "scrap", "Scrap"
    DONATION = "donation", "Donation"
    RETURN_TO_SUPPLIER = "return_to_supplier", "Return to Supplier"
    OTHER = "other", "Other Approved Method"


class DisposalStatus(models.TextChoices):
    REQUESTED = "requested", "Requested"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    COMPLETED = "completed", "Completed"


class AssetCategory(DecoupledAuditableModel):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=140)
    description = models.TextField(blank=True, default="")
    requires_calibration = models.BooleanField(default=False)
    default_useful_life_years = models.PositiveSmallIntegerField(default=5)
    default_depreciation_method = models.CharField(
        max_length=24,
        choices=DepreciationMethod.choices,
        default=DepreciationMethod.STRAIGHT_LINE,
    )

    class Meta:
        db_table = "ast_categories"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Asset(DecoupledAuditableModel):
    """Canonical hospital asset & equipment record."""

    asset_code = models.CharField(max_length=40, unique=True)
    asset_tag_number = models.CharField(max_length=60, unique=True)
    serial_number = models.CharField(max_length=100, unique=True, null=True, blank=True)
    barcode_value = models.CharField(max_length=120, blank=True, default="", db_index=True)
    qr_code_payload = models.CharField(max_length=240, blank=True, default="")

    name = models.CharField(max_length=200)
    category = models.ForeignKey(
        AssetCategory, on_delete=models.PROTECT, related_name="assets"
    )
    asset_type = models.CharField(max_length=100, blank=True, default="")
    description = models.TextField(blank=True, default="")
    manufacturer = models.CharField(max_length=140, blank=True, default="")
    model_number = models.CharField(max_length=140, blank=True, default="")

    acquisition_source = models.CharField(
        max_length=24,
        choices=AcquisitionSource.choices,
        default=AcquisitionSource.PURCHASE,
    )
    procurement_reference = models.CharField(max_length=80, blank=True, default="")
    invoice_reference = models.CharField(max_length=80, blank=True, default="")
    supplier_name = models.CharField(max_length=160, blank=True, default="")
    purchase_date = models.DateField(null=True, blank=True)
    commissioning_date = models.DateField(null=True, blank=True)

    acquisition_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    useful_life_years = models.PositiveSmallIntegerField(default=5)
    residual_value = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    depreciation_method = models.CharField(
        max_length=24,
        choices=DepreciationMethod.choices,
        default=DepreciationMethod.STRAIGHT_LINE,
    )
    accumulated_depreciation = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    net_book_value = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )

    current_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assets",
    )
    location_label = models.CharField(max_length=200, blank=True, default="")
    responsible_employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assigned_assets",
    )

    operational_status = models.CharField(
        max_length=32,
        choices=AssetStatus.choices,
        default=AssetStatus.AVAILABLE,
        db_index=True,
    )
    condition = models.CharField(
        max_length=24,
        choices=AssetCondition.choices,
        default=AssetCondition.GOOD,
    )
    linked_cssd_equipment_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "ast_assets"
        ordering = ["asset_code"]
        indexes = [
            models.Index(
                fields=["category", "operational_status"],
                name="idx_ast_cat_status",
            ),
            models.Index(
                fields=["current_department", "operational_status"],
                name="idx_ast_dept_status",
            ),
        ]

    def clean(self):
        super().clean()
        if self.residual_value and self.acquisition_cost and self.residual_value > self.acquisition_cost:
            raise ValidationError(
                {"residual_value": "Residual value cannot exceed acquisition cost."}
            )
        if self.commissioning_date and self.purchase_date and self.commissioning_date < self.purchase_date:
            raise ValidationError(
                {"commissioning_date": "Commissioning date cannot precede purchase date."}
            )

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "Hospital assets cannot be hard-deleted; use retirement or disposal workflow."
        )


class AssetAllocation(DecoupledAuditableModel):
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="allocations")
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="asset_allocations"
    )
    location_label = models.CharField(max_length=200)
    responsible_employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="asset_allocations",
    )
    allocation_date = models.DateField()
    handover_acknowledged_at = models.DateTimeField(null=True, blank=True)
    is_current = models.BooleanField(default=True, db_index=True)
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_allocations"
        ordering = ["-allocation_date", "-created_at"]


class AssetTransfer(DecoupledAuditableModel):
    transfer_number = models.CharField(max_length=40, unique=True)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="transfers")
    source_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outgoing_asset_transfers",
    )
    destination_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="incoming_asset_transfers",
    )
    source_location = models.CharField(max_length=200, blank=True, default="")
    destination_location = models.CharField(max_length=200)
    reason = models.TextField()
    status = models.CharField(
        max_length=24,
        choices=TransferStatus.choices,
        default=TransferStatus.REQUESTED,
        db_index=True,
    )
    requested_by_id = models.UUIDField(null=True, blank=True)
    approved_by_id = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    received_by_id = models.UUIDField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_transfers"
        ordering = ["-created_at"]


class AssetStatusHistory(BaseUUIDModel):
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="status_history")
    previous_status = models.CharField(max_length=32, blank=True, default="")
    new_status = models.CharField(max_length=32)
    previous_condition = models.CharField(max_length=24, blank=True, default="")
    new_condition = models.CharField(max_length=24, blank=True, default="")
    changed_by_id = models.UUIDField(null=True, blank=True)
    reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_status_history"
        ordering = ["-created_at"]


class MaintenancePlan(DecoupledAuditableModel):
    plan_code = models.CharField(max_length=40, unique=True)
    asset = models.ForeignKey(
        Asset, on_delete=models.PROTECT, related_name="maintenance_plans"
    )
    title = models.CharField(max_length=200)
    frequency = models.CharField(
        max_length=24,
        choices=MaintenanceFrequency.choices,
        default=MaintenanceFrequency.QUARTERLY,
    )
    priority = models.CharField(
        max_length=16,
        choices=MaintenancePriority.choices,
        default=MaintenancePriority.MEDIUM,
    )
    next_due_date = models.DateField(db_index=True)
    assigned_technician = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="maintenance_plans",
    )
    service_provider_name = models.CharField(max_length=160, blank=True, default="")
    instructions = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_maintenance_plans"
        ordering = ["next_due_date", "plan_code"]


class BreakdownRecord(DecoupledAuditableModel):
    breakdown_number = models.CharField(max_length=40, unique=True)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="breakdowns")
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="asset_breakdowns",
    )
    location_label = models.CharField(max_length=200, blank=True, default="")
    reported_by_id = models.UUIDField(null=True, blank=True)
    problem_description = models.TextField()
    severity = models.CharField(
        max_length=16,
        choices=MaintenancePriority.choices,
        default=MaintenancePriority.HIGH,
    )
    status = models.CharField(
        max_length=32,
        choices=BreakdownStatus.choices,
        default=BreakdownStatus.REPORTED,
        db_index=True,
    )
    downtime_minutes = models.PositiveIntegerField(default=0)
    resolution_summary = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "ast_breakdowns"
        ordering = ["-created_at"]


class MaintenanceWorkOrder(DecoupledAuditableModel):
    work_order_number = models.CharField(max_length=40, unique=True)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="work_orders")
    maintenance_type = models.CharField(
        max_length=24,
        choices=MaintenanceType.choices,
        default=MaintenanceType.PREVENTIVE,
    )
    maintenance_plan = models.ForeignKey(
        MaintenancePlan,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="work_orders",
    )
    breakdown = models.ForeignKey(
        BreakdownRecord,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="work_orders",
    )
    priority = models.CharField(
        max_length=16,
        choices=MaintenancePriority.choices,
        default=MaintenancePriority.MEDIUM,
    )
    description = models.TextField()
    assigned_technician = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assigned_work_orders",
    )
    service_provider_name = models.CharField(max_length=160, blank=True, default="")
    status = models.CharField(
        max_length=24,
        choices=WorkOrderStatus.choices,
        default=WorkOrderStatus.OPEN,
        db_index=True,
    )
    planned_date = models.DateField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    work_performed = models.TextField(blank=True, default="")
    spare_parts_summary = models.TextField(blank=True, default="")
    labor_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    parts_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    service_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    verified_by_id = models.UUIDField(null=True, blank=True)
    closure_remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_work_orders"
        ordering = ["-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Maintenance work orders cannot be hard-deleted.")


class CalibrationRecord(DecoupledAuditableModel):
    calibration_number = models.CharField(max_length=40, unique=True)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="calibrations")
    calibration_type = models.CharField(max_length=120)
    calibration_date = models.DateField()
    due_date = models.DateField(db_index=True)
    provider_name = models.CharField(max_length=160)
    result = models.CharField(
        max_length=24,
        choices=CalibrationResult.choices,
        default=CalibrationResult.PASSED,
    )
    certificate_reference = models.CharField(max_length=120, blank=True, default="")
    performed_by_name = models.CharField(max_length=140, blank=True, default="")
    approved_by_id = models.UUIDField(null=True, blank=True)
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_calibrations"
        ordering = ["-calibration_date"]

    def clean(self):
        super().clean()
        if self.due_date and self.calibration_date and self.due_date < self.calibration_date:
            raise ValidationError({"due_date": "Calibration due date cannot precede calibration date."})


class WarrantyAmcContract(DecoupledAuditableModel):
    contract_number = models.CharField(max_length=40, unique=True)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="contracts")
    contract_type = models.CharField(
        max_length=24,
        choices=ContractType.choices,
        default=ContractType.AMC,
    )
    provider_name = models.CharField(max_length=160)
    start_date = models.DateField()
    end_date = models.DateField(db_index=True)
    renewal_date = models.DateField(null=True, blank=True)
    contract_value = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    service_frequency = models.CharField(max_length=80, blank=True, default="")
    coverage_details = models.TextField(blank=True, default="")
    contact_info = models.CharField(max_length=200, blank=True, default="")
    status = models.CharField(
        max_length=24,
        choices=ContractStatus.choices,
        default=ContractStatus.ACTIVE,
        db_index=True,
    )

    class Meta:
        db_table = "ast_contracts"
        ordering = ["end_date", "contract_number"]

    def clean(self):
        super().clean()
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "Contract end date cannot precede start date."})


class AssetVerification(DecoupledAuditableModel):
    verification_code = models.CharField(max_length=40, unique=True)
    audit_period = models.CharField(max_length=80)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="asset_verifications",
    )
    verified_by_id = models.UUIDField(null=True, blank=True)
    verification_date = models.DateField()
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_verifications"
        ordering = ["-verification_date"]


class AssetVerificationResult(BaseUUIDModel):
    verification = models.ForeignKey(
        AssetVerification, on_delete=models.CASCADE, related_name="results"
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verification_results",
    )
    observed_location = models.CharField(max_length=200, blank=True, default="")
    observed_condition = models.CharField(
        max_length=24, choices=AssetCondition.choices, blank=True, default=""
    )
    outcome = models.CharField(
        max_length=24,
        choices=VerificationOutcome.choices,
        default=VerificationOutcome.VERIFIED,
    )
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_verification_results"
        ordering = ["-created_at"]


class AssetDisposalRecord(DecoupledAuditableModel):
    disposal_number = models.CharField(max_length=40, unique=True)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="disposals")
    disposal_method = models.CharField(
        max_length=24,
        choices=DisposalMethod.choices,
        default=DisposalMethod.SCRAP,
    )
    reason = models.TextField()
    book_value_at_disposal = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    disposal_value = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=24,
        choices=DisposalStatus.choices,
        default=DisposalStatus.REQUESTED,
        db_index=True,
    )
    requested_by_id = models.UUIDField(null=True, blank=True)
    approved_by_id = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    disposal_date = models.DateField(null=True, blank=True)
    finance_posting_reference = models.CharField(max_length=120, blank=True, default="")
    remarks = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ast_disposals"
        ordering = ["-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Asset disposal records cannot be hard-deleted.")
