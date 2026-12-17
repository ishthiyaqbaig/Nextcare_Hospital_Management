import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class NonDeletableProcurementQuerySet(models.QuerySet):
    """Block hard deletion on procurement audit, master, and financial trace tables."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (FR-PRO)."
        )


class NonDeletableProcurementManager(models.Manager):
    def get_queryset(self):
        return NonDeletableProcurementQuerySet(self.model, using=self._db)


class NonDeletableProcurementModel(models.Model):
    objects = NonDeletableProcurementManager()

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        raise PermissionError(
            f"{self.__class__.__name__} records cannot be hard-deleted (FR-PRO)."
        )


class RequisitionStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class RfqStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    ISSUED = "issued", "Issued"
    CLOSED = "closed", "Closed"
    CANCELLED = "cancelled", "Cancelled"


class PurchaseOrderStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    PENDING_APPROVAL = "pending_approval", "Pending approval policy"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class ReceiptStatus(models.TextChoices):
    NOT_RECEIVED = "not_received", "Not received"
    PARTIALLY_RECEIVED = "partially_received", "Partially received"
    RECEIVED = "received", "Received"


class ReceiptInspectionStatus(models.TextChoices):
    PENDING = "pending", "Pending inspection"
    PASSED = "passed", "Passed"
    PARTIALLY_ACCEPTED = "partially_accepted", "Partially accepted"
    QUARANTINED = "quarantined", "Quarantined"
    REJECTED = "rejected", "Rejected"


class PurchaseReturnStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    DISPATCHED = "dispatched", "Dispatched"
    ACKNOWLEDGED = "acknowledged", "Acknowledged"


class ReturnConditionSource(models.TextChoices):
    ACCEPTED = "accepted", "Accepted (Inventory Reversal)"
    QUARANTINED = "quarantined", "Quarantined"
    REJECTED = "rejected", "Rejected"


class SupplierInvoiceMatchStatus(models.TextChoices):
    PENDING_INSPECTION = "pending_inspection", "Pending inspection"
    QUARANTINED_RECEIPT = "quarantined_receipt", "Quarantined receipt"
    VARIANCE_DETECTED = "variance_detected", "Variance detected"
    EXACT_MATCH = "exact_match", "Exact match"


class ApHandoffStatus(models.TextChoices):
    NOT_POSTED = "not_posted", "Not posted"
    PENDING_FINANCE_INTEGRATION = "pending_finance_integration", "Pending Finance AP integration"
    POSTED = "posted", "Posted to Finance AP"


class Supplier(NonDeletableProcurementModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hospital = models.ForeignKey(
        "administration.HospitalProfile",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="procurement_suppliers",
    )
    supplier_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    contact_name = models.CharField(max_length=120, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    gstin = models.CharField(max_length=20, blank=True, default="")
    pan_number = models.CharField(max_length=16, blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="")
    payment_terms_days = models.PositiveSmallIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_suppliers"
        ordering = ["supplier_code"]

    def __str__(self) -> str:
        return f"{self.supplier_code} — {self.name}"


class ProcurementApprovalPolicy(NonDeletableProcurementModel):
    """Hospital-configured approval limit & maker-checker policy (fail closed until approved)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hospital = models.ForeignKey(
        "administration.HospitalProfile",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="procurement_approval_policies",
    )
    policy_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    max_requisition_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    max_po_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    require_maker_checker = models.BooleanField(default=True)
    is_approved = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    configured_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="configured_procurement_policies",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_procurement_policies",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_approval_policies"
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(approved_by__isnull=True)
                | ~Q(approved_by=F("configured_by")),
                name="ck_pro_policy_maker_checker",
            ),
            models.CheckConstraint(
                condition=Q(max_requisition_amount__isnull=True)
                | Q(max_requisition_amount__gte=0),
                name="ck_pro_policy_req_amt_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(max_po_amount__isnull=True) | Q(max_po_amount__gte=0),
                name="ck_pro_policy_po_amt_nonneg",
            ),
        ]


class PurchaseRequisition(NonDeletableProcurementModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requisition_number = models.CharField(max_length=40, blank=True, default="")
    department = models.ForeignKey(
        "administration.Department",
        on_delete=models.PROTECT,
        related_name="purchase_requisitions",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="purchase_requisitions",
    )
    needed_by = models.DateField(null=True, blank=True)
    justification = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20, choices=RequisitionStatus.choices, default=RequisitionStatus.DRAFT
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_purchase_requisitions",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rejected_purchase_requisitions",
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    decision_notes = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "purchase_requisitions"
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["department", "status"], name="idx_pro_req_dept_status")]
        constraints = [
            models.UniqueConstraint(
                fields=["requisition_number"],
                condition=~Q(requisition_number=""),
                name="uq_pro_req_number_nonblank",
            ),
            models.CheckConstraint(
                condition=Q(approved_by__isnull=True)
                | ~Q(approved_by=F("requested_by")),
                name="ck_pro_req_maker_checker",
            ),
        ]


class PurchaseRequisitionLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requisition = models.ForeignKey(
        PurchaseRequisition, on_delete=models.CASCADE, related_name="lines"
    )
    inventory_item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="requisition_lines",
    )
    description = models.CharField(max_length=240)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_of_measure = models.CharField(max_length=30)
    estimated_unit_price = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "purchase_requisition_lines"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="ck_pro_req_qty_positive"),
            models.CheckConstraint(
                condition=Q(estimated_unit_price__isnull=True)
                | Q(estimated_unit_price__gte=0),
                name="ck_pro_req_est_price_nonneg",
            ),
        ]


class RequestForQuotation(NonDeletableProcurementModel):
    """Formal Request for Quotation (RFQ) soliciting competitive supplier quotes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rfq_number = models.CharField(max_length=40, unique=True)
    requisition = models.ForeignKey(
        PurchaseRequisition, on_delete=models.PROTECT, related_name="rfqs"
    )
    title = models.CharField(max_length=180)
    invited_suppliers = models.ManyToManyField(
        Supplier, related_name="rfqs", blank=True
    )
    status = models.CharField(
        max_length=20, choices=RfqStatus.choices, default=RfqStatus.DRAFT
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_rfqs",
    )
    issued_at = models.DateTimeField(null=True, blank=True)
    response_deadline = models.DateField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_rfqs"
        ordering = ["-created_at", "id"]


class SupplierQuotation(NonDeletableProcurementModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rfq = models.ForeignKey(
        RequestForQuotation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="quotations",
    )
    requisition = models.ForeignKey(
        PurchaseRequisition, on_delete=models.PROTECT, related_name="quotations"
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="quotations"
    )
    quotation_reference = models.CharField(max_length=100)
    quoted_at = models.DateTimeField()
    valid_until = models.DateField(null=True, blank=True)
    is_selected = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "supplier_quotations"
        ordering = ["-quoted_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "quotation_reference"], name="uq_pro_supplier_quote_ref"
            )
        ]


class SupplierQuotationLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quotation = models.ForeignKey(
        SupplierQuotation, on_delete=models.CASCADE, related_name="lines"
    )
    requisition_line = models.ForeignKey(
        PurchaseRequisitionLine, on_delete=models.PROTECT, related_name="quotations"
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        db_table = "supplier_quotation_lines"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="ck_pro_quote_qty_positive"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="ck_pro_quote_price_nonneg"),
            models.UniqueConstraint(
                fields=["quotation", "requisition_line"], name="uq_pro_quote_req_line"
            ),
        ]


class PurchaseOrder(NonDeletableProcurementModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    po_number = models.CharField(max_length=40, blank=True, default="")
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="purchase_orders"
    )
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_orders",
    )
    quotation = models.ForeignKey(
        SupplierQuotation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_orders",
    )
    target_store = models.ForeignKey(
        "inventory.Store",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_orders",
    )
    status = models.CharField(
        max_length=24,
        choices=PurchaseOrderStatus.choices,
        default=PurchaseOrderStatus.DRAFT,
    )
    receipt_status = models.CharField(
        max_length=24,
        choices=ReceiptStatus.choices,
        default=ReceiptStatus.NOT_RECEIVED,
    )
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_purchase_orders",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_purchase_orders",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rejected_purchase_orders",
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    decision_notes = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "purchase_orders"
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["supplier", "status"], name="idx_pro_po_supplier_status")]
        constraints = [
            models.UniqueConstraint(
                fields=["po_number"],
                condition=~Q(po_number=""),
                name="uq_pro_po_number_nonblank",
            ),
            models.CheckConstraint(
                condition=Q(approved_by__isnull=True) | ~Q(approved_by=F("created_by")),
                name="ck_pro_po_maker_checker",
            ),
        ]


class PurchaseOrderLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="lines"
    )
    requisition_line = models.ForeignKey(
        PurchaseRequisitionLine,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_order_lines",
    )
    inventory_item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_order_lines",
    )
    description = models.CharField(max_length=240)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_of_measure = models.CharField(max_length=30)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        db_table = "purchase_order_lines"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="ck_pro_po_qty_positive"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="ck_pro_po_price_nonneg"),
        ]


class GoodsReceipt(NonDeletableProcurementModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    grn_number = models.CharField(max_length=40, blank=True, default="")
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="goods_receipts"
    )
    target_store = models.ForeignKey(
        "inventory.Store",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="goods_receipts",
    )
    delivery_reference = models.CharField(max_length=100, blank=True, default="")
    received_at = models.DateTimeField()
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "goods_receipts"
        ordering = ["-received_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["grn_number"],
                condition=~Q(grn_number=""),
                name="uq_pro_grn_number_nonblank",
            ),
        ]


class GoodsReceiptLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    goods_receipt = models.ForeignKey(
        GoodsReceipt, on_delete=models.CASCADE, related_name="lines"
    )
    purchase_order_line = models.ForeignKey(
        PurchaseOrderLine, on_delete=models.PROTECT, related_name="receipt_lines"
    )
    quantity_received = models.DecimalField(max_digits=12, decimal_places=3)
    accepted_quantity = models.DecimalField(
        max_digits=12, decimal_places=3, default=Decimal("0.000")
    )
    rejected_quantity = models.DecimalField(
        max_digits=12, decimal_places=3, default=Decimal("0.000")
    )
    quarantined_quantity = models.DecimalField(
        max_digits=12, decimal_places=3, default=Decimal("0.000")
    )
    batch_number = models.CharField(max_length=80, blank=True, default="")
    expiry_date = models.DateField(null=True, blank=True)
    inspection_status = models.CharField(
        max_length=20,
        choices=ReceiptInspectionStatus.choices,
        default=ReceiptInspectionStatus.PENDING,
    )
    inspection_note = models.TextField(blank=True, default="")
    inspected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="inspected_goods_receipt_lines",
    )
    inspected_at = models.DateTimeField(null=True, blank=True)
    inventory_posted = models.BooleanField(default=False)
    inventory_movement_number = models.CharField(max_length=40, blank=True, default="")
    inventory_batch_id = models.UUIDField(null=True, blank=True)
    inventory_posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "goods_receipt_lines"
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity_received__gt=0), name="ck_pro_receipt_qty_positive"
            ),
            models.CheckConstraint(
                condition=Q(accepted_quantity__gte=0)
                & Q(rejected_quantity__gte=0)
                & Q(quarantined_quantity__gte=0),
                name="ck_pro_grn_split_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(
                    quantity_received__gte=F("accepted_quantity")
                    + F("rejected_quantity")
                    + F("quarantined_quantity")
                ),
                name="ck_pro_grn_split_lte_recv",
            ),
        ]

    def effective_accepted_quantity(self) -> Decimal:
        """Normalize legacy passed rows where explicit accepted_quantity was unset."""
        if (
            self.inspection_status == ReceiptInspectionStatus.PASSED
            and self.accepted_quantity == Decimal("0.000")
            and self.rejected_quantity == Decimal("0.000")
            and self.quarantined_quantity == Decimal("0.000")
        ):
            return self.quantity_received
        return self.accepted_quantity


class PurchaseReturn(NonDeletableProcurementModel):
    """Formal return of rejected or quarantined goods to supplier (never uninspected)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    return_number = models.CharField(max_length=40, unique=True)
    goods_receipt = models.ForeignKey(
        GoodsReceipt, on_delete=models.PROTECT, related_name="purchase_returns"
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="purchase_returns"
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="purchase_returns"
    )
    status = models.CharField(
        max_length=20,
        choices=PurchaseReturnStatus.choices,
        default=PurchaseReturnStatus.DRAFT,
    )
    reason = models.CharField(max_length=255)
    dispatch_reference = models.CharField(max_length=100, blank=True, default="")
    dispatched_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_purchase_returns",
    )
    dispatched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="dispatched_purchase_returns",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_returns"
        ordering = ["-created_at", "id"]


class PurchaseReturnLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_return = models.ForeignKey(
        PurchaseReturn, on_delete=models.CASCADE, related_name="lines"
    )
    goods_receipt_line = models.ForeignKey(
        GoodsReceiptLine, on_delete=models.PROTECT, related_name="return_lines"
    )
    return_source = models.CharField(
        max_length=20,
        choices=ReturnConditionSource.choices,
        default=ReturnConditionSource.REJECTED,
    )
    quantity_returned = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.CharField(max_length=255, blank=True, default="")
    inventory_reversed = models.BooleanField(default=False)
    inventory_movement_number = models.CharField(max_length=40, blank=True, default="")
    inventory_batch_id = models.UUIDField(null=True, blank=True)
    inventory_reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "procurement_return_lines"
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity_returned__gt=0), name="ck_pro_ret_qty_pos"
            ),
            models.UniqueConstraint(
                fields=["purchase_return", "goods_receipt_line"],
                name="uq_pro_ret_grn_line",
            ),
        ]


class SupplierInvoice(NonDeletableProcurementModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hospital = models.ForeignKey(
        "administration.HospitalProfile",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="procurement_supplier_invoices",
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="invoices"
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="supplier_invoices"
    )
    invoice_number = models.CharField(max_length=100)
    invoice_date = models.DateField()
    submitted_amount = models.DecimalField(max_digits=14, decimal_places=2)
    match_status = models.CharField(
        max_length=32,
        choices=SupplierInvoiceMatchStatus.choices,
        default=SupplierInvoiceMatchStatus.PENDING_INSPECTION,
    )
    matched_at = models.DateTimeField(null=True, blank=True)
    ap_handoff_status = models.CharField(
        max_length=32,
        choices=ApHandoffStatus.choices,
        default=ApHandoffStatus.NOT_POSTED,
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_supplier_invoices",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "supplier_invoices"
        ordering = ["-invoice_date", "invoice_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "invoice_number"], name="uq_pro_supplier_invoice_number"
            ),
            models.CheckConstraint(
                condition=Q(submitted_amount__gte=0), name="ck_pro_invoice_amount_nonneg"
            ),
        ]


class SupplierInvoiceLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        SupplierInvoice, on_delete=models.CASCADE, related_name="lines"
    )
    purchase_order_line = models.ForeignKey(
        PurchaseOrderLine, on_delete=models.PROTECT, related_name="invoice_lines"
    )
    invoiced_quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        db_table = "supplier_invoice_lines"
        constraints = [
            models.CheckConstraint(
                condition=Q(invoiced_quantity__gt=0), name="ck_pro_invoice_qty_positive"
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gte=0), name="ck_pro_invoice_price_nonneg"
            ),
            models.UniqueConstraint(
                fields=["invoice", "purchase_order_line"], name="uq_pro_invoice_po_line"
            ),
        ]


class AccountsPayableHandoff(NonDeletableProcurementModel):
    """Published AP handoff contract record awaiting FR-FIN ledger consumer."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    handoff_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        "administration.HospitalProfile",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="procurement_ap_handoffs",
    )
    supplier_invoice = models.OneToOneField(
        SupplierInvoice, on_delete=models.PROTECT, related_name="ap_handoff"
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="ap_handoffs"
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="ap_handoffs"
    )
    gross_invoice_amount = models.DecimalField(max_digits=14, decimal_places=2)
    return_credit_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    net_payable_amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(
        max_length=32,
        choices=ApHandoffStatus.choices,
        default=ApHandoffStatus.PENDING_FINANCE_INTEGRATION,
    )
    outbox_event_id = models.UUIDField(null=True, blank=True)
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="initiated_ap_handoffs",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_ap_handoffs",
    )
    notes = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_ap_handoffs"
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(gross_invoice_amount__gte=0)
                & Q(return_credit_amount__gte=0)
                & Q(net_payable_amount__gte=0),
                name="ck_pro_ap_amounts_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(approved_by__isnull=True)
                | ~Q(approved_by=F("initiated_by")),
                name="ck_pro_ap_maker_checker",
            ),
        ]
