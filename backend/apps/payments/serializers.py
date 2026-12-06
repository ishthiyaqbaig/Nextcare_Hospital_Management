from decimal import Decimal

from rest_framework import serializers

from apps.billing.serializers import _lookup_uhid_label

from .models import Payment, PaymentMethod


class PaymentSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    invoice_status = serializers.CharField(source="invoice.status", read_only=True)
    invoice_balance_due = serializers.DecimalField(
        source="invoice.balance_due", max_digits=14, decimal_places=2, read_only=True
    )
    uhid_label = serializers.SerializerMethodField()
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = (
            "id",
            "payment_number",
            "receipt_number",
            "invoice_id",
            "invoice_number",
            "invoice_status",
            "invoice_balance_due",
            "patient_id",
            "uhid_label",
            "payment_method",
            "amount",
            "currency",
            "transaction_reference",
            "status",
            "invoice_net_amount_snapshot",
            "invoice_balance_before",
            "invoice_balance_after",
            "notes",
            "recorded_by_id",
            "recorded_by_name",
            "paid_at",
            "created_at",
        )

    def get_uhid_label(self, obj: Payment) -> str | None:
        return _lookup_uhid_label(obj.patient_id)

    def get_recorded_by_name(self, obj: Payment) -> str:
        if obj.recorded_by_id is None:
            return ""
        full_name = (
            f"{(obj.recorded_by.first_name or '').strip()} "
            f"{(obj.recorded_by.last_name or '').strip()}"
        ).strip()
        return full_name or obj.recorded_by.username


class PaymentCreateSerializer(serializers.Serializer):
    invoice_id = serializers.UUIDField()
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices)
    transaction_reference = serializers.CharField(
        max_length=120,
        required=False,
        allow_blank=True,
        default="",
    )
    notes = serializers.CharField(
        max_length=250,
        required=False,
        allow_blank=True,
        default="",
    )
    patient_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class PaymentMethodSummarySerializer(serializers.Serializer):
    amount = serializers.CharField()
    count = serializers.IntegerField()


class CollectionsSummaryMethodsSerializer(serializers.Serializer):
    cash = PaymentMethodSummarySerializer()
    card = PaymentMethodSummarySerializer()
    upi = PaymentMethodSummarySerializer()


class CollectionsSummarySerializer(serializers.Serializer):
    timezone = serializers.CharField()
    from_date = serializers.DateField()
    to_date = serializers.DateField()
    currency = serializers.CharField()
    total_collected = serializers.CharField()
    payment_count = serializers.IntegerField()
    methods = CollectionsSummaryMethodsSerializer()
    refund_adjusted = serializers.BooleanField()
    note = serializers.CharField()
