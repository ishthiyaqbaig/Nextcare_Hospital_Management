import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class RequisitionStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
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
    QUARANTINED = "quarantined", "Quarantined"


class Supplier(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    contact_name = models.CharField(max_length=120, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_suppliers"
        ordering = ["supplier_code"]


class PurchaseRequisition(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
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
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "purchase_requisitions"
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["department", "status"], name="idx_pro_req_dept_status")]


class PurchaseRequisitionLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requisition = models.ForeignKey(
        PurchaseRequisition, on_delete=models.CASCADE, related_name="lines"
    )
    description = models.CharField(max_length=240)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_of_measure = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "purchase_requisition_lines"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="ck_pro_req_qty_positive")
        ]


class SupplierQuotation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requisition = models.ForeignKey(
        PurchaseRequisition, on_delete=models.PROTECT, related_name="quotations"
    )
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="quotations"
    )
    quotation_reference = models.CharField(max_length=100)
    quoted_at = models.DateTimeField()
    valid_until = models.DateField(null=True, blank=True)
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


class PurchaseOrder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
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
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "purchase_orders"
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["supplier", "status"], name="idx_pro_po_supplier_status")]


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


class GoodsReceipt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="goods_receipts"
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


class GoodsReceiptLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    goods_receipt = models.ForeignKey(
        GoodsReceipt, on_delete=models.CASCADE, related_name="lines"
    )
    purchase_order_line = models.ForeignKey(
        PurchaseOrderLine, on_delete=models.PROTECT, related_name="receipt_lines"
    )
    quantity_received = models.DecimalField(max_digits=12, decimal_places=3)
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

    class Meta:
        db_table = "goods_receipt_lines"
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity_received__gt=0), name="ck_pro_receipt_qty_positive"
            )
        ]


class SupplierInvoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="invoices"
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="supplier_invoices"
    )
    invoice_number = models.CharField(max_length=100)
    invoice_date = models.DateField()
    submitted_amount = models.DecimalField(max_digits=14, decimal_places=2)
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
