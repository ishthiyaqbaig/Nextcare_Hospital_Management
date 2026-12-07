import threading
import uuid
from datetime import timedelta

import pytest
from django.db import connections, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.administration.models import Specialization, SystemConfiguration
from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import (
    IdempotencyLeaseLostError,
    acquire_idempotency_lease,
    complete_idempotency_lease,
    execute_idempotent_operation,
    redact_response_body,
    release_failed_idempotency_lease,
    validate_idempotency_key,
)
from apps.common.models import IdempotencyStatus, RequestIdempotency
from apps.iam.models import AccountState, IdentityType, User
from apps.integration.models import IntegrationOutbox


@pytest.mark.db
def test_validate_idempotency_key_and_redaction():
    with pytest.raises(NextCareApiError) as missing_exc:
        validate_idempotency_key(None)
    assert missing_exc.value.status_code == 400
    assert missing_exc.value.code == "IDEMPOTENCY_KEY_REQUIRED"

    for invalid in ("", "   ", "bad key", "line\nbreak", "k" * 121):
        with pytest.raises(NextCareApiError) as invalid_exc:
            validate_idempotency_key(invalid)
        assert invalid_exc.value.status_code == 400
        assert invalid_exc.value.code == "IDEMPOTENCY_KEY_INVALID"

    assert validate_idempotency_key("  key-123_ABC  ") == "key-123_ABC"

    redacted = redact_response_body(
        {
            "id": uuid.UUID("11111111-1111-4111-8111-111111111111"),
            "token": "secret-raw-token",
            "nested": {"password": "pw", "safe": "ok"},
        }
    )
    assert redacted["token"] == "[REDACTED]"
    assert redacted["nested"]["password"] == "[REDACTED]"
    assert redacted["nested"]["safe"] == "ok"


@pytest.mark.db
def test_idempotency_conflict_in_progress_and_pre_replay_auth(db):
    actor = User.objects.create_user(
        username="idemp.actor",
        password="TestPassword!1",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    other_actor = User.objects.create_user(
        username="idemp.other",
        password="TestPassword!1",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )

    status_code, body, replayed = execute_idempotent_operation(
        scope="test.create",
        actor_user=actor,
        raw_idempotency_key="same-key-001",
        payload={"amount": "100.00"},
        work_fn=lambda: (201, {"created": True, "session_hash": "leak-me"}),
    )
    assert status_code == 201
    assert replayed is False
    assert body == {"created": True, "session_hash": "[REDACTED]"}

    # Payload conflict -> 409 IDEMPOTENCY_PAYLOAD_CONFLICT
    with pytest.raises(NextCareApiError) as conflict_exc:
        execute_idempotent_operation(
            scope="test.create",
            actor_user=actor,
            raw_idempotency_key="same-key-001",
            payload={"amount": "999.00"},
            work_fn=lambda: (201, {}),
        )
    assert conflict_exc.value.status_code == 409
    assert conflict_exc.value.code == "IDEMPOTENCY_PAYLOAD_CONFLICT"

    # Revoked caller pre-replay check fails BEFORE returning cached response
    def deny_revoked():
        raise PermissionDenied("Session revoked before replay.")

    with pytest.raises(PermissionDenied):
        execute_idempotent_operation(
            scope="test.create",
            actor_user=actor,
            raw_idempotency_key="same-key-001",
            payload={"amount": "100.00"},
            work_fn=lambda: (201, {}),
            pre_replay_check=deny_revoked,
        )

    # Actor isolation: another user with same key & scope executes independently
    status_2, _, replayed_2 = execute_idempotent_operation(
        scope="test.create",
        actor_user=other_actor,
        raw_idempotency_key="same-key-001",
        payload={"amount": "100.00"},
        work_fn=lambda: (201, {"actor": "other"}),
    )
    assert status_2 == 201
    assert replayed_2 is False

    # Active in_progress lease returns 409 IDEMPOTENCY_REQUEST_IN_PROGRESS + Retry-After: 1
    lease = acquire_idempotency_lease(
        scope="test.inflight",
        actor_user=actor,
        idempotency_key="inflight-1",
        request_sha256="a" * 64,
        lease_seconds=30,
    )
    assert lease.outcome == "acquired"
    with pytest.raises(NextCareApiError) as in_prog_exc:
        acquire_idempotency_lease(
            scope="test.inflight",
            actor_user=actor,
            idempotency_key="inflight-1",
            request_sha256="a" * 64,
            lease_seconds=30,
        )
    assert in_prog_exc.value.status_code == 409
    assert in_prog_exc.value.code == "IDEMPOTENCY_REQUEST_IN_PROGRESS"
    assert in_prog_exc.value.retryable is True
    assert in_prog_exc.value.headers.get("Retry-After") == "1"


@pytest.mark.django_db(transaction=True)
def test_real_postgresql_concurrent_stale_lease_scenarios_a_through_j():
    """Real 2-connection PG concurrency proof of Steps A-J (never mocked fence)."""
    actor = User.objects.create_user(
        username="pg.concurrency.actor",
        password="TestPassword!1",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    SystemConfiguration.objects.create(
        config_key="sys.idempotency_lease_seconds",
        config_value={"seconds": 1},
        effective_from=timezone.now() - timedelta(minutes=1),
        is_active=True,
    )

    scope = "pg.stale_lease.spec_create"
    key = "pg-race-key-001"
    request_sha = "b" * 64

    w1_acquired = threading.Event()
    w2_reclaimed = threading.Event()
    w1_rolled_back = threading.Event()

    external_side_effects: list[str] = []
    tokens: dict[str, uuid.UUID] = {}
    errors: dict[str, Exception] = {}
    worker1_cleanup_rowcount: list[int] = []
    worker2_result: dict[str, object] = {}

    def worker_1():
        connections.close_all()
        try:
            # Step A: Request 1 acquires lease T1 in Tx 1 (commits immediately).
            lease1 = acquire_idempotency_lease(
                scope=scope,
                actor_user=actor,
                idempotency_key=key,
                request_sha256=request_sha,
            )
            tokens["T1"] = lease1.lease_token
            w1_acquired.set()

            # Step B & D: Wait until Request 2 reclaims expired lease T2, then resume.
            assert w2_reclaimed.wait(timeout=10), "Worker 2 did not reclaim lease in time"

            try:
                with transaction.atomic():
                    Specialization.objects.create(
                        code="STALE-RACE-SPEC", name="Should Roll Back"
                    )
                    now = timezone.now()
                    IntegrationOutbox.objects.create(
                        event_id=uuid.uuid4(),
                        event_type="test.stale_lease.v1",
                        aggregate_type="Specialization",
                        aggregate_id=uuid.uuid4(),
                        payload={"worker": 1},
                        occurred_at=now,
                        available_at=now,
                        correlation_id=uuid.uuid4(),
                    )
                    transaction.on_commit(lambda: external_side_effects.append("worker1"))

                    # Step D & E: Conditional fence WHERE lease_token = T1 updates 0 rows.
                    complete_idempotency_lease(
                        lease_id=lease1.lease_id,
                        lease_token=lease1.lease_token,
                        response_status=201,
                        response_body={"worker": 1},
                    )
            except IdempotencyLeaseLostError as exc:
                errors["worker1"] = exc
                # Tx 3 fenced failure cleanup MUST update 0 rows & preserve T2.
                cleaned = release_failed_idempotency_lease(
                    lease_id=lease1.lease_id,
                    lease_token=lease1.lease_token,
                    error_code=exc.code,
                )
                worker1_cleanup_rowcount.append(cleaned)
            finally:
                w1_rolled_back.set()
        finally:
            connections.close_all()

    def worker_2():
        connections.close_all()
        try:
            assert w1_acquired.wait(timeout=10), "Worker 1 did not acquire T1 in time"

            # Wait past 1-second configured lease expiry (real PG timestamp advancement).
            threading.Event().wait(1.3)

            # Step C: Request 2 reclaims expired lease atomically with T2 != T1.
            lease2 = acquire_idempotency_lease(
                scope=scope,
                actor_user=actor,
                idempotency_key=key,
                request_sha256=request_sha,
            )
            tokens["T2"] = lease2.lease_token
            w2_reclaimed.set()

            # Wait for Worker 1 to fail completion and roll back before Step H.
            assert w1_rolled_back.wait(timeout=10), "Worker 1 did not finish rollback"

            # Step H: Request 2 executes business + outbox + completion fence with T2.
            with transaction.atomic():
                spec = Specialization.objects.create(
                    code="STALE-RACE-SPEC", name="Authoritative Winner"
                )
                now2 = timezone.now()
                IntegrationOutbox.objects.create(
                    event_id=uuid.uuid4(),
                    event_type="test.stale_lease.v1",
                    aggregate_type="Specialization",
                    aggregate_id=spec.id,
                    payload={"worker": 2},
                    occurred_at=now2,
                    available_at=now2,
                    correlation_id=uuid.uuid4(),
                )
                transaction.on_commit(lambda: external_side_effects.append("worker2"))
                complete_idempotency_lease(
                    lease_id=lease2.lease_id,
                    lease_token=lease2.lease_token,
                    response_status=201,
                    response_body={"worker": 2, "spec_id": str(spec.id)},
                )
            worker2_result["status"] = 201
            worker2_result["spec_id"] = str(spec.id)
        finally:
            connections.close_all()

    t1 = threading.Thread(target=worker_1)
    t2 = threading.Thread(target=worker_2)
    t1.start()
    t2.start()
    t1.join(timeout=15)
    t2.join(timeout=15)

    assert not t1.is_alive() and not t2.is_alive()
    assert "T1" in tokens and "T2" in tokens and tokens["T1"] != tokens["T2"]
    assert isinstance(errors.get("worker1"), IdempotencyLeaseLostError)
    # Tx 3 fenced cleanup updated 0 rows so Worker 2's lease was untouched
    assert worker1_cleanup_rowcount == [0]
    # Steps F, G, H, I: exactly 1 business row, 1 outbox row, 1 post-commit side effect
    assert Specialization.objects.filter(code="STALE-RACE-SPEC").count() == 1
    winner_spec = Specialization.objects.get(code="STALE-RACE-SPEC")
    assert winner_spec.name == "Authoritative Winner"
    assert IntegrationOutbox.objects.count() == 1
    assert IntegrationOutbox.objects.first().payload == {"worker": 2}
    assert external_side_effects == ["worker2"]

    row = RequestIdempotency.objects.get(scope=scope, actor_user=actor, idempotency_key=key)
    assert row.status == IdempotencyStatus.COMPLETED
    assert row.lease_token == tokens["T2"]

    # Step J: Subsequent authorized retry replays stored result cleanly
    replay_lease = acquire_idempotency_lease(
        scope=scope,
        actor_user=actor,
        idempotency_key=key,
        request_sha256=request_sha,
        pre_replay_check=lambda: None,
    )
    assert replay_lease.outcome == "replay"
    assert replay_lease.cached_status == 201
    assert replay_lease.cached_body == {
        "worker": 2,
        "spec_id": worker2_result["spec_id"],
    }
