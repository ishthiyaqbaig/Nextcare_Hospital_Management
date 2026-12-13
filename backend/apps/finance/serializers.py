from rest_framework import serializers

from .models import FinanceAccount, FinancialPeriod, JournalEntry, JournalLine


class FinanceAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinanceAccount
        fields = ["id", "code", "name", "account_type", "parent", "is_postable", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class FinanceAccountPatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinanceAccount
        fields = ["name", "is_postable", "is_active"]

    def validate_name(self, value):
        if self.instance and self.instance.journal_lines.exists() and value != self.instance.name:
            raise serializers.ValidationError("An account referenced by journal lines cannot be renamed.")
        return value


class FinancialPeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialPeriod
        fields = ["id", "name", "starts_on", "ends_on", "status", "closed_at", "closed_by_id", "is_active", "created_at"]
        read_only_fields = ["id", "status", "closed_at", "closed_by_id", "is_active", "created_at"]

    def validate(self, attrs):
        end = attrs.get("ends_on", self.instance.ends_on if self.instance else None)
        start = attrs.get("starts_on", self.instance.starts_on if self.instance else None)
        if end is not None and start is not None and end < start:
            raise serializers.ValidationError("Period end date must be on or after its start date.")
        return attrs


class JournalLineInputSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    debit = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default="0.00", min_value=0)
    credit = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default="0.00", min_value=0)


class JournalEntryCreateSerializer(serializers.Serializer):
    entry_number = serializers.CharField(max_length=80)
    period_id = serializers.UUIDField()
    entry_date = serializers.DateField()
    description = serializers.CharField(max_length=500)
    source_system = serializers.CharField(max_length=60, required=False, default="manual")
    source_reference = serializers.CharField(max_length=160, required=False, allow_blank=True, default="")
    lines = JournalLineInputSerializer(many=True, min_length=2)


class JournalEntryUpdateSerializer(serializers.Serializer):
    entry_number = serializers.CharField(max_length=80, required=False)
    period_id = serializers.UUIDField(required=False)
    entry_date = serializers.DateField(required=False)
    description = serializers.CharField(max_length=500, required=False)
    source_system = serializers.CharField(max_length=60, required=False)
    source_reference = serializers.CharField(max_length=160, required=False, allow_blank=True)
    lines = JournalLineInputSerializer(many=True, min_length=2, required=False)


class JournalLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    account_name = serializers.CharField(source="account.name", read_only=True)

    class Meta:
        model = JournalLine
        fields = ["id", "account", "account_code", "account_name", "description", "debit", "credit"]


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True, read_only=True)

    class Meta:
        model = JournalEntry
        fields = ["id", "entry_number", "period", "entry_date", "description", "source_system", "source_reference", "status", "total_debit", "total_credit", "posted_at", "lines", "created_at"]
