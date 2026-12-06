from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.common.models import BaseUUIDModel


class PaymentDeleteGuardQuerySet(models.QuerySet):
    """Block bulk physical deletion of immutable financial payment records."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-PAY)."
        )


class NonDeletablePaymentManager(models.Manager):
    def get_queryset(self):
        return PaymentDeleteGuardQuerySet(self.model, using=self._db)


class PaymentMethod(models.TextChoices):
    CASH = "cash", "Cash"
    CARD = "card", "Card"
    UPI = "upi", "UPI"


class PaymentStatus(models.TextChoices):
    COMPLETED = "completed", "Completed"
    PENDING = "pending", "Pending"
    REVERSED = "reversed", "Reversed"
    REFUNDED = "refunded", "Refunded"
    FAILED = "failed", "Failed"


IMMUTABLE_PAYMENT_FIELDS = (
    "payment_number",
    "receipt_number",
    "invoice_id",
    "patient_id",
    "payment_method",
    "amount",
    "currency",
    "transaction_reference",
    "invoice_net_amount_snapshot",
    "invoice_balance_before",
    "invoice_balance_after",
    "recorded_by_id",
    "paid_at",
)


class Payment(BaseUUIDModel):
    """Immutable manual payment collection and receipt snapshot owned by FR-PAY."""

    objects = NonDeletablePaymentManager()

    payment_number = models.CharField(max_length=40, unique=True)
    receipt_number = models.CharField(max_length=40, unique=True)
    invoice = models.ForeignKey(
        "billing.Invoice",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    patient_id = models.UUIDField(db_index=True)
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        db_index=True,
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    transaction_reference = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.COMPLETED,
        db_index=True,
    )
    invoice_net_amount_snapshot = models.DecimalField(max_digits=14, decimal_places=2)
    invoice_balance_before = models.DecimalField(max_digits=14, decimal_places=2)
    invoice_balance_after = models.DecimalField(max_digits=14, decimal_places=2)
    notes = models.CharField(max_length=250, blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_payments",
    )
    paid_at = models.DateTimeField(db_index=True)
    correlation_id = models.UUIDField(null=True, blank=True, db_index=True)

    _loaded_immutable: dict | None = None

    class Meta:
        db_table = "payments"
        ordering = ["-paid_at", "-created_at"]
        indexes = [
            models.Index(fields=["invoice", "paid_at"], name="idx_pay_invoice_paid_at"),
            models.Index(fields=["patient_id", "paid_at"], name="idx_pay_pat_paid_at"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="ck_payment_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(invoice_net_amount_snapshot__gte=Decimal("0.00"))
                    & Q(invoice_balance_before__gte=F("amount"))
                    & Q(invoice_balance_after__gte=Decimal("0.00"))
                ),
                name="ck_payment_snapshots_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(payment_method=PaymentMethod.CASH)
                | ~Q(transaction_reference=""),
                name="ck_payment_noncash_ref_required",
            ),
        ]

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._loaded_immutable = {
            f: getattr(instance, f) for f in IMMUTABLE_PAYMENT_FIELDS
        }
        return instance

    def save(self, *args, **kwargs):
        if not self._state.adding and self._loaded_immutable is not None:
            changed = [
                f
                for f, old_val in self._loaded_immutable.items()
                if getattr(self, f) != old_val
            ]
            if changed:
                raise ValidationError(
                    f"Completed Payment financial fields are immutable: {', '.join(changed)}"
                )
        super().save(*args, **kwargs)
        self._loaded_immutable = {f: getattr(self, f) for f in IMMUTABLE_PAYMENT_FIELDS}

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "Payment records cannot be hard-deleted (POL-11 / FR-PAY)."
        )

    def __str__(self) -> str:
        return f"{self.payment_number} ({self.receipt_number}) INR {self.amount}"
