from decimal import Decimal

from rest_framework import serializers

from .models import (
    GoodsReceipt,
    GoodsReceiptLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    PurchaseRequisitionLine,
    Supplier,
    SupplierInvoice,
    SupplierInvoiceLine,
    SupplierQuotation,
    SupplierQuotationLine,
)


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = (
            "id",
            "supplier_code",
            "name",
            "contact_name",
            "email",
            "phone",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class SupplierCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ("supplier_code", "name", "contact_name", "email", "phone")

    def validate_supplier_code(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Supplier code must not be empty.")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Supplier name must not be empty.")
        return value


class PurchaseRequisitionLineInputSerializer(serializers.Serializer):
    description = serializers.CharField(max_length=240, trim_whitespace=True)
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )
    unit_of_measure = serializers.CharField(max_length=30, trim_whitespace=True)


class PurchaseRequisitionLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseRequisitionLine
        fields = ("id", "description", "quantity", "unit_of_measure")
        read_only_fields = fields


class PurchaseRequisitionSerializer(serializers.ModelSerializer):
    department_id = serializers.UUIDField(read_only=True)
    requested_by_id = serializers.UUIDField(read_only=True)
    lines = PurchaseRequisitionLineSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseRequisition
        fields = (
            "id",
            "department_id",
            "requested_by_id",
            "needed_by",
            "justification",
            "status",
            "submitted_at",
            "lines",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PurchaseRequisitionCreateSerializer(serializers.Serializer):
    department_id = serializers.UUIDField()
    needed_by = serializers.DateField(required=False, allow_null=True)
    justification = serializers.CharField(required=False, allow_blank=True, default="")
    lines = PurchaseRequisitionLineInputSerializer(many=True, allow_empty=False)


class QuotationLineInputSerializer(serializers.Serializer):
    requisition_line_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )
    unit_price = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00")
    )


class SupplierQuotationLineSerializer(serializers.ModelSerializer):
    requisition_line_id = serializers.UUIDField(read_only=True)
    description = serializers.CharField(source="requisition_line.description", read_only=True)
    unit_of_measure = serializers.CharField(
        source="requisition_line.unit_of_measure", read_only=True
    )

    class Meta:
        model = SupplierQuotationLine
        fields = (
            "id",
            "requisition_line_id",
            "description",
            "unit_of_measure",
            "quantity",
            "unit_price",
        )
        read_only_fields = fields


class SupplierQuotationSerializer(serializers.ModelSerializer):
    supplier_id = serializers.UUIDField(read_only=True)
    requisition_id = serializers.UUIDField(read_only=True)
    lines = SupplierQuotationLineSerializer(many=True, read_only=True)

    class Meta:
        model = SupplierQuotation
        fields = (
            "id",
            "requisition_id",
            "supplier_id",
            "quotation_reference",
            "quoted_at",
            "valid_until",
            "notes",
            "lines",
            "created_at",
        )
        read_only_fields = fields


class SupplierQuotationCreateSerializer(serializers.Serializer):
    requisition_id = serializers.UUIDField()
    supplier_id = serializers.UUIDField()
    quotation_reference = serializers.CharField(max_length=100, trim_whitespace=True)
    quoted_at = serializers.DateTimeField()
    valid_until = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    lines = QuotationLineInputSerializer(many=True, allow_empty=False)


class QuotationComparisonLineSerializer(serializers.Serializer):
    requisition_line_id = serializers.UUIDField()
    description = serializers.CharField()
    requested_quantity = serializers.CharField()
    unit_of_measure = serializers.CharField()
    quoted_quantity = serializers.CharField(allow_null=True)
    unit_price = serializers.CharField(allow_null=True)
    extended_amount = serializers.CharField(allow_null=True)


class QuotationComparisonRowSerializer(serializers.Serializer):
    quotation_id = serializers.UUIDField()
    supplier_id = serializers.UUIDField()
    supplier_name = serializers.CharField()
    quotation_reference = serializers.CharField()
    quoted_at = serializers.DateTimeField()
    valid_until = serializers.DateField(allow_null=True)
    quoted_total = serializers.CharField()
    lines = QuotationComparisonLineSerializer(many=True)


class QuotationComparisonSerializer(serializers.Serializer):
    requisition_id = serializers.UUIDField()
    comparison_basis = serializers.CharField()
    quotations = QuotationComparisonRowSerializer(many=True)


class PurchaseOrderLineInputSerializer(serializers.Serializer):
    requisition_line_id = serializers.UUIDField(required=False, allow_null=True)
    description = serializers.CharField(max_length=240, trim_whitespace=True)
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )
    unit_of_measure = serializers.CharField(max_length=30, trim_whitespace=True)
    unit_price = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00")
    )


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    requisition_line_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = PurchaseOrderLine
        fields = (
            "id",
            "requisition_line_id",
            "description",
            "quantity",
            "unit_of_measure",
            "unit_price",
        )
        read_only_fields = fields


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier_id = serializers.UUIDField(read_only=True)
    requisition_id = serializers.UUIDField(read_only=True, allow_null=True)
    quotation_id = serializers.UUIDField(read_only=True, allow_null=True)
    created_by_id = serializers.UUIDField(read_only=True)
    lines = PurchaseOrderLineSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "supplier_id",
            "requisition_id",
            "quotation_id",
            "status",
            "receipt_status",
            "version",
            "created_by_id",
            "lines",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PurchaseOrderCreateSerializer(serializers.Serializer):
    supplier_id = serializers.UUIDField()
    requisition_id = serializers.UUIDField(required=False, allow_null=True)
    quotation_id = serializers.UUIDField(required=False, allow_null=True)
    lines = PurchaseOrderLineInputSerializer(many=True, allow_empty=False)


class GoodsReceiptLineInputSerializer(serializers.Serializer):
    purchase_order_line_id = serializers.UUIDField()
    quantity_received = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )


class GoodsReceiptLineSerializer(serializers.ModelSerializer):
    purchase_order_line_id = serializers.UUIDField(read_only=True)
    inspected_by_id = serializers.UUIDField(read_only=True, allow_null=True)
    description = serializers.CharField(
        source="purchase_order_line.description", read_only=True
    )

    class Meta:
        model = GoodsReceiptLine
        fields = (
            "id",
            "purchase_order_line_id",
            "description",
            "quantity_received",
            "inspection_status",
            "inspection_note",
            "inspected_by_id",
            "inspected_at",
        )
        read_only_fields = fields


class GoodsReceiptSerializer(serializers.ModelSerializer):
    purchase_order_id = serializers.UUIDField(read_only=True)
    received_by_id = serializers.UUIDField(read_only=True)
    lines = GoodsReceiptLineSerializer(many=True, read_only=True)

    class Meta:
        model = GoodsReceipt
        fields = (
            "id",
            "purchase_order_id",
            "delivery_reference",
            "received_at",
            "received_by_id",
            "lines",
            "created_at",
        )
        read_only_fields = fields


class GoodsReceiptCreateSerializer(serializers.Serializer):
    purchase_order_id = serializers.UUIDField()
    delivery_reference = serializers.CharField(max_length=100, required=False, allow_blank=True)
    received_at = serializers.DateTimeField()
    lines = GoodsReceiptLineInputSerializer(many=True, allow_empty=False)


class InspectionLineInputSerializer(serializers.Serializer):
    receipt_line_id = serializers.UUIDField()
    result = serializers.ChoiceField(choices=("passed", "quarantined"))
    note = serializers.CharField(required=False, allow_blank=True, default="")


class GoodsReceiptInspectionSerializer(serializers.Serializer):
    lines = InspectionLineInputSerializer(many=True, allow_empty=False)


class SupplierInvoiceLineInputSerializer(serializers.Serializer):
    purchase_order_line_id = serializers.UUIDField()
    invoiced_quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )
    unit_price = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00")
    )


class SupplierInvoiceLineSerializer(serializers.ModelSerializer):
    purchase_order_line_id = serializers.UUIDField(read_only=True)
    description = serializers.CharField(source="purchase_order_line.description", read_only=True)

    class Meta:
        model = SupplierInvoiceLine
        fields = (
            "id",
            "purchase_order_line_id",
            "description",
            "invoiced_quantity",
            "unit_price",
        )
        read_only_fields = fields


class SupplierInvoiceSerializer(serializers.ModelSerializer):
    supplier_id = serializers.UUIDField(read_only=True)
    purchase_order_id = serializers.UUIDField(read_only=True)
    recorded_by_id = serializers.UUIDField(read_only=True)
    lines = SupplierInvoiceLineSerializer(many=True, read_only=True)

    class Meta:
        model = SupplierInvoice
        fields = (
            "id",
            "supplier_id",
            "purchase_order_id",
            "invoice_number",
            "invoice_date",
            "submitted_amount",
            "recorded_by_id",
            "lines",
            "created_at",
        )
        read_only_fields = fields


class SupplierInvoiceCreateSerializer(serializers.Serializer):
    purchase_order_id = serializers.UUIDField()
    invoice_number = serializers.CharField(max_length=100, trim_whitespace=True)
    invoice_date = serializers.DateField()
    submitted_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00")
    )
    lines = SupplierInvoiceLineInputSerializer(many=True, allow_empty=False)


class SupplierInvoiceMatchLineSerializer(serializers.Serializer):
    purchase_order_line_id = serializers.UUIDField()
    description = serializers.CharField()
    ordered_quantity = serializers.CharField()
    received_quantity = serializers.CharField()
    invoiced_quantity = serializers.CharField()
    ordered_unit_price = serializers.CharField()
    invoiced_unit_price = serializers.CharField()
    line_variances = serializers.ListField(child=serializers.CharField())


class SupplierInvoiceMatchSerializer(serializers.Serializer):
    invoice_id = serializers.UUIDField()
    purchase_order_id = serializers.UUIDField()
    comparison_result = serializers.ChoiceField(
        choices=("pending_inspection", "quarantined_receipt", "variance_detected", "exact_match")
    )
    variance_tolerance_applied = serializers.BooleanField()
    invoice_total = serializers.CharField()
    line_total = serializers.CharField()
    variances = serializers.ListField(child=serializers.CharField())
    lines = SupplierInvoiceMatchLineSerializer(many=True)
    posting_status = serializers.ChoiceField(choices=("not_posted",))
