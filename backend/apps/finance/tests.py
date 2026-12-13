from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from django.db import DatabaseError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.administration.models import HospitalProfile
from apps.audit.models import AuditEvent
from apps.iam.models import AccountState, IdentityType, User
from apps.integration.models import IntegrationInbox, IntegrationOutbox, OutboxStatus
from apps.payroll.models import (
    AccountingBatchStatus,
    PayrollAccountingBatch,
    PayrollPeriod,
    PayrollRun,
    PayrollRunStatus,
)

from .models import (
    AccountType,
    FinanceAccount,
    FinancePostingMapping,
    FinancialPeriod,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
)
from .services import (
    consume_settlement_outbox,
    create_journal_entry,
    post_journal_entry,
    post_payroll_accounting_batch,
    update_draft_journal_entry,
)


@pytest.fixture
def ledger():
    hospital = HospitalProfile.objects.create(hospital_code="FIN-T", hospital_name="Finance test hospital")
    actor = User.objects.create_user(
        "finance-test", "StrongPass123!", first_name="Finance", identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE, is_active=True,
    )
    period = FinancialPeriod.objects.create(
        hospital=hospital, name="Explicit test period", starts_on=date(2026, 1, 1), ends_on=date(2026, 12, 31),
    )
    cash = FinanceAccount.objects.create(hospital=hospital, code="TEST-CASH", name="Test Cash", account_type=AccountType.ASSET)
    revenue = FinanceAccount.objects.create(hospital=hospital, code="TEST-REV", name="Test Revenue", account_type=AccountType.REVENUE)
    return SimpleNamespace(hospital=hospital, actor=actor, period=period, cash=cash, revenue=revenue)


@pytest.mark.django_db
def test_journal_posting_balances_audits_and_preserves_posted_entry(ledger):
    entry = create_journal_entry(
        hospital_id=ledger.hospital.id, actor=ledger.actor, request=None,
        data={
            "period_id": ledger.period.id, "entry_number": "FIN-TEST-001", "entry_date": date(2026, 4, 1),
            "description": "Synthetic balanced journal", "lines": [
                {"account_id": ledger.cash.id, "debit": "125.00", "credit": "0.00"},
                {"account_id": ledger.revenue.id, "debit": "0.00", "credit": "125.00"},
            ],
        },
    )
    entry = update_draft_journal_entry(
        hospital_id=ledger.hospital.id,
        entry_id=entry.id,
        actor=ledger.actor,
        request=None,
        data={
            "description": "Corrected synthetic entry",
            "lines": [
                {"account_id": ledger.cash.id, "debit": "125.00"},
                {"account_id": ledger.revenue.id, "credit": "125.00"},
            ],
        },
    )
    assert entry.description == "Corrected synthetic entry"
    posted = post_journal_entry(hospital_id=ledger.hospital.id, entry_id=entry.id, actor=ledger.actor, request=None)
    assert posted.status == JournalEntryStatus.POSTED
    assert posted.total_debit == posted.total_credit == Decimal("125.00")
    assert AuditEvent.objects.filter(module_code="FR-FIN", resource_id=entry.id, action="finance.journal_entry.posted").exists()
    with pytest.raises(ValidationError, match="Only draft"):
        update_draft_journal_entry(
            hospital_id=ledger.hospital.id,
            entry_id=entry.id,
            actor=ledger.actor,
            request=None,
            data={"description": "cannot alter posted entry"},
        )
    with pytest.raises(PermissionError):
        posted.description = "changed"
        posted.save()
    with pytest.raises(PermissionError):
        JournalLine.objects.filter(entry=posted).first().delete()
    with pytest.raises(DatabaseError), transaction.atomic():
        JournalEntry.objects.filter(id=posted.id).update(description="bypass model guard")
    line = JournalLine.objects.filter(entry=posted).first()
    with pytest.raises(DatabaseError), transaction.atomic():
        JournalLine.objects.filter(id=line.id).update(description="bypass model guard")


@pytest.mark.django_db
def test_journal_cannot_post_unbalanced_or_outside_hospital(ledger):
    entry = create_journal_entry(
        hospital_id=ledger.hospital.id, actor=ledger.actor, request=None,
        data={
            "period_id": ledger.period.id, "entry_number": "FIN-TEST-002", "entry_date": date(2026, 4, 1),
            "description": "Unbalanced", "lines": [
                {"account_id": ledger.cash.id, "debit": "125.00"},
                {"account_id": ledger.revenue.id, "credit": "124.00"},
            ],
        },
    )
    with pytest.raises(ValidationError, match="equal positive"):
        post_journal_entry(hospital_id=ledger.hospital.id, entry_id=entry.id, actor=ledger.actor, request=None)
    assert JournalEntry.objects.get(id=entry.id).status == JournalEntryStatus.DRAFT
    other_hospital = HospitalProfile.objects.create(hospital_code="FIN-OTHER", hospital_name="Other hospital")
    with pytest.raises(ValidationError, match="not found"):
        post_journal_entry(hospital_id=other_hospital.id, entry_id=entry.id, actor=ledger.actor, request=None)


@pytest.mark.django_db
def test_journal_create_rolls_back_when_audit_fails(ledger, monkeypatch):
    def fail_audit(**kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr("apps.finance.services.record_audit_event", fail_audit)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        create_journal_entry(
            hospital_id=ledger.hospital.id, actor=ledger.actor, request=None,
            data={
                "period_id": ledger.period.id, "entry_number": "FIN-TEST-003", "entry_date": date(2026, 4, 1),
                "description": "Rollback", "lines": [
                    {"account_id": ledger.cash.id, "debit": "1.00"},
                    {"account_id": ledger.revenue.id, "credit": "1.00"},
                ],
            },
        )
    assert not JournalEntry.objects.filter(entry_number="FIN-TEST-003").exists()
    assert not JournalLine.objects.filter(entry__entry_number="FIN-TEST-003").exists()


@pytest.mark.django_db
def test_journal_post_rolls_back_when_audit_fails(ledger, monkeypatch):
    entry = create_journal_entry(
        hospital_id=ledger.hospital.id, actor=ledger.actor, request=None,
        data={
            "period_id": ledger.period.id, "entry_number": "FIN-TEST-004", "entry_date": date(2026, 4, 1),
            "description": "Post rollback", "lines": [
                {"account_id": ledger.cash.id, "debit": "1.00"},
                {"account_id": ledger.revenue.id, "credit": "1.00"},
            ],
        },
    )

    def fail_audit(**kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr("apps.finance.services.record_audit_event", fail_audit)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        post_journal_entry(hospital_id=ledger.hospital.id, entry_id=entry.id, actor=ledger.actor, request=None)
    assert JournalEntry.objects.get(id=entry.id).status == JournalEntryStatus.DRAFT


@pytest.mark.django_db
def test_payroll_batch_requires_explicit_account_mapping_and_is_idempotent(ledger):
    # Reused test databases may contain demo hospitals; isolate this transaction so
    # the positive path exercises the documented single-hospital payroll boundary.
    HospitalProfile.objects.exclude(id=ledger.hospital.id).update(is_active=False)
    payroll_period = PayrollPeriod.objects.create(
        code="FIN-PRL-2026-04", name="April 2026", period_year=2026, period_month=4,
        start_date=date(2026, 4, 1), end_date=date(2026, 4, 30),
    )
    run = PayrollRun.objects.create(
        run_number="FIN-PRL-RUN-1", period=payroll_period, status=PayrollRunStatus.APPROVED,
    )
    batch = PayrollAccountingBatch.objects.create(
        batch_reference="FIN-PRL-BATCH-1", payroll_run=run,
        journal_lines=[
            {"account_code": "FIN-WAGES", "debit": "100.00", "credit": "0.00"},
            {"account_code": "FIN-PAYABLE", "debit": "0.00", "credit": "100.00"},
        ], total_debit=Decimal("100.00"), total_credit=Decimal("100.00"),
    )
    with pytest.raises(ValidationError, match="Configure active postable account"):
        post_payroll_accounting_batch(hospital_id=ledger.hospital.id, batch_id=batch.id, actor=ledger.actor, request=None)
    assert PayrollAccountingBatch.objects.get(id=batch.id).status == AccountingBatchStatus.READY_FOR_POSTING
    assert not JournalEntry.objects.filter(source_system="FR-PRL", source_reference=batch.batch_reference).exists()

    FinanceAccount.objects.create(hospital=ledger.hospital, code="FIN-WAGES", name="Configured wages", account_type=AccountType.EXPENSE)
    FinanceAccount.objects.create(hospital=ledger.hospital, code="FIN-PAYABLE", name="Configured payable", account_type=AccountType.LIABILITY)
    entry = post_payroll_accounting_batch(hospital_id=ledger.hospital.id, batch_id=batch.id, actor=ledger.actor, request=None)
    retry = post_payroll_accounting_batch(hospital_id=ledger.hospital.id, batch_id=batch.id, actor=ledger.actor, request=None)
    assert retry.id == entry.id
    assert JournalEntry.objects.filter(source_system="FR-PRL", source_reference=batch.batch_reference).count() == 1
    assert PayrollAccountingBatch.objects.get(id=batch.id).status == AccountingBatchStatus.POSTED


@pytest.mark.django_db
def test_payroll_batch_uses_hospital_configured_mapping_and_replay_is_single_post(ledger):
    HospitalProfile.objects.exclude(id=ledger.hospital.id).update(is_active=False)
    payroll_period = PayrollPeriod.objects.create(
        code="FIN-MAP-2026-04", name="Mapped April 2026", period_year=2026, period_month=4,
        start_date=date(2026, 4, 1), end_date=date(2026, 4, 30),
    )
    run = PayrollRun.objects.create(run_number="FIN-MAP-RUN", period=payroll_period, status=PayrollRunStatus.APPROVED)
    expense = FinanceAccount.objects.create(hospital=ledger.hospital, code="OWNER-EXP", name="Configured expense", account_type=AccountType.EXPENSE)
    liability = FinanceAccount.objects.create(hospital=ledger.hospital, code="OWNER-LIAB", name="Configured liability", account_type=AccountType.LIABILITY)
    for component in ("gross_expense", "salary_payable"):
        FinancePostingMapping.objects.create(
            hospital=ledger.hospital, source_system="FR-PRL", component=component,
            debit_account=expense, credit_account=liability,
        )
    batch = PayrollAccountingBatch.objects.create(
        batch_reference="FIN-MAP-BATCH", payroll_run=run,
        journal_lines=[
            {"mapping_key": "gross_expense", "debit": "125.00", "credit": "0.00"},
            {"mapping_key": "salary_payable", "debit": "0.00", "credit": "125.00"},
        ], total_debit=Decimal("125.00"), total_credit=Decimal("125.00"),
    )
    entry = post_payroll_accounting_batch(hospital_id=ledger.hospital.id, batch_id=batch.id, actor=ledger.actor, request=None)
    replay = post_payroll_accounting_batch(hospital_id=ledger.hospital.id, batch_id=batch.id, actor=ledger.actor, request=None)
    assert replay.id == entry.id
    assert JournalEntry.objects.filter(hospital=ledger.hospital, source_system="FR-PRL", source_reference=batch.batch_reference).count() == 1
    assert list(entry.lines.order_by("created_at").values_list("account_id", flat=True)) == [expense.id, liability.id]


@pytest.mark.django_db
def test_settlement_outbox_uses_explicit_mapping_and_replay_posts_once(ledger):
    import uuid

    from apps.insurance.models import InsuranceSettlement

    debit = FinanceAccount.objects.create(hospital=ledger.hospital, code="INS-CLEARING", name="Configured settlement debit", account_type=AccountType.ASSET)
    credit = FinanceAccount.objects.create(hospital=ledger.hospital, code="INS-RECEIVABLE", name="Configured receivable credit", account_type=AccountType.ASSET)
    FinancePostingMapping.objects.create(
        hospital=ledger.hospital, source_system="FR-INS", component="settled_amount",
        debit_account=debit, credit_account=credit,
    )
    event_id = uuid.uuid4()
    settlement_id = uuid.uuid4()
    settlement = SimpleNamespace(
        id=settlement_id, hospital_id=ledger.hospital.id, outbox_event_id=event_id,
        settlement_number="INSSET-SYNTH-1", settlement_date=date(2026, 4, 10),
        settled_amount=Decimal("125.00"), tds_deducted_amount=Decimal("0.00"),
        disallowed_amount=Decimal("0.00"), settled_by_id=ledger.actor.id,
        settled_by=ledger.actor, finance_posting_status="pending_fr_fin_posting",
        save=Mock(),
    )
    event = IntegrationOutbox.objects.create(
        event_id=event_id, event_type="ins.claim.settled.v1", schema_version=1,
        aggregate_type="InsuranceSettlement", aggregate_id=settlement_id,
        payload={"event_id": str(event_id), "source_module": "FR-INS", "settlement_id": str(settlement_id)},
        occurred_at=timezone.now(), available_at=timezone.now(), correlation_id=uuid.uuid4(),
    )
    with patch.object(InsuranceSettlement.objects, "select_for_update") as lock:
        lock.return_value.select_related.return_value.get.return_value = settlement
        assert consume_settlement_outbox(event.id) == "processed"

    event.refresh_from_db()
    assert event.status == OutboxStatus.PUBLISHED
    assert IntegrationInbox.objects.filter(consumer_name="FR-FIN", event_id=event_id, status="processed").exists()
    posted = JournalEntry.objects.get(hospital=ledger.hospital, source_system="FR-INS", source_reference=str(settlement_id))
    assert posted.status == JournalEntryStatus.POSTED
    assert posted.lines.count() == 2
    # Event replay resolves through the canonical posted journal and cannot double-post.
    assert consume_settlement_outbox(event.id) == "idempotent"
    assert JournalEntry.objects.filter(hospital=ledger.hospital, source_system="FR-INS", source_reference=str(settlement_id)).count() == 1


@pytest.mark.django_db
def test_finance_api_rejects_unauthenticated_access():
    response = APIClient().get("/api/v1/finance/accounts/")
    assert response.status_code == 401
