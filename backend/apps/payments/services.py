import logging
import re
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from django.db import OperationalError, connection, transaction
from django.db.models import Count, DecimalField, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from redis.exceptions import RedisError

from apps.administration.models import Department
from apps.administration.services import allocate_sequence_number
from apps.audit.models import AuditOutcome
from apps.billing.models import Invoice, InvoiceStatus
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.realtime import emit_workspace_event

from .models import Payment, PaymentMethod, PaymentStatus

logger = logging.getLogger("nextcare.payments")

IST_ZONE = ZoneInfo("Asia/Kolkata")
TRANSIENT_PG_SQLSTATES = frozenset({"40001", "40P01"})
MAX_SERIALIZATION_RETRIES = 3

RAW_CARD_PAN_RE = re.compile(r"\b\d{13,19}\b")
FORBIDDEN_REF_TOKEN_RE = re.compile(r"\b(cvv|pin|mpin|password|secret)\b", re.I)


def _pgcode_from_exc(exc: BaseException) -> str | None:
    cause = getattr(exc, "__cause__", None) or exc
    return getattr(cause, "pgcode", None)


def _is_transient_pg_error(exc: OperationalError) -> bool:
    return _pgcode_from_exc(exc) in TRANSIENT_PG_SQLSTATES


def _safe_emit_payment_realtime(
    *,
    payment_id: str,
    status: str,
    correlation_id: str | None = None,
) -> None:
    """Emit zero-PHI payment.recorded invalidation event after commit."""
    dept_id = (
        Department.objects.filter(code="BIL", is_active=True)
        .values_list("id", flat=True)
        .first()
    )
    payload: dict[str, Any] = {
        "event_id": str(uuid.uuid4()),
        "event_type": "payment.recorded",
        "schema_version": 1,
        "resource_type": "payment",
        "resource_id": str(payment_id),
        "version": 1,
        "occurred_at": timezone.now().astimezone(UTC).isoformat(),
        "correlation_id": str(correlation_id or uuid.uuid4()),
        "status": status,
    }
    if dept_id is not None:
        payload["department_id"] = str(dept_id)

    for group_name in ("workspace_billing", "workspace_finance"):
        try:
            emit_workspace_event(group_name, payload)
        except (OSError, ConnectionError, TimeoutError, RedisError):
            logger.warning(
                "Unable to dispatch realtime payment notification due to transport failure",
                extra={"group": group_name, "payment_id": payment_id},
                exc_info=True,
            )


def _normalize_payment_amount(raw_amount: Any) -> Decimal:
    try:
        dec = Decimal(str(raw_amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Payment amount must be a valid decimal monetary value.",
            status_code=400,
            field_errors={"amount": ["Enter a valid monetary amount (2 decimal places)."]},
        ) from exc
    if dec <= Decimal("0.00"):
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Payment amount must be strictly greater than 0.00 INR.",
            status_code=400,
            field_errors={"amount": ["Amount must be greater than 0.00."]},
        )
    return dec


def _validate_method_and_reference(
    *, payment_method: str, raw_reference: str | None
) -> tuple[str, str]:
    method = (payment_method or "").strip().lower()
    if method not in PaymentMethod.values:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=f"Unsupported payment_method '{payment_method}'. Allowed: cash, card, upi.",
            status_code=400,
            field_errors={"payment_method": ["Choose one of: cash, card, upi."]},
        )

    ref = (raw_reference or "").strip()
    if len(ref) > 120:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="transaction_reference must not exceed 120 characters.",
            status_code=400,
            field_errors={"transaction_reference": ["Ensure this value has at most 120 characters."]},
        )
    if method in (PaymentMethod.CARD, PaymentMethod.UPI) and not ref:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=f"Transaction reference is required for {method.upper()} payments.",
            status_code=400,
            field_errors={"transaction_reference": ["Transaction reference is required for card and UPI payments."]},
        )
    digits_collapsed = re.sub(r"[\s-]+", "", ref)
    if RAW_CARD_PAN_RE.search(digits_collapsed) or FORBIDDEN_REF_TOKEN_RE.search(ref):
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Do not enter full card numbers, CVV, PIN, or banking credentials in reference.",
            status_code=400,
            field_errors={"transaction_reference": ["Store a safe bank/UPI/POS reference code only."]},
        )
    return method, ref


def record_payment(
    *,
    invoice_id: uuid.UUID,
    amount: Any,
    payment_method: str,
    transaction_reference: str | None = "",
    notes: str | None = "",
    patient_id: uuid.UUID | None = None,
    actor_user,
    request=None,
) -> Payment:
    """Atomically lock Invoice, verify balance, allocate PAY/RCP numbers, and record Payment."""
    normalized_amount = _normalize_payment_amount(amount)
    normalized_method, normalized_ref = _validate_method_and_reference(
        payment_method=payment_method,
        raw_reference=transaction_reference,
    )
    normalized_notes = (notes or "").strip()[:250]
    corr_uuid = getattr(request, "request_id", None) if request is not None else None
    corr_str = str(corr_uuid) if corr_uuid else None

    for attempt in range(MAX_SERIALIZATION_RETRIES):
        try:
            with transaction.atomic():
                invoice = (
                    Invoice.objects.select_for_update(of=("self",))
                    .filter(id=invoice_id)
                    .first()
                )
                if invoice is None:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Invoice was not found.",
                        status_code=404,
                    )

                if patient_id is not None and patient_id != invoice.patient_id:
                    raise NextCareApiError(
                        code="VALIDATION_ERROR",
                        message="Submitted patient_id does not match the target invoice patient.",
                        status_code=400,
                        field_errors={"patient_id": ["Patient does not match invoice."]},
                    )

                if invoice.status == InvoiceStatus.DRAFT:
                    raise NextCareApiError(
                        code="INVOICE_NOT_FINALIZED",
                        message="Draft invoices must be finalized before recording payment.",
                        status_code=409,
                        details={"current_status": invoice.status},
                    )
                if invoice.status in (InvoiceStatus.CANCELLED, InvoiceStatus.ADJUSTED):
                    raise NextCareApiError(
                        code="INVOICE_INVALID_TRANSITION",
                        message=f"Payments cannot be recorded on an invoice with status '{invoice.status}'.",
                        status_code=409,
                        details={"current_status": invoice.status},
                    )
                if invoice.status == InvoiceStatus.PAID:
                    raise NextCareApiError(
                        code="INVOICE_ALREADY_PAID",
                        message="Invoice is already fully paid.",
                        status_code=409,
                        details={"current_status": invoice.status},
                    )
                if invoice.status not in (InvoiceStatus.FINAL, InvoiceStatus.PART_PAID):
                    raise NextCareApiError(
                        code="INVOICE_INVALID_TRANSITION",
                        message=f"Invoice status '{invoice.status}' is not eligible for payment.",
                        status_code=409,
                    )

                prior_payments = list(
                    Payment.objects.select_for_update(of=("self",))
                    .filter(invoice=invoice, status=PaymentStatus.COMPLETED)
                    .order_by("id")
                )
                collected_so_far = sum(
                    (p.amount for p in prior_payments), Decimal("0.00")
                ).quantize(Decimal("0.01"))
                outstanding = (invoice.net_amount - collected_so_far).quantize(
                    Decimal("0.01")
                )

                if invoice.net_amount == Decimal("0.00") or outstanding <= Decimal("0.00"):
                    raise NextCareApiError(
                        code="INVOICE_ZERO_BALANCE",
                        message="Invoice has zero outstanding balance and does not accept payments.",
                        status_code=409,
                        details={"outstanding_balance": str(max(outstanding, Decimal("0.00")))},
                    )

                if normalized_amount > outstanding:
                    raise NextCareApiError(
                        code="PAYMENT_EXCEEDS_OUTSTANDING",
                        message=(
                            f"Payment amount INR {normalized_amount} exceeds outstanding balance "
                            f"INR {outstanding}."
                        ),
                        status_code=422,
                        field_errors={
                            "amount": [
                                f"Amount cannot exceed outstanding balance (INR {outstanding})."
                            ]
                        },
                        details={"outstanding_balance": str(outstanding)},
                    )

                payment_number, _, _ = allocate_sequence_number(
                    "PAYMENT", default_prefix="PAY", default_padding=6
                )
                receipt_number, _, _ = allocate_sequence_number(
                    "RECEIPT", default_prefix="RCP", default_padding=6
                )
                balance_after = (outstanding - normalized_amount).quantize(
                    Decimal("0.01")
                )
                paid_at = timezone.now()

                payment = Payment.objects.create(
                    payment_number=payment_number,
                    receipt_number=receipt_number,
                    invoice=invoice,
                    patient_id=invoice.patient_id,
                    payment_method=normalized_method,
                    amount=normalized_amount,
                    currency="INR",
                    transaction_reference=normalized_ref,
                    status=PaymentStatus.COMPLETED,
                    invoice_net_amount_snapshot=invoice.net_amount,
                    invoice_balance_before=outstanding,
                    invoice_balance_after=balance_after,
                    notes=normalized_notes,
                    recorded_by=actor_user,
                    paid_at=paid_at,
                    correlation_id=corr_uuid,
                )

                before_inv_status = invoice.status
                invoice.balance_due = balance_after
                invoice.status = (
                    InvoiceStatus.PAID
                    if balance_after == Decimal("0.00")
                    else InvoiceStatus.PART_PAID
                )
                invoice.save(update_fields=["balance_due", "status", "updated_at"])

                record_audit_event(
                    request=request,
                    actor_user=actor_user,
                    action="payment.recorded",
                    module_code="FR-PAY",
                    resource_type="Payment",
                    resource_id=payment.id,
                    outcome=AuditOutcome.SUCCESS,
                    before_snapshot={
                        "invoice_id": str(invoice.id),
                        "invoice_status": before_inv_status,
                        "outstanding_balance": str(outstanding),
                    },
                    after_snapshot={
                        "payment_number": payment.payment_number,
                        "receipt_number": payment.receipt_number,
                        "invoice_id": str(invoice.id),
                        "invoice_number": invoice.invoice_number,
                        "invoice_status": invoice.status,
                        "payment_method": payment.payment_method,
                        "amount": str(payment.amount),
                        "balance_after": str(balance_after),
                    },
                )

                transaction.on_commit(
                    lambda pid=str(payment.id), corr=corr_str: _safe_emit_payment_realtime(
                        payment_id=pid,
                        status=PaymentStatus.COMPLETED,
                        correlation_id=corr,
                    )
                )
                return (
                    Payment.objects.select_related("invoice", "recorded_by").get(
                        id=payment.id
                    )
                )
        except OperationalError as exc:
            if _is_transient_pg_error(exc) and attempt < MAX_SERIALIZATION_RETRIES - 1:
                connection.close()
                time.sleep(0.05 * (attempt + 1))
                continue
            raise

    raise RuntimeError("Exceeded PostgreSQL retry limit while recording payment.")


def compute_collections_summary(
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict[str, Any]:
    """Compute IST daily/period collections strictly from completed Payment records."""
    today_ist = timezone.now().astimezone(IST_ZONE).date()
    start_date = from_date or to_date or today_ist
    end_date = to_date or start_date
    if end_date < start_date:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="'to' date must be on or after 'from' date.",
            status_code=400,
            field_errors={"to": ["Must be on or after from date."]},
        )

    start_dt = datetime.combine(start_date, dt_time.min, tzinfo=IST_ZONE)
    end_dt = datetime.combine(end_date + timedelta(days=1), dt_time.min, tzinfo=IST_ZONE)

    qs = Payment.objects.filter(
        status=PaymentStatus.COMPLETED,
        paid_at__gte=start_dt,
        paid_at__lt=end_dt,
    )
    zero = Decimal("0.00")
    out_field = DecimalField(max_digits=14, decimal_places=2)

    agg = qs.aggregate(
        total_collected=Coalesce(Sum("amount"), zero, output_field=out_field),
        payment_count=Count("id"),
        cash_amount=Coalesce(
            Sum("amount", filter=Q(payment_method=PaymentMethod.CASH)),
            zero,
            output_field=out_field,
        ),
        cash_count=Count("id", filter=Q(payment_method=PaymentMethod.CASH)),
        card_amount=Coalesce(
            Sum("amount", filter=Q(payment_method=PaymentMethod.CARD)),
            zero,
            output_field=out_field,
        ),
        card_count=Count("id", filter=Q(payment_method=PaymentMethod.CARD)),
        upi_amount=Coalesce(
            Sum("amount", filter=Q(payment_method=PaymentMethod.UPI)),
            zero,
            output_field=out_field,
        ),
        upi_count=Count("id", filter=Q(payment_method=PaymentMethod.UPI)),
    )

    return {
        "timezone": "Asia/Kolkata",
        "from_date": start_date.isoformat(),
        "to_date": end_date.isoformat(),
        "currency": "INR",
        "total_collected": str(Decimal(agg["total_collected"]).quantize(Decimal("0.01"))),
        "payment_count": int(agg["payment_count"]),
        "methods": {
            "cash": {
                "amount": str(Decimal(agg["cash_amount"]).quantize(Decimal("0.01"))),
                "count": int(agg["cash_count"]),
            },
            "card": {
                "amount": str(Decimal(agg["card_amount"]).quantize(Decimal("0.01"))),
                "count": int(agg["card_count"]),
            },
            "upi": {
                "amount": str(Decimal(agg["upi_amount"]).quantize(Decimal("0.01"))),
                "count": int(agg["upi_count"]),
            },
        },
        "refund_adjusted": False,
        "note": "Gross completed collections for the selected IST business window; refund adjustments arrive in A4.",
    }
