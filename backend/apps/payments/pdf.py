from decimal import Decimal
from xml.sax.saxutils import escape

from apps.billing.pdf import (
    _actor_label,
    _resolve_hospital_header,
    _resolve_patient_summary,
)
from apps.common.pdf import build_hospital_pdf_document, format_ist_datetime

from .models import Payment, PaymentStatus


def _format_inr(amount: Decimal) -> str:
    return f"INR {amount.quantize(Decimal('0.01'))}"


def render_payment_receipt_pdf(payment: Payment) -> bytes:
    """Render an immutable A4 ReportLab payment receipt using historical transaction snapshots."""
    hospital_name, hospital_lines = _resolve_hospital_header()
    patient_name, uhid_label = _resolve_patient_summary(payment.patient_id)

    watermark_text: str | None = None
    doc_title = "PAYMENT RECEIPT"
    if payment.status == PaymentStatus.REVERSED:
        watermark_text = "REVERSED"
        doc_title = "REVERSED PAYMENT RECEIPT"
    elif payment.status == PaymentStatus.REFUNDED:
        watermark_text = "REFUNDED"
        doc_title = "REFUNDED PAYMENT RECEIPT"

    metadata_rows: list[tuple[str, str]] = [
        ("Receipt Number", escape(payment.receipt_number)),
        ("Payment Number", escape(payment.payment_number)),
        ("Invoice Number", escape(payment.invoice.invoice_number)),
        ("Payment Status", escape(payment.status.upper())),
        ("Payment Date", escape(format_ist_datetime(payment.paid_at))),
        ("Patient Name", escape(patient_name)),
        ("Patient UHID", escape(uhid_label)),
        ("Payment Method", escape(payment.payment_method.upper())),
    ]
    if payment.transaction_reference.strip():
        metadata_rows.append(
            ("Transaction Reference", escape(payment.transaction_reference.strip()))
        )
    metadata_rows.append(("Received By", escape(_actor_label(payment.recorded_by))))

    table_headers = [
        "Receipt #",
        "Invoice #",
        "Method",
        "Reference",
        "Amount Received (INR)",
    ]
    table_rows = [
        [
            escape(payment.receipt_number),
            escape(payment.invoice.invoice_number),
            escape(payment.payment_method.upper()),
            escape(payment.transaction_reference.strip() or "Counter Cash"),
            str(payment.amount.quantize(Decimal("0.01"))),
        ]
    ]

    summary_rows = [
        ("Invoice Total (Net)", _format_inr(payment.invoice_net_amount_snapshot)),
        ("Balance Before This Payment", _format_inr(payment.invoice_balance_before)),
        ("Amount Received", _format_inr(payment.amount)),
        (
            "Balance After This Payment (Transaction-Time)",
            _format_inr(payment.invoice_balance_after),
        ),
    ]

    notes = [
        "Manually recorded hospital payment receipt; balances above reflect the exact invoice state at the time this receipt was issued.",
        f"Currency: {escape(payment.currency)} • Payment Record ID: {escape(str(payment.id))}",
    ]
    if payment.notes.strip():
        notes.append(f"Remarks: {escape(payment.notes.strip())}")

    return build_hospital_pdf_document(
        hospital_name=hospital_name,
        hospital_lines=hospital_lines,
        document_title=doc_title,
        document_number=payment.receipt_number,
        metadata_rows=metadata_rows,
        table_headers=table_headers,
        table_rows=table_rows,
        col_widths_mm=[34, 34, 24, 52, 34],
        summary_rows=summary_rows,
        notes=notes,
        watermark_text=watermark_text,
    )
