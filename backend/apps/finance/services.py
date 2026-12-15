from decimal import Decimal, InvalidOperation

from django.db import models, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.administration.models import HospitalProfile
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.integration.models import (
    InboxStatus,
    IntegrationInbox,
    IntegrationOutbox,
    OutboxStatus,
)
from apps.payroll.models import AccountingBatchStatus, PayrollAccountingBatch

from .models import (
    FinanceAccount,
    FinancePostingMapping,
    FinancialPeriod,
    FinancialPeriodStatus,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
)


def consume_settlement_outbox(outbox_id):
    """Post a persisted INS/GOV settlement only through hospital-configured account pairs."""
    import hashlib
    import json

    from django.core.exceptions import ObjectDoesNotExist

    try:
        with transaction.atomic():
            event = IntegrationOutbox.objects.select_for_update(skip_locked=True).filter(
                id=outbox_id, event_type__in=("ins.claim.settled.v1", "gov.claim.settled.v1")
            ).first()
            if event is None or event.status == OutboxStatus.PUBLISHED:
                return "idempotent"
            payload = event.payload
            source = payload.get("source_module")
            if source not in {"FR-INS", "FR-GOV"} or str(payload.get("event_id")) != str(event.event_id):
                raise ValidationError({"event": "Settlement source identity is invalid."})
            settlement_id = payload.get("settlement_id")
            if source == "FR-INS":
                from apps.insurance.models import (
                    InsuranceSettlement,
                    SettlementFinancePostingStatus,
                )

                settlement = InsuranceSettlement.objects.select_for_update().select_related("claim").get(id=settlement_id)
                amounts = {
                    "settled_amount": settlement.settled_amount,
                    "tds_deducted_amount": settlement.tds_deducted_amount,
                    "disallowed_amount": settlement.disallowed_amount,
                }
                status_field = "finance_posting_status"
                posted_value = SettlementFinancePostingStatus.POSTED
                expected_event_type = "ins.claim.settled.v1"
            else:
                from apps.government_schemes.models import (
                    GovSchemeSettlement,
                    GovSettlementFinancePostingStatus,
                )

                settlement = GovSchemeSettlement.objects.select_for_update().select_related("claim").get(id=settlement_id)
                amounts = {
                    "settled_amount": settlement.settled_amount,
                    "tds_or_deduction_amount": settlement.tds_or_deduction_amount,
                    "disallowed_amount": settlement.disallowed_amount,
                }
                status_field = "finance_posting_status"
                posted_value = GovSettlementFinancePostingStatus.POSTED
                expected_event_type = "gov.claim.settled.v1"
            if event.event_type != expected_event_type or settlement.outbox_event_id != event.event_id:
                raise ValidationError({"event": "Settlement event does not match its persisted source record."})
            entry_ref = str(settlement.id)
            existing = JournalEntry.objects.filter(
                hospital_id=settlement.hospital_id, source_system=source, source_reference=entry_ref
            ).first()
            if existing:
                event.status = OutboxStatus.PUBLISHED
                event.published_at = event.published_at or timezone.now()
                event.save(update_fields=["status", "published_at"])
                if getattr(settlement, status_field) != posted_value:
                    setattr(settlement, status_field, posted_value)
                    settlement.save(update_fields=[status_field, "updated_at"])
                return "idempotent"

            settlement_date = settlement.settlement_date
            periods = FinancialPeriod.objects.select_for_update().filter(
                hospital_id=settlement.hospital_id, starts_on__lte=settlement_date,
                ends_on__gte=settlement_date, status=FinancialPeriodStatus.OPEN,
            )
            if periods.count() != 1:
                raise ValidationError({"period": "Exactly one open Finance period must cover the settlement date."})
            period = periods.first()
            posting_lines = []
            for component, raw_amount in amounts.items():
                amount = _amount(raw_amount, component)
                if amount == 0:
                    continue
                mapping = FinancePostingMapping.objects.select_for_update().select_related(
                    "debit_account", "credit_account"
                ).filter(
                    hospital_id=settlement.hospital_id, source_system=source,
                    component=component, is_active=True,
                ).first()
                if mapping is None:
                    raise ValidationError({"account_mapping": f"Configure {source} mapping for {component} before posting."})
                for account in (mapping.debit_account, mapping.credit_account):
                    if account.hospital_id != settlement.hospital_id or not account.is_active or not account.is_postable:
                        raise ValidationError({"account_mapping": "Settlement mapping contains an unavailable account."})
                posting_lines.extend((
                    {"account": mapping.debit_account, "debit": amount, "credit": Decimal("0.00"), "description": component},
                    {"account": mapping.credit_account, "debit": Decimal("0.00"), "credit": amount, "description": component},
                ))
            if not posting_lines:
                raise ValidationError({"settlement": "Settlement has no positive accounting components."})
            entry = JournalEntry.objects.create(
                hospital_id=settlement.hospital_id, period=period,
                entry_number=f"{source[3:]}-{settlement.settlement_number}",
                entry_date=settlement_date, description=f"{source} settlement {settlement.settlement_number}",
                source_system=source, source_reference=entry_ref,
                created_by_id=settlement.settled_by_id, updated_by_id=settlement.settled_by_id,
            )
            for line in posting_lines:
                JournalLine.objects.create(
                    entry=entry, account=line["account"], debit=line["debit"], credit=line["credit"],
                    description=line["description"], created_by_id=settlement.settled_by_id,
                    updated_by_id=settlement.settled_by_id,
                )
            post_journal_entry(hospital_id=settlement.hospital_id, entry_id=entry.id, actor=settlement.settled_by, request=None)
            inbox, created = IntegrationInbox.objects.get_or_create(
                consumer_name="FR-FIN", event_id=event.event_id,
                defaults={"event_type": event.event_type, "idempotency_key": f"{source}:{entry_ref}",
                    "payload_sha256": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
                    "payload": payload, "correlation_id": event.correlation_id,
                    "status": InboxStatus.PROCESSED, "processed_at": timezone.now()},
            )
            if not created and inbox.status != InboxStatus.PROCESSED:
                inbox.status = InboxStatus.PROCESSED
                inbox.processed_at = timezone.now()
                inbox.save(update_fields=["status", "processed_at"])
            setattr(settlement, status_field, posted_value)
            settlement.save(update_fields=[status_field, "updated_at"])
            event.status = OutboxStatus.PUBLISHED
            event.published_at = timezone.now()
            event.save(update_fields=["status", "published_at"])
            return "processed"
    except ObjectDoesNotExist:
        _mark_settlement_event_retry(outbox_id, "SETTLEMENT_SOURCE_NOT_FOUND")
        return "pending"
    except ValidationError:
        _mark_settlement_event_retry(outbox_id, "FINANCE_CONFIGURATION_REQUIRED")
        return "pending"


def _mark_settlement_event_retry(outbox_id, error_code):
    IntegrationOutbox.objects.filter(id=outbox_id, status=OutboxStatus.PENDING).update(
        attempt_count=models.F("attempt_count") + 1, last_error_code=error_code[:80]
    )


def assert_settlement_posting_configured(*, hospital_id, source_system, components):
    """Fail closed before explicitly requested posting when a nonzero component is unmapped."""
    for component, amount in components.items():
        if _amount(amount, component) <= 0:
            continue
        mapping = FinancePostingMapping.objects.select_related("debit_account", "credit_account").filter(
            hospital_id=hospital_id, source_system=source_system, component=component, is_active=True
        ).first()
        if mapping is None or any(
            account.hospital_id != hospital_id or not account.is_active or not account.is_postable
            for account in (mapping.debit_account, mapping.credit_account)
        ):
            raise NextCareApiError(
                code="FR_FIN_LEDGER_UNAVAILABLE",
                message=f"Configure active FR-FIN account mappings for {source_system} component {component} before settlement posting.",
                status_code=424,
            )


def _amount(value, field):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({field: "A valid decimal amount is required."}) from exc
    if not amount.is_finite() or amount < 0 or amount.as_tuple().exponent < -2:
        raise ValidationError({field: "Amount must be non-negative with at most two decimal places."})
    return amount.quantize(Decimal("0.01"))


def _create_lines(*, entry, hospital_id, actor, lines):
    for line in lines:
        account = FinanceAccount.objects.filter(
            id=line["account_id"], hospital_id=hospital_id, is_active=True, is_postable=True
        ).first()
        if account is None:
            raise ValidationError({"lines": "Every line must use an active, postable account in this hospital."})
        debit = _amount(line.get("debit", "0"), "debit")
        credit = _amount(line.get("credit", "0"), "credit")
        if (debit > 0) == (credit > 0):
            raise ValidationError({"lines": "Each line must contain exactly one positive debit or credit."})
        JournalLine.objects.create(
            entry=entry, account=account, description=line.get("description", ""),
            debit=debit, credit=credit, created_by_id=actor.id, updated_by_id=actor.id,
        )


@transaction.atomic
def create_journal_entry(*, hospital_id, actor, request, data):
    period = FinancialPeriod.objects.select_for_update().filter(
        id=data["period_id"], hospital_id=hospital_id
    ).first()
    if period is None or period.status != FinancialPeriodStatus.OPEN:
        raise ValidationError({"period_id": "An open financial period is required."})
    entry_date = data["entry_date"]
    if not period.starts_on <= entry_date <= period.ends_on:
        raise ValidationError({"entry_date": "Entry date must fall within the selected period."})
    lines = data.get("lines", [])
    if len(lines) < 2:
        raise ValidationError({"lines": "At least two journal lines are required."})
    entry = JournalEntry.objects.create(
        hospital_id=hospital_id,
        period=period,
        entry_number=data["entry_number"],
        entry_date=entry_date,
        description=data["description"],
        source_system=data.get("source_system", "manual"),
        source_reference=data.get("source_reference", ""),
        created_by_id=actor.id,
        updated_by_id=actor.id,
    )
    _create_lines(entry=entry, hospital_id=hospital_id, actor=actor, lines=lines)
    record_audit_event(
        request=request, actor_user=actor, action="finance.journal_entry.created",
        module_code="FR-FIN", resource_type="JournalEntry", resource_id=entry.id,
        after_snapshot={"entry_number": entry.entry_number, "status": entry.status, "line_count": len(lines)},
    )
    return entry


@transaction.atomic
def update_draft_journal_entry(*, hospital_id, entry_id, actor, request, data):
    entry = JournalEntry.objects.select_for_update().filter(
        id=entry_id, hospital_id=hospital_id
    ).first()
    if entry is None:
        raise ValidationError({"entry_id": "Journal entry was not found."})
    if entry.status != JournalEntryStatus.DRAFT:
        raise ValidationError({"status": "Only draft journal entries can be edited."})
    period_id = data.get("period_id", entry.period_id)
    period = FinancialPeriod.objects.select_for_update().filter(
        id=period_id, hospital_id=hospital_id, status=FinancialPeriodStatus.OPEN
    ).first()
    if period is None:
        raise ValidationError({"period_id": "An open financial period is required."})
    entry_date = data.get("entry_date", entry.entry_date)
    if not period.starts_on <= entry_date <= period.ends_on:
        raise ValidationError({"entry_date": "Entry date must fall within the selected period."})
    before = {
        "entry_number": entry.entry_number,
        "period_id": str(entry.period_id),
        "entry_date": entry.entry_date.isoformat(),
        "description": entry.description,
        "line_count": entry.lines.count(),
    }
    for field in ("entry_number", "description", "source_system", "source_reference"):
        if field in data:
            setattr(entry, field, data[field])
    entry.period = period
    entry.entry_date = entry_date
    entry.updated_by_id = actor.id
    entry.save()
    if "lines" in data:
        entry.lines.all().delete()
        _create_lines(entry=entry, hospital_id=hospital_id, actor=actor, lines=data["lines"])
    record_audit_event(
        request=request, actor_user=actor, action="finance.journal_entry.updated",
        module_code="FR-FIN", resource_type="JournalEntry", resource_id=entry.id,
        before_snapshot=before,
        after_snapshot={"entry_number": entry.entry_number, "status": entry.status, "line_count": entry.lines.count()},
    )
    return entry


@transaction.atomic
def post_journal_entry(*, hospital_id, entry_id, actor, request):
    entry = JournalEntry.objects.select_for_update().select_related("period").filter(
        id=entry_id, hospital_id=hospital_id
    ).first()
    if entry is None:
        raise ValidationError({"entry_id": "Journal entry was not found."})
    if entry.status == JournalEntryStatus.POSTED:
        return entry
    period = FinancialPeriod.objects.select_for_update().get(id=entry.period_id)
    if period.status != FinancialPeriodStatus.OPEN:
        raise ValidationError({"period": "Posting to a closed period is not permitted."})
    if not period.starts_on <= entry.entry_date <= period.ends_on:
        raise ValidationError({"entry_date": "Entry date is outside the financial period."})
    lines = list(entry.lines.select_for_update().all())
    if len(lines) < 2:
        raise ValidationError({"lines": "At least two journal lines are required."})
    account_ids = {line.account_id for line in lines}
    accounts = {
        account.id: account
        for account in FinanceAccount.objects.select_for_update().filter(
            id__in=account_ids, hospital_id=hospital_id
        )
    }
    if set(accounts) != account_ids:
        raise ValidationError({"accounts": "All journal accounts must belong to this hospital."})
    debit = sum((line.debit for line in lines), Decimal("0.00"))
    credit = sum((line.credit for line in lines), Decimal("0.00"))
    if debit <= 0 or debit != credit:
        raise ValidationError({"balance": "Journal entry must have equal positive debit and credit totals."})
    if any(not accounts[line.account_id].is_active or not accounts[line.account_id].is_postable for line in lines):
        raise ValidationError({"accounts": "All journal accounts must be active, postable, and in this hospital."})
    before = {"status": entry.status}
    entry.total_debit = debit
    entry.total_credit = credit
    entry.status = JournalEntryStatus.POSTED
    entry.posted_at = timezone.now()
    entry.posted_by_id = actor.id
    entry.updated_by_id = actor.id
    entry.save(update_fields=["total_debit", "total_credit", "status", "posted_at", "posted_by_id", "updated_by_id", "updated_at"])
    record_audit_event(
        request=request, actor_user=actor, action="finance.journal_entry.posted",
        module_code="FR-FIN", resource_type="JournalEntry", resource_id=entry.id,
        before_snapshot=before,
        after_snapshot={"status": entry.status, "total_debit": str(debit), "total_credit": str(credit)},
    )
    return entry


@transaction.atomic
def post_payroll_accounting_batch(*, hospital_id, batch_id, actor, request):
    """Consume the documented immutable payroll batch without embedding account defaults."""
    active_hospitals = list(HospitalProfile.objects.filter(is_active=True).values_list("id", flat=True)[:2])
    if len(active_hospitals) != 1 or str(active_hospitals[0]) != str(hospital_id):
        raise ValidationError({"hospital_scope": "Payroll batch hospital ownership is unresolved for this deployment."})
    batch = PayrollAccountingBatch.objects.select_for_update().select_related("payroll_run__period").filter(id=batch_id).first()
    if batch is None:
        raise ValidationError({"batch_id": "Payroll accounting batch was not found."})
    if batch.status == AccountingBatchStatus.POSTED:
        existing = JournalEntry.objects.filter(
            hospital_id=hospital_id, source_system="FR-PRL", source_reference=batch.batch_reference
        ).first()
        if existing:
            return existing
        raise ValidationError({"batch": "Batch is marked posted without a matching finance entry."})
    if batch.status != AccountingBatchStatus.READY_FOR_POSTING:
        raise ValidationError({"batch": "Only ready-for-posting batches can be consumed."})
    if _amount(batch.total_debit, "total_debit") != _amount(batch.total_credit, "total_credit"):
        raise ValidationError({"batch": "Payroll batch is not balanced."})
    try:
        period = FinancialPeriod.objects.get(
            hospital_id=hospital_id,
            starts_on__lte=batch.payroll_run.period.end_date,
            ends_on__gte=batch.payroll_run.period.end_date,
            status=FinancialPeriodStatus.OPEN,
        )
    except FinancialPeriod.DoesNotExist as exc:
        raise ValidationError({"period": "Configure one open finance period covering the payroll batch date."}) from exc
    except FinancialPeriod.MultipleObjectsReturned as exc:
        raise ValidationError({"period": "Finance period configuration is ambiguous."}) from exc
    translated = []
    for line in batch.journal_lines:
        if not isinstance(line, dict) or not (line.get("account_code") or line.get("mapping_key")):
            raise ValidationError({"batch": "Payroll batch contains an invalid journal line."})
        if line.get("mapping_key"):
            mapping = FinancePostingMapping.objects.select_for_update().select_related(
                "debit_account", "credit_account"
            ).filter(
                hospital_id=hospital_id,
                source_system="FR-PRL",
                component=line["mapping_key"],
                is_active=True,
            ).first()
            if mapping is None:
                raise ValidationError({"account_mapping": f"Configure an active FR-PRL mapping for {line['mapping_key']} before posting."})
            debit = _amount(line.get("debit", "0"), "debit")
            credit = _amount(line.get("credit", "0"), "credit")
            if (debit > 0) == (credit > 0):
                raise ValidationError({"batch": "Each payroll journal line must have exactly one positive side."})
            account = mapping.debit_account if debit > 0 else mapping.credit_account
            if account.hospital_id != hospital_id or not account.is_active or not account.is_postable:
                raise ValidationError({"account_mapping": "Configured payroll account is not active and postable in this hospital."})
            translated.append({"account": account, "debit": debit, "credit": credit})
            continue
        account = FinanceAccount.objects.filter(hospital_id=hospital_id, code=line["account_code"], is_active=True, is_postable=True).first()
        if account is None:
            raise ValidationError({"account_mapping": f"Configure active postable account {line['account_code']} before posting."})
        line_debit = _amount(line.get("debit", "0"), "debit")
        line_credit = _amount(line.get("credit", "0"), "credit")
        if (line_debit > 0) == (line_credit > 0):
            raise ValidationError({"batch": "Each payroll journal line must have exactly one positive side."})
        translated.append({"account": account, "debit": line_debit, "credit": line_credit})
    line_debit_total = sum((line["debit"] for line in translated), Decimal("0.00"))
    line_credit_total = sum((line["credit"] for line in translated), Decimal("0.00"))
    if len(translated) < 2 or line_debit_total != line_credit_total:
        raise ValidationError({"batch": "Payroll batch journal lines are not balanced."})
    if line_debit_total != _amount(batch.total_debit, "total_debit") or line_credit_total != _amount(batch.total_credit, "total_credit"):
        raise ValidationError({"batch": "Payroll batch totals do not match its journal lines."})
    entry = JournalEntry.objects.create(
        hospital_id=hospital_id, period=period, entry_number=f"PRL-{batch.batch_reference}",
        entry_date=batch.payroll_run.period.end_date,
        description=f"Payroll posting {batch.payroll_run.run_number}",
        source_system="FR-PRL", source_reference=batch.batch_reference,
        created_by_id=actor.id, updated_by_id=actor.id,
    )
    for row in translated:
        JournalLine.objects.create(entry=entry, account=row["account"], debit=row["debit"], credit=row["credit"], created_by_id=actor.id, updated_by_id=actor.id)
    posted = post_journal_entry(hospital_id=hospital_id, entry_id=entry.id, actor=actor, request=request)
    batch.status = AccountingBatchStatus.POSTED
    batch.external_finance_reference = posted.entry_number
    batch.posted_at = timezone.now()
    batch.updated_by_id = actor.id
    batch.save(update_fields=["status", "external_finance_reference", "posted_at", "updated_by_id", "updated_at"])
    record_audit_event(
        request=request, actor_user=actor, action="finance.payroll_batch.posted",
        module_code="FR-FIN", resource_type="PayrollAccountingBatch", resource_id=batch.id,
        after_snapshot={"batch_reference": batch.batch_reference, "journal_entry": posted.entry_number},
    )
    return posted


@transaction.atomic
def close_financial_period(*, hospital_id, period_id, actor, request):
    period = FinancialPeriod.objects.select_for_update().filter(id=period_id, hospital_id=hospital_id).first()
    if period is None:
        raise ValidationError({"period_id": "Financial period was not found."})
    if period.status == FinancialPeriodStatus.CLOSED:
        return period
    if period.entries.filter(status=JournalEntryStatus.DRAFT).exists():
        raise ValidationError({"period": "Draft journal entries must be resolved before closing the period."})
    before = {"status": period.status}
    period.status = FinancialPeriodStatus.CLOSED
    period.closed_at = timezone.now()
    period.closed_by_id = actor.id
    period.updated_by_id = actor.id
    period.save(update_fields=["status", "closed_at", "closed_by_id", "updated_by_id", "updated_at"])
    record_audit_event(
        request=request, actor_user=actor, action="finance.period.closed", module_code="FR-FIN",
        resource_type="FinancialPeriod", resource_id=period.id,
        before_snapshot=before, after_snapshot={"status": period.status},
    )
    return period
