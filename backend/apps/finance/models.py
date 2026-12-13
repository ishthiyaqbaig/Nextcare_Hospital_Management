from decimal import Decimal

from django.db import models

from apps.administration.models import HospitalProfile
from apps.common.models import DecoupledAuditableModel


class AccountType(models.TextChoices):
    ASSET = "asset", "Asset"
    LIABILITY = "liability", "Liability"
    EQUITY = "equity", "Equity"
    REVENUE = "revenue", "Revenue"
    EXPENSE = "expense", "Expense"


class FinancialPeriodStatus(models.TextChoices):
    OPEN = "open", "Open"
    CLOSED = "closed", "Closed"


class JournalEntryStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    POSTED = "posted", "Posted"


class FinanceAccount(DecoupledAuditableModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="finance_accounts")
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=200)
    account_type = models.CharField(max_length=16, choices=AccountType.choices)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    is_postable = models.BooleanField(default=True)

    class Meta:
        db_table = "fin_accounts"
        ordering = ["code"]
        constraints = [models.UniqueConstraint(fields=["hospital", "code"], name="uq_fin_account_hospital_code")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            previous = type(self).objects.filter(pk=self.pk).values("code", "account_type", "name").first()
            if previous and JournalLine.objects.filter(account_id=self.pk).exists():
                changed = any(previous[field] != getattr(self, field) for field in previous)
                if changed:
                    raise PermissionError("An account referenced by journal lines cannot be renamed or reclassified.")
        return super().save(*args, **kwargs)


class FinancePostingMapping(DecoupledAuditableModel):
    """Hospital-owned account pair for an explicitly configured source component."""

    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="finance_posting_mappings")
    source_system = models.CharField(max_length=40)
    component = models.CharField(max_length=80)
    debit_account = models.ForeignKey(FinanceAccount, on_delete=models.PROTECT, related_name="debit_posting_mappings")
    credit_account = models.ForeignKey(FinanceAccount, on_delete=models.PROTECT, related_name="credit_posting_mappings")

    class Meta:
        db_table = "fin_posting_mappings"
        constraints = [
            models.UniqueConstraint(fields=["hospital", "source_system", "component"], name="uq_fin_posting_mapping_component"),
            models.CheckConstraint(condition=~models.Q(debit_account=models.F("credit_account")), name="ck_fin_posting_mapping_distinct_accounts"),
        ]


class FinancialPeriod(DecoupledAuditableModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="financial_periods")
    name = models.CharField(max_length=120)
    starts_on = models.DateField()
    ends_on = models.DateField()
    status = models.CharField(max_length=12, choices=FinancialPeriodStatus.choices, default=FinancialPeriodStatus.OPEN)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "fin_periods"
        ordering = ["-starts_on"]
        constraints = [
            models.UniqueConstraint(fields=["hospital", "name"], name="uq_fin_period_hospital_name"),
            models.CheckConstraint(condition=models.Q(ends_on__gte=models.F("starts_on")), name="ck_fin_period_dates"),
        ]


class JournalEntry(DecoupledAuditableModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="finance_journal_entries")
    entry_number = models.CharField(max_length=80)
    period = models.ForeignKey(FinancialPeriod, on_delete=models.PROTECT, related_name="entries")
    entry_date = models.DateField()
    description = models.CharField(max_length=500)
    source_system = models.CharField(max_length=60, blank=True, default="manual")
    source_reference = models.CharField(max_length=160, blank=True, default="")
    status = models.CharField(max_length=12, choices=JournalEntryStatus.choices, default=JournalEntryStatus.DRAFT)
    total_debit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_credit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "fin_journal_entries"
        ordering = ["-entry_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["hospital", "entry_number"], name="uq_fin_entry_hospital_number"),
            models.UniqueConstraint(fields=["hospital", "source_system", "source_reference"], condition=~models.Q(source_reference=""), name="uq_fin_entry_source_ref"),
            models.CheckConstraint(condition=models.Q(total_debit__gte=0) & models.Q(total_credit__gte=0), name="ck_fin_entry_totals_nonnegative"),
        ]

    def delete(self, *args, **kwargs):
        if self.status == JournalEntryStatus.POSTED:
            raise PermissionError("Posted journal entries cannot be deleted.")
        return super().delete(*args, **kwargs)

    def save(self, *args, **kwargs):
        if not self._state.adding:
            previous = type(self).objects.filter(pk=self.pk).values_list("status", flat=True).first()
            if previous == JournalEntryStatus.POSTED:
                raise PermissionError("Posted journal entries are immutable.")
        return super().save(*args, **kwargs)


class JournalLine(DecoupledAuditableModel):
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(FinanceAccount, on_delete=models.PROTECT, related_name="journal_lines")
    description = models.CharField(max_length=300, blank=True, default="")
    debit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    credit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        db_table = "fin_journal_lines"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=(models.Q(debit__gt=0, credit=0) | models.Q(credit__gt=0, debit=0)), name="ck_fin_line_exactly_one_side"),
        ]

    def delete(self, *args, **kwargs):
        if self.entry.status == JournalEntryStatus.POSTED:
            raise PermissionError("Lines for posted journal entries cannot be deleted.")
        return super().delete(*args, **kwargs)

    def save(self, *args, **kwargs):
        if self.entry_id and JournalEntry.objects.filter(id=self.entry_id, status=JournalEntryStatus.POSTED).exists():
            raise PermissionError("Lines for posted journal entries are immutable.")
        return super().save(*args, **kwargs)
