from contextlib import contextmanager
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.administration.models import Department
from apps.common.audit import record_audit_event

from .models import (
    GoodsReceipt,
    GoodsReceiptLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseOrderStatus,
    PurchaseRequisition,
    PurchaseRequisitionLine,
    ReceiptInspectionStatus,
    RequisitionStatus,
    Supplier,
    SupplierInvoice,
    SupplierInvoiceLine,
    SupplierQuotation,
    SupplierQuotationLine,
)


class ProcurementPolicyPending(Exception):
    """Raised when a transition requires a procurement policy not yet approved."""


def _format_amount(value: Decimal) -> str:
    """Format exact Decimal amounts without insignificant zeros or rounding."""
    whole, separator, fraction = format(value, "f").partition(".")
    fraction = fraction.rstrip("0")
    if len(fraction) < 2:
        fraction = fraction.ljust(2, "0")
    return f"{whole}.{fraction}"


@contextmanager
def _atomic_validated():
    try:
        with transaction.atomic():
            yield
    except IntegrityError as exc:
        raise ValidationError("The procurement record conflicts with an existing record.") from exc


def _audit(request, *, action, resource_type, instance, snapshot):
    record_audit_event(
        request=request,
        actor_user=request.user,
        actor_role_code=request.active_grant.user_role.role.code,
        action=action,
        module_code="FR-PRO",
        resource_type=resource_type,
        resource_id=instance.id,
        after_snapshot=snapshot,
    )


def _create_with_audit(request, *, model, data, resource_type, action, snapshot):
    try:
        with transaction.atomic():
            instance = model.objects.create(**data)
            _audit(
                request,
                action=action,
                resource_type=resource_type,
                instance=instance,
                snapshot=snapshot(instance),
            )
    except IntegrityError as exc:
        raise ValidationError("The procurement record conflicts with an existing record.") from exc
    return instance


def create_supplier(*, request, data):
    return _create_with_audit(
        request,
        model=Supplier,
        data=data,
        resource_type="Supplier",
        action="procurement.supplier.created",
        snapshot=lambda supplier: {"supplier_code": supplier.supplier_code},
    )


def create_requisition(*, request, data):
    lines_data = data.pop("lines")
    department = get_object_or_404(
        Department, id=data.pop("department_id")
    )
    with _atomic_validated():
        requisition = PurchaseRequisition.objects.create(
            department=department, requested_by=request.user, **data
        )
        PurchaseRequisitionLine.objects.bulk_create(
            [PurchaseRequisitionLine(requisition=requisition, **line) for line in lines_data]
        )
        _audit(
            request,
            action="procurement.requisition.created",
            resource_type="PurchaseRequisition",
            instance=requisition,
            snapshot={"status": requisition.status, "line_count": len(lines_data)},
        )
    return requisition


def submit_requisition(*, request, requisition):
    with transaction.atomic():
        requisition = PurchaseRequisition.objects.select_for_update().get(pk=requisition.pk)
        if requisition.status != RequisitionStatus.DRAFT:
            raise ValidationError("Only a draft requisition can be submitted.")
        requisition.status = RequisitionStatus.SUBMITTED
        requisition.submitted_at = timezone.now()
        requisition.save(update_fields=["status", "submitted_at", "updated_at"])
        _audit(
            request,
            action="procurement.requisition.submitted",
            resource_type="PurchaseRequisition",
            instance=requisition,
            snapshot={"status": requisition.status},
        )
    return requisition


def create_quotation(*, request, data):
    lines_data = data.pop("lines")
    requisition = get_object_or_404(PurchaseRequisition, id=data.pop("requisition_id"))
    supplier = get_object_or_404(Supplier, id=data.pop("supplier_id"), is_active=True)
    if requisition.status not in (RequisitionStatus.SUBMITTED, RequisitionStatus.APPROVED):
        raise ValidationError("Quotations require a submitted requisition.")
    requisition_lines = {
        str(line.id): line for line in requisition.lines.all()
    }
    line_map = {}
    for line_data in lines_data:
        line_id = str(line_data.pop("requisition_line_id"))
        requisition_line = requisition_lines.get(line_id)
        if requisition_line is None:
            raise ValidationError({"lines": "Each quoted line must belong to the requisition."})
        line_map[requisition_line.id] = {**line_data, "requisition_line": requisition_line}
    if len(line_map) != len(lines_data):
        raise ValidationError({"lines": "A requisition line may appear once per quotation."})
    with _atomic_validated():
        quotation = SupplierQuotation.objects.create(
            requisition=requisition, supplier=supplier, **data
        )
        SupplierQuotationLine.objects.bulk_create(
            [
                SupplierQuotationLine(quotation=quotation, **line)
                for line in line_map.values()
            ]
        )
        _audit(
            request,
            action="procurement.quotation.recorded",
            resource_type="SupplierQuotation",
            instance=quotation,
            snapshot={"requisition_id": str(requisition.id), "line_count": len(line_map)},
        )
    return quotation


def compare_quotations(requisition):
    lines = list(requisition.lines.order_by("id"))
    quotation_rows = []
    for quotation in requisition.quotations.select_related("supplier").prefetch_related(
        "lines__requisition_line"
    ):
        quote_lines = {line.requisition_line_id: line for line in quotation.lines.all()}
        quote_total = Decimal("0.00")
        comparisons = []
        for request_line in lines:
            quote_line = quote_lines.get(request_line.id)
            extended = (
                quote_line.quantity * quote_line.unit_price if quote_line is not None else None
            )
            if extended is not None:
                quote_total += extended
            comparisons.append(
                {
                    "requisition_line_id": str(request_line.id),
                    "description": request_line.description,
                    "requested_quantity": str(request_line.quantity),
                    "unit_of_measure": request_line.unit_of_measure,
                    "quoted_quantity": str(quote_line.quantity) if quote_line else None,
                    "unit_price": str(quote_line.unit_price) if quote_line else None,
                    "extended_amount": _format_amount(extended) if extended is not None else None,
                }
            )
        quotation_rows.append(
            {
                "quotation_id": str(quotation.id),
                "supplier_id": str(quotation.supplier_id),
                "supplier_name": quotation.supplier.name,
                "quotation_reference": quotation.quotation_reference,
                "quoted_at": quotation.quoted_at.isoformat(),
                "valid_until": quotation.valid_until.isoformat()
                if quotation.valid_until
                else None,
                "quoted_total": _format_amount(quote_total),
                "lines": comparisons,
            }
        )
    return {
        "requisition_id": str(requisition.id),
        "comparison_basis": "Quoted unit prices and extended amounts only; no automatic award.",
        "quotations": quotation_rows,
    }


def create_purchase_order(*, request, data):
    lines_data = data.pop("lines")
    supplier = get_object_or_404(Supplier, id=data.pop("supplier_id"), is_active=True)
    requisition_id = data.pop("requisition_id", None)
    quotation_id = data.pop("quotation_id", None)
    requisition = (
        get_object_or_404(PurchaseRequisition, id=requisition_id)
        if requisition_id
        else None
    )
    quotation = get_object_or_404(SupplierQuotation, id=quotation_id) if quotation_id else None
    if quotation and requisition is None:
        requisition = quotation.requisition
    if quotation and (
        quotation.supplier_id != supplier.id
        or (requisition and quotation.requisition_id != requisition.id)
    ):
        raise ValidationError("The selected quotation does not match this supplier and requisition.")
    if requisition and requisition.status in (
        RequisitionStatus.REJECTED,
        RequisitionStatus.CANCELLED,
    ):
        raise ValidationError("A rejected or cancelled requisition cannot be ordered.")
    mapped_lines = []
    req_lines = {str(line.id): line for line in requisition.lines.all()} if requisition else {}
    quote_lines = {
        str(line.requisition_line_id): line for line in quotation.lines.all()
    } if quotation else {}
    for line_data in lines_data:
        req_line_id = line_data.pop("requisition_line_id", None)
        req_line = req_lines.get(str(req_line_id)) if req_line_id else None
        if req_line_id and req_line is None:
            raise ValidationError({"lines": "Each requisition line must belong to the selected requisition."})
        if quotation:
            quoted_line = quote_lines.get(str(req_line_id))
            if quoted_line is None or (
                line_data["quantity"] != quoted_line.quantity
                or line_data["unit_price"] != quoted_line.unit_price
                or line_data["description"] != req_line.description
                or line_data["unit_of_measure"] != req_line.unit_of_measure
            ):
                raise ValidationError({"lines": "Order lines from a selected quotation must match that quotation."})
        mapped_lines.append({**line_data, "requisition_line": req_line})
    with _atomic_validated():
        order = PurchaseOrder.objects.create(
            supplier=supplier,
            requisition=requisition,
            quotation=quotation,
            created_by=request.user,
        )
        PurchaseOrderLine.objects.bulk_create(
            [PurchaseOrderLine(purchase_order=order, **line) for line in mapped_lines]
        )
        _audit(
            request,
            action="procurement.purchase_order.created",
            resource_type="PurchaseOrder",
            instance=order,
            snapshot={"status": order.status, "line_count": len(mapped_lines)},
        )
    return order


def submit_purchase_order(*, request, order):
    with transaction.atomic():
        order = PurchaseOrder.objects.select_for_update().get(pk=order.pk)
        if order.status != PurchaseOrderStatus.DRAFT:
            raise ValidationError("Only a draft purchase order can be submitted for approval.")
        order.status = PurchaseOrderStatus.PENDING_APPROVAL
        order.save(update_fields=["status", "updated_at"])
        _audit(
            request,
            action="procurement.purchase_order.submitted",
            resource_type="PurchaseOrder",
            instance=order,
            snapshot={"status": order.status},
        )
    return order


def approve_record(*, request, record, record_type):
    """Fail closed until policy defines monetary limits and approval separation."""
    raise ProcurementPolicyPending(
        f"{record_type} approval is unavailable until the procurement approval policy is approved."
    )


def create_goods_receipt(*, request, data):
    lines_data = data.pop("lines")
    with _atomic_validated():
        order = get_object_or_404(
            PurchaseOrder.objects.select_for_update().prefetch_related("lines"),
            id=data.pop("purchase_order_id"),
        )
        if order.status == PurchaseOrderStatus.CANCELLED:
            raise ValidationError("Goods cannot be recorded against a cancelled purchase order.")
        if order.status != PurchaseOrderStatus.APPROVED:
            raise ValidationError("Goods can only be received against an approved purchase order.")
        order_lines = {str(line.id): line for line in order.lines.all()}
        receipt_lines = []
        requested_by_line = {}
        for line_data in lines_data:
            line_id = str(line_data.pop("purchase_order_line_id"))
            order_line = order_lines.get(line_id)
            if order_line is None:
                raise ValidationError({"lines": "Each receipt line must belong to the purchase order."})
            if line_id in requested_by_line:
                raise ValidationError({"lines": "A purchase order line may appear once per receipt."})
            requested_by_line[line_id] = line_data["quantity_received"]
            already_received = (
                GoodsReceiptLine.objects.filter(purchase_order_line=order_line).aggregate(
                    total=Sum("quantity_received")
                )["total"]
                or Decimal("0.000")
            )
            if already_received + requested_by_line[line_id] > order_line.quantity:
                raise ValidationError(
                    {"lines": "Received quantity cannot exceed the ordered quantity. Over-receipt policy is pending."}
                )
            receipt_lines.append(
                GoodsReceiptLine(purchase_order_line=order_line, **line_data)
            )
        receipt = GoodsReceipt.objects.create(
            purchase_order=order,
            received_by=request.user,
            **data,
        )
        for line in receipt_lines:
            line.goods_receipt = receipt
        GoodsReceiptLine.objects.bulk_create(receipt_lines)
        total_received = sum(
            (
                GoodsReceiptLine.objects.filter(purchase_order_line=line).aggregate(
                    total=Sum("quantity_received")
                )["total"]
                or Decimal("0.000")
            )
            for line in order.lines.all()
        )
        total_ordered = sum((line.quantity for line in order.lines.all()), Decimal("0.000"))
        if total_received == total_ordered:
            order.receipt_status = "received"
            order.save(update_fields=["receipt_status", "updated_at"])
        elif total_received > 0:
            order.receipt_status = "partially_received"
            order.save(update_fields=["receipt_status", "updated_at"])
        _audit(
            request,
            action="procurement.goods_receipt.recorded",
            resource_type="GoodsReceipt",
            instance=receipt,
            snapshot={"purchase_order_id": str(order.id), "line_count": len(receipt_lines)},
        )
    return receipt


def inspect_goods_receipt(*, request, receipt, lines_data):
    if not lines_data:
        raise ValidationError({"lines": "At least one receipt line is required."})
    with _atomic_validated():
        receipt_lines = {str(line.id): line for line in receipt.lines.select_for_update()}
        selected = []
        selected_ids = set()
        for data in lines_data:
            line_id = str(data["receipt_line_id"])
            if line_id in selected_ids:
                raise ValidationError({"lines": "A receipt line may be inspected once per request."})
            selected_ids.add(line_id)
            line = receipt_lines.get(line_id)
            if line is None:
                raise ValidationError({"lines": "Each inspection line must belong to the receipt."})
            if line.inspection_status != ReceiptInspectionStatus.PENDING:
                raise ValidationError({"lines": "This receipt line has already been inspected."})
            selected.append((line, data))
        for line, data in selected:
            line.inspection_status = data["result"]
            line.inspection_note = data.get("note", "")
            line.inspected_by = request.user
            line.inspected_at = timezone.now()
            line.save(
                update_fields=[
                    "inspection_status",
                    "inspection_note",
                    "inspected_by",
                    "inspected_at",
                ]
            )
            _audit(
                request,
                action="procurement.goods_receipt.inspected",
                resource_type="GoodsReceiptLine",
                instance=line,
                snapshot={"result": line.inspection_status},
            )
    return receipt


def create_supplier_invoice(*, request, data):
    lines_data = data.pop("lines")
    order = get_object_or_404(
        PurchaseOrder.objects.prefetch_related("lines"), id=data.pop("purchase_order_id")
    )
    order_lines = {str(line.id): line for line in order.lines.all()}
    mapped_lines = []
    for line_data in lines_data:
        line_id = str(line_data.pop("purchase_order_line_id"))
        order_line = order_lines.get(line_id)
        if order_line is None:
            raise ValidationError({"lines": "Each invoice line must belong to the purchase order."})
        mapped_lines.append({**line_data, "purchase_order_line": order_line})
    with _atomic_validated():
        invoice = SupplierInvoice.objects.create(
            supplier=order.supplier,
            purchase_order=order,
            recorded_by=request.user,
            **data,
        )
        SupplierInvoiceLine.objects.bulk_create(
            [SupplierInvoiceLine(invoice=invoice, **line) for line in mapped_lines]
        )
        _audit(
            request,
            action="procurement.supplier_invoice.recorded",
            resource_type="SupplierInvoice",
            instance=invoice,
            snapshot={"purchase_order_id": str(order.id), "line_count": len(mapped_lines)},
        )
    return invoice


def compare_supplier_invoice(invoice):
    order_lines = {line.id: line for line in invoice.purchase_order.lines.all()}
    received = {}
    inspection_pending = False
    quarantined = False
    for receipt_line in GoodsReceiptLine.objects.filter(
        purchase_order_line__purchase_order=invoice.purchase_order
    ):
        received[receipt_line.purchase_order_line_id] = (
            received.get(receipt_line.purchase_order_line_id, Decimal("0.000"))
            + receipt_line.quantity_received
        )
        inspection_pending |= receipt_line.inspection_status == ReceiptInspectionStatus.PENDING
        quarantined |= receipt_line.inspection_status == ReceiptInspectionStatus.QUARANTINED
    line_results = []
    line_sum = Decimal("0.00")
    variances = []
    for invoice_line in invoice.lines.select_related("purchase_order_line"):
        order_line = order_lines[invoice_line.purchase_order_line_id]
        invoiced_value = invoice_line.invoiced_quantity * invoice_line.unit_price
        line_sum += invoiced_value
        line_variances = []
        received_qty = received.get(order_line.id, Decimal("0.000"))
        if invoice_line.invoiced_quantity != received_qty:
            line_variances.append("invoiced_quantity_differs_from_received_quantity")
        if invoice_line.unit_price != order_line.unit_price:
            line_variances.append("invoice_unit_price_differs_from_order")
        if line_variances:
            variances.extend(line_variances)
        line_results.append(
            {
                "purchase_order_line_id": str(order_line.id),
                "description": order_line.description,
                "ordered_quantity": str(order_line.quantity),
                "received_quantity": str(received_qty),
                "invoiced_quantity": str(invoice_line.invoiced_quantity),
                "ordered_unit_price": str(order_line.unit_price),
                "invoiced_unit_price": str(invoice_line.unit_price),
                "line_variances": line_variances,
            }
        )
    invoiced_line_ids = {line.purchase_order_line_id for line in invoice.lines.all()}
    for order_line in invoice.purchase_order.lines.all():
        if order_line.id not in invoiced_line_ids:
            variances.append("purchase_order_line_missing_from_invoice")
    if invoice.submitted_amount != line_sum:
        variances.append("invoice_header_amount_differs_from_line_total")
    if inspection_pending:
        result = "pending_inspection"
    elif quarantined:
        result = "quarantined_receipt"
    elif variances:
        result = "variance_detected"
    else:
        result = "exact_match"
    return {
        "invoice_id": str(invoice.id),
        "purchase_order_id": str(invoice.purchase_order_id),
        "comparison_result": result,
        "variance_tolerance_applied": False,
        "invoice_total": str(invoice.submitted_amount),
        "line_total": str(line_sum),
        "variances": variances,
        "lines": line_results,
        "posting_status": "not_posted",
    }
