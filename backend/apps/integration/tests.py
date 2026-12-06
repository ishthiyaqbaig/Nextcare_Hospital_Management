import threading
import uuid
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.db import connection, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from kombu.exceptions import OperationalError as KombuOperationalError
from rest_framework.test import APIClient

from apps.administration.models import (
    Department,
    HospitalProfile,
    ServiceCatalog,
    SystemConfiguration,
    Tariff,
)
from apps.billing.models import BillingChargeRequest
from apps.billing.services import (
    consume_billing_charge_requested_event,
    replay_rejected_inbox_item,
)
from apps.billing.tasks import (
    consume_pending_charge_outbox,
    process_billing_charge_requested_event,
)
from apps.integration.models import (
    InboxStatus,
    IntegrationInbox,
    IntegrationOutbox,
    OutboxStatus,
)
from apps.integration.services import (
    get_outbox_dispatch_queue,
    schedule_outbox_dispatch,
)
from apps.patients.models import Patient
from apps.patients.tests import _attach_session, _seed_iam_patient_fixtures


def _enable_registration_fee(*, service_code: str = "REG-OPD-CARD", enabled: bool = True):
    now = timezone.now()
    cfg, _ = SystemConfiguration.objects.update_or_create(
        config_key="billing.registration_fee_enabled",
        defaults={
            "config_value": {"enabled": enabled, "service_code": service_code},
            "effective_from": now - timedelta(hours=1),
            "effective_to": None,
            "is_active": True,
        },
    )
    return cfg


def _seed_reg_tariff(*, service_code: str = "REG-OPD-CARD", unit_price: Decimal = Decimal("50.00")):
    hospital, _ = HospitalProfile.objects.get_or_create(
        hospital_code="LKSH",
        defaults={"hospital_name": "LKSH Synthetic", "currency_code": "INR"},
    )
    dept, _ = Department.objects.get_or_create(
        code="REC",
        defaults={"hospital": hospital, "name": "Reception", "is_clinical": False},
    )
    svc, _ = ServiceCatalog.objects.get_or_create(
        service_code=service_code,
        defaults={
            "name": "OPD Registration Card Fee",
            "service_category": "REGISTRATION",
            "department": dept,
            "is_active": True,
        },
    )
    tariff = Tariff.objects.create(
        service=svc,
        payer_category="SELF_PAY",
        unit_price=unit_price,
        effective_from=timezone.now() - timedelta(hours=1),
        is_active=True,
    )
    return svc, tariff


@pytest.mark.django_db(transaction=True)
def test_disabled_registration_fee_creates_no_outbox_or_dispatch():
    """Scenario 1: Registration fee disabled creates patient cleanly with zero outbox or dispatch."""
    fx = _seed_iam_patient_fixtures()
    _enable_registration_fee(enabled=False)

    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])

    with patch("apps.integration.services.schedule_outbox_dispatch") as mock_dispatch:
        resp = client.post(
            "/api/v1/patients/",
            data={"first_name": "FeeOff", "approximate_age": 28},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"im01-off-{uuid.uuid4()}",
        )

    assert resp.status_code == 201
    assert Patient.objects.count() == 1
    assert IntegrationOutbox.objects.count() == 0
    assert BillingChargeRequest.objects.count() == 0
    mock_dispatch.assert_not_called()


@pytest.mark.django_db(transaction=True)
def test_enabled_fee_dispatches_only_after_commit_and_rolls_back_cleanly():
    """Scenarios 2, 3 & 4: Dispatches post-commit only; rolled-back tx never dispatches."""
    fx = _seed_iam_patient_fixtures()
    _enable_registration_fee(enabled=True)
    _seed_reg_tariff(unit_price=Decimal("75.00"))

    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])

    dispatched_ids: list[uuid.UUID] = []

    def capture_apply_async(*, kwargs=None, queue=None, **_extra):
        dispatched_ids.append(uuid.UUID(kwargs["outbox_id"]))
        # Verify transaction is already committed (not in atomic block) when dispatch fires
        assert not connection.in_atomic_block
        return consume_pending_charge_outbox(limit=50, outbox_id=kwargs["outbox_id"])

    with patch(
        "apps.billing.tasks.consume_pending_charge_outbox.apply_async",
        side_effect=capture_apply_async,
    ):
        resp = client.post(
            "/api/v1/patients/",
            data={"first_name": "CommitFirst", "approximate_age": 32},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"im01-commit-{uuid.uuid4()}",
        )

    assert resp.status_code == 201
    patient_id = uuid.UUID(resp.json()["data"]["id"])
    assert len(dispatched_ids) == 1
    outbox = IntegrationOutbox.objects.get(aggregate_id=patient_id)
    assert outbox.id == dispatched_ids[0]
    assert outbox.status == OutboxStatus.PUBLISHED
    assert outbox.published_at is not None

    charge = BillingChargeRequest.objects.get(patient_id=patient_id, charge_key="reg-card")
    assert charge.unit_price == Decimal("75.00")
    assert charge.net_amount == Decimal("75.00")
    assert IntegrationInbox.objects.filter(
        consumer_name="FR-BIL",
        event_id=outbox.event_id,
        status=InboxStatus.PROCESSED,
    ).exists()

    # Scenario 4: Rollback inside caller transaction must NOT fire on_commit dispatch
    dispatched_ids.clear()
    with patch(
        "apps.billing.tasks.consume_pending_charge_outbox.apply_async",
        side_effect=capture_apply_async,
    ), pytest.raises(RuntimeError, match="forced rollback"), transaction.atomic():
        from apps.patients.dependencies import maybe_enqueue_registration_fee_outbox

        p = Patient.objects.create(
            hospital=fx["hospital"],
            uhid="NC-2026-990001",
            first_name="RolledBack",
            age_years_estimate=40,
        )
        maybe_enqueue_registration_fee_outbox(
            patient=p,
            actor_user_id=fx["rec_user"].id,
            correlation_id=uuid.uuid4(),
            occurred_at=timezone.now(),
        )
        raise RuntimeError("forced rollback")

    assert dispatched_ids == []
    assert Patient.objects.filter(uhid="NC-2026-990001").count() == 0
    assert IntegrationOutbox.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_broker_failure_preserves_pending_outbox_no_phi_logs_and_recovers(caplog):
    """Scenarios 5, 6 & 7: Broker outage leaves durable PENDING row, logs zero PHI, and Beat recovers once."""
    fx = _seed_iam_patient_fixtures()
    _enable_registration_fee(enabled=True)
    _seed_reg_tariff(unit_price=Decimal("50.00"))

    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])

    secret_patient_name = "SensitiveNameCheck"
    secret_phone = "9876509988"

    with caplog.at_level("WARNING", logger="nextcare.integration"), patch(
        "apps.billing.tasks.consume_pending_charge_outbox.apply_async",
        side_effect=KombuOperationalError("broker unreachable"),
    ):
        resp = client.post(
            "/api/v1/patients/",
            data={
                "first_name": secret_patient_name,
                "approximate_age": 29,
                "phone": secret_phone,
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"im01-broker-down-{uuid.uuid4()}",
        )

    # HTTP 201 succeeds cleanly even when broker is unreachable after DB commit
    assert resp.status_code == 201
    patient_id = uuid.UUID(resp.json()["data"]["id"])
    assert Patient.objects.filter(id=patient_id).exists()

    outbox = IntegrationOutbox.objects.get(aggregate_id=patient_id)
    assert outbox.status == OutboxStatus.PENDING
    assert outbox.published_at is None
    assert BillingChargeRequest.objects.filter(patient_id=patient_id).count() == 0

    # Zero-PHI operational logs preserve outbox and correlation IDs
    log_text = "\n".join(rec.getMessage() for rec in caplog.records)
    assert str(outbox.id) in log_text
    assert str(outbox.correlation_id) in log_text
    assert secret_patient_name not in log_text
    assert secret_phone not in log_text

    # Scenario 6: Periodic recovery sweep processes pending event cleanly
    recovery_1 = consume_pending_charge_outbox(limit=50)
    assert recovery_1 == {"processed": 1, "deduplicated": 0, "rejected": 0}
    outbox.refresh_from_db()
    assert outbox.status == OutboxStatus.PUBLISHED
    assert outbox.published_at is not None
    assert BillingChargeRequest.objects.filter(patient_id=patient_id).count() == 1

    # Scenario 7: Duplicate outbox sweep and duplicate task delivery create zero duplicate charges
    recovery_2 = consume_pending_charge_outbox(limit=50, outbox_id=str(outbox.id))
    assert recovery_2 == {"processed": 0, "deduplicated": 0, "rejected": 0}

    dup_task = process_billing_charge_requested_event(outbox.payload)
    assert dup_task["status"] == "idempotent"
    assert BillingChargeRequest.objects.filter(patient_id=patient_id).count() == 1

    # Programming errors must NOT be swallowed by schedule_outbox_dispatch
    outbox_pending = IntegrationOutbox.objects.create(
        event_id=uuid.uuid4(),
        event_type="billing.charge_requested.v1",
        schema_version=1,
        aggregate_type="Patient",
        aggregate_id=uuid.uuid4(),
        payload={"dummy": True},
        occurred_at=timezone.now(),
        available_at=timezone.now(),
        correlation_id=uuid.uuid4(),
    )
    with patch(
        "apps.billing.tasks.consume_pending_charge_outbox.apply_async",
        side_effect=TypeError("programming bug"),
    ), pytest.raises(TypeError, match="programming bug"):
        schedule_outbox_dispatch(outbox_pending.id)


@pytest.mark.django_db
def test_environment_queue_routing_and_configurable_beat_schedule():
    """Scenario 9: Dispatch and Beat routing honor CELERY_TASK_DEFAULT_QUEUE dynamically."""
    from django.conf import settings as django_settings

    outbox = IntegrationOutbox.objects.create(
        event_id=uuid.uuid4(),
        event_type="billing.charge_requested.v1",
        schema_version=1,
        aggregate_type="Patient",
        aggregate_id=uuid.uuid4(),
        payload={"dummy": True},
        occurred_at=timezone.now(),
        available_at=timezone.now(),
        correlation_id=uuid.uuid4(),
    )

    with override_settings(CELERY_TASK_DEFAULT_QUEUE="integration_sprint"):
        assert get_outbox_dispatch_queue() == "integration_sprint"
        with patch(
            "apps.billing.tasks.consume_pending_charge_outbox.apply_async"
        ) as mock_apply:
            ok = schedule_outbox_dispatch(outbox.id)
        assert ok is True
        mock_apply.assert_called_once_with(
            kwargs={"outbox_id": str(outbox.id)},
            queue="integration_sprint",
            retry=False,
            ignore_result=True,
        )

    assert "apps.billing.tasks.*" in django_settings.CELERY_TASK_ROUTES
    assert (
        django_settings.CELERY_TASK_ROUTES["apps.billing.tasks.*"]["queue"]
        == django_settings.CELERY_TASK_DEFAULT_QUEUE
    )

    assert "recover-pending-billing-charge-outbox" in django_settings.CELERY_BEAT_SCHEDULE
    beat_entry = django_settings.CELERY_BEAT_SCHEDULE["recover-pending-billing-charge-outbox"]
    assert beat_entry["task"] == "apps.billing.tasks.consume_pending_charge_outbox"
    assert beat_entry["kwargs"] == {"limit": django_settings.OUTBOX_RECOVERY_BATCH_SIZE}
    assert beat_entry["options"]["queue"] == django_settings.CELERY_TASK_DEFAULT_QUEUE
    assert beat_entry["options"]["ignore_result"] is True
    assert beat_entry["schedule"] >= 1.0


@pytest.mark.django_db(transaction=True)
def test_missing_tariff_reconciliation_replay_and_conflict_preserved():
    """Scenarios 10 & 11: Missing tariff routes to rejected reconciliation, never auto-replayed, and replays safely."""
    fx = _seed_iam_patient_fixtures()
    _enable_registration_fee(service_code="REG-NO-TARIFF", enabled=True)

    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])

    resp = client.post(
        "/api/v1/patients/",
        data={"first_name": "MissingTariff", "approximate_age": 35},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"im01-miss-tariff-{uuid.uuid4()}",
    )
    assert resp.status_code == 201
    patient_id = uuid.UUID(resp.json()["data"]["id"])

    outbox = IntegrationOutbox.objects.get(aggregate_id=patient_id)
    assert outbox.status == OutboxStatus.DEAD
    assert outbox.last_error_code == "TARIFF_NOT_CONFIGURED"
    assert BillingChargeRequest.objects.filter(patient_id=patient_id).count() == 0

    rejected_inbox = IntegrationInbox.objects.get(event_id=outbox.event_id)
    assert rejected_inbox.status == InboxStatus.REJECTED
    assert rejected_inbox.reason_code == "TARIFF_NOT_CONFIGURED"

    # Periodic recovery MUST NOT automatically replay DEAD/rejected financial events
    assert consume_pending_charge_outbox(limit=50) == {
        "processed": 0,
        "deduplicated": 0,
        "rejected": 0,
    }

    # Conflicting payload on same idempotency_key still rejects cleanly
    conflict_payload = dict(outbox.payload)
    conflict_payload["event_id"] = str(uuid.uuid4())
    conflict_payload["quantity"] = "3.000"
    # Seed valid tariff and resolve via explicit R-10 replay first
    _seed_reg_tariff(service_code="REG-NO-TARIFF", unit_price=Decimal("80.00"))
    replay_res = replay_rejected_inbox_item(
        inbox_id=rejected_inbox.id,
        override_service_code=None,
        actor_user=fx["bil_user"],
    )
    assert replay_res["charge_request"].unit_price == Decimal("80.00")
    assert BillingChargeRequest.objects.filter(patient_id=patient_id).count() == 1

    # Conflicting payload for active idempotency_key still rejects IDEMPOTENCY_PAYLOAD_CONFLICT
    conflict_res = consume_billing_charge_requested_event(conflict_payload)
    assert conflict_res.status == "rejected"
    assert conflict_res.reason_code == "IDEMPOTENCY_PAYLOAD_CONFLICT"
    assert BillingChargeRequest.objects.filter(patient_id=patient_id).count() == 1


class ConcurrentOutboxDispatchRecoveryPGTests(TransactionTestCase):
    """Scenario 8: Real PostgreSQL concurrent immediate dispatch and Beat sweep overlap."""

    def test_concurrent_immediate_dispatch_and_beat_sweep_process_once(self):
        fx = _seed_iam_patient_fixtures()
        _seed_reg_tariff(service_code="REG-OPD-CARD", unit_price=Decimal("60.00"))

        src_id = uuid.uuid4()
        ev_id = uuid.uuid4()
        payload = {
            "event_id": str(ev_id),
            "source_module": "FR-PAT",
            "source_record_id": str(src_id),
            "charge_key": "reg-card",
            "patient_id": str(src_id),
            "encounter_id": None,
            "admission_id": None,
            "service_code": "REG-OPD-CARD",
            "description": "Patient registration card fee",
            "quantity": "1.000",
            "unit_price": None,
            "discount_amount": "0.00",
            "tax_code": None,
            "performed_at": timezone.now().isoformat(),
            "ordered_by_user_id": str(fx["rec_user"].id),
            "approved_by_user_id": None,
            "idempotency_key": f"pat-reg-{src_id}",
            "correlation_id": str(uuid.uuid4()),
        }
        outbox = IntegrationOutbox.objects.create(
            event_id=ev_id,
            event_type="billing.charge_requested.v1",
            schema_version=1,
            aggregate_type="Patient",
            aggregate_id=src_id,
            payload=payload,
            occurred_at=timezone.now(),
            available_at=timezone.now(),
            correlation_id=uuid.UUID(payload["correlation_id"]),
        )

        barrier = threading.Barrier(2)
        results = []
        errors = []

        def run_immediate():
            try:
                barrier.wait(timeout=5)
                results.append(consume_pending_charge_outbox(outbox_id=str(outbox.id)))
            except Exception as exc:
                errors.append(exc)
            finally:
                connection.close()

        def run_sweep():
            try:
                barrier.wait(timeout=5)
                results.append(consume_pending_charge_outbox(limit=50))
            except Exception as exc:
                errors.append(exc)
            finally:
                connection.close()

        t1 = threading.Thread(target=run_immediate)
        t2 = threading.Thread(target=run_sweep)
        t1.start()
        t2.start()
        t1.join(timeout=15)
        t2.join(timeout=15)

        assert not errors, f"Concurrent outbox threads raised: {errors}"
        assert sum(r["processed"] for r in results) == 1
        assert sum(r["rejected"] for r in results) == 0
        outbox.refresh_from_db()
        assert outbox.status == OutboxStatus.PUBLISHED
        assert BillingChargeRequest.objects.filter(source_record_id=src_id).count() == 1
