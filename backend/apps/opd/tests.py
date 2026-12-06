import uuid
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient

from apps.administration.services import allocate_sequence_number
from apps.appointments.models import (
    Appointment,
    AppointmentStatus,
    DoctorProfile,
    QueueToken,
    QueueTokenStatus,
)
from apps.appointments.test_queue_checkin import (
    _grant_que_permissions,
    _seed_approved_counters,
    _seed_confirmed_appointment,
)
from apps.appointments.tests import _attach_session, seed_appointment_fixtures
from apps.audit.models import AuditEvent, AuditOutcome
from apps.common.exceptions import NextCareApiError
from apps.iam.models import (
    AccountState,
    IdentityType,
    Permission,
    PermissionAction,
    Role,
    RolePermission,
    ScopeType,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)
from apps.opd.models import Encounter, EncounterStatus
from apps.opd.services import (
    QUEUE_CLINICAL_PERMISSIONS,
    authorize_doctor_encounter_access,
    complete_encounter_from_queue,
    filter_encounters_for_doctor,
    get_authorized_encounter_for_doctor,
    start_encounter_from_queue,
)


def _grant_opd_permissions():
    r03 = Role.objects.get(code="R-03")
    for act in (
        PermissionAction.VIEW,
        PermissionAction.CREATE,
        PermissionAction.UPDATE,
    ):
        perm, _ = Permission.objects.get_or_create(
            module_code="FR-OPD", resource_code="encounter", action=act
        )
        RolePermission.objects.get_or_create(
            role=r03, permission=perm, scope_type=ScopeType.DEPARTMENT
        )


def _create_same_department_peer_doctor(fx):
    now = timezone.now()
    admin_actor = fx["doc1_grant"].approved_by
    r03 = Role.objects.get(code="R-03")
    ws_doc = Workspace.objects.get(slug="doctor")
    peer_user = User.objects.create_user(
        username=f"doc_peer_{uuid.uuid4().hex[:6]}",
        password="synthetic-dev-password-only",
        first_name="Vikram",
        last_name="Rao",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    peer_role = UserRole.objects.create(
        user=peer_user,
        role=r03,
        department=fx["opd_dept"],
        valid_from=now - timedelta(hours=1),
        assigned_by=admin_actor,
        is_active=True,
    )
    peer_grant = WorkspaceGrant.objects.create(
        user_role=peer_role,
        workspace=ws_doc,
        valid_from=now - timedelta(hours=1),
        approved_by=admin_actor,
    )
    peer_profile = DoctorProfile.objects.create(
        user=peer_user,
        registration_number=f"PEER-{uuid.uuid4().hex[:8].upper()}",
        department=fx["opd_dept"],
        specialization=fx["doc_profile_1"].specialization,
        consultation_duration_minutes=15,
        consultation_room_label="Counter 1",
        default_service=fx["svc_gen"],
        is_available_for_booking=True,
    )
    return peer_user, peer_role, peer_grant, peer_profile


def _assert_state_unchanged(enc: Encounter, tok: QueueToken, appt: Appointment, *, expected_enc_status: str, expected_tok_status: str, expected_tok_ver: int, expected_appt_status: str, expected_appt_ver: int):
    enc.refresh_from_db()
    tok.refresh_from_db()
    appt.refresh_from_db()
    assert enc.status == expected_enc_status
    assert tok.status == expected_tok_status
    assert tok.version == expected_tok_ver
    assert appt.status == expected_appt_status
    assert appt.version == expected_appt_ver


@pytest.mark.django_db
def test_b4_cd01_assigned_doctor_service_and_queue_authorization_matrix():
    """Enforce strict assigned-doctor + active departmental grant checks across service & API."""
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _grant_opd_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    peer_user, _, peer_grant, peer_profile = _create_same_department_peer_doctor(fx)

    appt = _seed_confirmed_appointment(fx, hour=9, minute=0)
    peer_appt = Appointment.objects.create(
        appointment_number=f"APT-2026-{uuid.uuid4().int % 900000 + 100000}",
        patient=fx["patient_2"],
        doctor=peer_profile,
        department=fx["opd_dept"],
        service=fx["svc_gen"],
        service_code="CONS-OPD-GEN",
        appointment_date=appt.appointment_date,
        start_at=appt.start_at + timedelta(minutes=30),
        end_at=appt.end_at + timedelta(minutes=30),
        status=AppointmentStatus.CONFIRMED,
        remarks="Follow-up evaluation",
    )

    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])

    doc_assigned = APIClient()
    _attach_session(doc_assigned, fx["doc_user_1"], fx["doc1_grant"])

    doc_same_dept_peer = APIClient()
    _attach_session(doc_same_dept_peer, peer_user, peer_grant)

    doc_other_dept = APIClient()
    _attach_session(doc_other_dept, fx["doc_user_2"], fx["doc2_grant"])

    # Check in doc1's appointment + peer's appointment, plus create an unassigned walk-in token/encounter
    ci_res = rec_client.post(
        f"/api/v1/appointments/{appt.id}/check-in/",
        data={"counter_label": "OPD Room 1"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="b4-cd01-ci-1",
    )
    assert ci_res.status_code == 200
    enc_id = uuid.UUID(ci_res.json()["data"]["encounter_id"])
    token_id = uuid.UUID(ci_res.json()["data"]["token_id"])

    ci_peer = rec_client.post(
        f"/api/v1/appointments/{peer_appt.id}/check-in/",
        data={"counter_label": "Counter 1"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="b4-cd01-ci-peer",
    )
    assert ci_peer.status_code == 200
    peer_token_id = uuid.UUID(ci_peer.json()["data"]["token_id"])

    enc_num_unassigned, _, _ = allocate_sequence_number(
        "ENCOUNTER", default_prefix="ENC", default_padding=6
    )
    unassigned_enc = Encounter.objects.create(
        encounter_number=enc_num_unassigned,
        patient=fx["patient_2"],
        doctor=None,
        department=fx["opd_dept"],
        status=EncounterStatus.DRAFT,
        reason="Unassigned encounter",
        created_by=fx["rec_user"],
    )
    unassigned_tok_res = rec_client.post(
        "/api/v1/queue/tokens/",
        data={
            "patient_id": str(fx["patient_2"].id),
            "department_id": str(fx["opd_dept"].id),
            "doctor_id": None,
            "priority": 3,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="b4-cd01-unassigned-tok",
    )
    assert unassigned_tok_res.status_code == 201
    unassigned_tok_id = uuid.UUID(unassigned_tok_res.json()["data"]["id"])

    # Call both tokens to make them transition-eligible for start
    assert (
        rec_client.post(
            f"/api/v1/queue/tokens/{token_id}/call/", data={}, format="json"
        ).status_code
        == 200
    )
    assert (
        rec_client.post(
            f"/api/v1/queue/tokens/{unassigned_tok_id}/call/",
            data={"counter_label": "Counter 1"},
            format="json",
        ).status_code
        == 200
    )

    enc = Encounter.objects.get(id=enc_id)
    tok = QueueToken.objects.get(id=token_id)
    appt.refresh_from_db()

    # 1. Operational queue & appointment list/detail retain R-03 DEPARTMENT scope,
    #    while OPD Encounter filter/detail enforces strict ASSIGNED-DOCTOR scope.
    worklist_doc1 = doc_assigned.get("/api/v1/queue/tokens/")
    assert worklist_doc1.status_code == 200
    assert {t["id"] for t in worklist_doc1.json()["data"]} == {
        str(token_id),
        str(peer_token_id),
        str(unassigned_tok_id),
    }

    appts_doc1 = doc_assigned.get("/api/v1/appointments/")
    assert appts_doc1.status_code == 200
    assert {a["id"] for a in appts_doc1.json()["data"]} == {
        str(appt.id),
        str(peer_appt.id),
    }

    # Operational cross-department filters still rejected 403
    assert (
        doc_assigned.get(f"/api/v1/queue/tokens/?department_id={fx['cardio_dept'].id}").status_code
        == 403
    )
    assert (
        doc_assigned.get(
            f"/api/v1/appointments/?department_id={fx['cardio_dept'].id}"
        ).status_code
        == 403
    )

    # OPD Encounter worklist strictly assigned-doctor only & rejects client filter tampering
    visible_encounters = list(
        filter_encounters_for_doctor(
            actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
        ).values_list("id", flat=True)
    )
    assert visible_encounters == [enc.id]
    assert unassigned_enc.id not in visible_encounters
    with pytest.raises(PermissionDenied):
        filter_encounters_for_doctor(
            actor_user=fx["doc_user_1"],
            actor_grant=fx["doc1_grant"],
            requested_doctor_id=peer_profile.id,
        )
    with pytest.raises(PermissionDenied):
        filter_encounters_for_doctor(
            actor_user=fx["doc_user_1"],
            actor_grant=fx["doc1_grant"],
            requested_department_id=fx["cardio_dept"].id,
        )

    # Assigned doctor with active matching grant allowed on encounter access
    ctx = authorize_doctor_encounter_access(
        enc, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
    )
    assert ctx.doctor_profile.id == fx["doc_profile_1"].id
    fetched_enc, _ = get_authorized_encounter_for_doctor(
        enc.id, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
    )
    assert fetched_enc.id == enc.id

    # 2. Different doctor in SAME department:
    #    - Allowed to read operational queue/appointment in same department
    #    - Denied on Encounter access & clinical queue start
    assert doc_same_dept_peer.get(f"/api/v1/queue/tokens/{token_id}/").status_code == 200
    assert doc_same_dept_peer.get(f"/api/v1/appointments/{appt.id}/").status_code == 200
    with pytest.raises(PermissionDenied):
        authorize_doctor_encounter_access(
            enc, actor_user=peer_user, actor_grant=peer_grant
        )
    with pytest.raises(PermissionDenied):
        get_authorized_encounter_for_doctor(
            enc.id, actor_user=peer_user, actor_grant=peer_grant
        )
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=peer_user,
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=peer_grant,
        )
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json"
        ).status_code
        == 403
    )

    # 3. Doctor from ANOTHER department denied
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["doc_user_2"],
            actor_role_code="R-03",
            grant_department_id=fx["cardio_dept"].id,
            actor_grant=fx["doc2_grant"],
        )
    assert doc_other_dept.get(f"/api/v1/queue/tokens/{token_id}/").status_code == 403
    assert (
        doc_other_dept.post(
            f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json"
        ).status_code
        == 403
    )

    # 4. Reception user denied on clinical start & completion (both API & service even if role arg spoofed)
    assert (
        rec_client.post(
            f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json"
        ).status_code
        == 403
    )
    assert (
        rec_client.post(
            f"/api/v1/queue/tokens/{token_id}/complete/", data={}, format="json"
        ).status_code
        == 403
    )
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["rec_user"],
            actor_role_code="R-05",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["rec_grant"],
        )
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["rec_user"],
            actor_role_code="R-03",  # Spoofed argument still fails DB User/Doctor/Grant check
            grant_department_id=fx["opd_dept"].id,
        )

    # 5. Unassigned encounter NOT exposed & clinical start denied on both unassigned Encounter and unassigned token
    #    while operational queue token detail in authorized department retains department read scope
    with pytest.raises(PermissionDenied):
        authorize_doctor_encounter_access(
            unassigned_enc, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
        )
    with pytest.raises(PermissionDenied):
        get_authorized_encounter_for_doctor(
            unassigned_enc.id, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
        )
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=unassigned_enc.id,
            actor_user=fx["doc_user_1"],
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["doc1_grant"],
        )
    assert doc_assigned.get(f"/api/v1/queue/tokens/{unassigned_tok_id}/").status_code == 200
    assert (
        doc_assigned.post(
            f"/api/v1/queue/tokens/{unassigned_tok_id}/start/", data={}, format="json"
        ).status_code
        == 403
    )

    # All denials so far must leave ZERO partial state changes on enc, tok, and appt
    _assert_state_unchanged(
        enc,
        tok,
        appt,
        expected_enc_status=EncounterStatus.DRAFT,
        expected_tok_status=QueueTokenStatus.CALLED,
        expected_tok_ver=2,
        expected_appt_status=AppointmentStatus.CHECKED_IN,
        expected_appt_ver=2,
    )

    # 6. Assigned doctor with EXPIRED workspace grant denied (service + API)
    orig_valid_from = fx["doc1_grant"].valid_from
    fx["doc1_grant"].valid_from = timezone.now() - timedelta(hours=2)
    fx["doc1_grant"].valid_until = timezone.now() - timedelta(minutes=5)
    fx["doc1_grant"].save(update_fields=["valid_from", "valid_until"])
    with pytest.raises(PermissionDenied):
        authorize_doctor_encounter_access(
            enc, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
        )
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["doc_user_1"],
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["doc1_grant"],
        )
    assert (
        doc_assigned.post(
            f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json"
        ).status_code
        == 403
    )

    # Restore expiration, then test REVOKED workspace grant -> denied (service + API)
    fx["doc1_grant"].valid_from = orig_valid_from
    fx["doc1_grant"].valid_until = None
    fx["doc1_grant"].revoked_at = timezone.now()
    fx["doc1_grant"].save(update_fields=["valid_from", "valid_until", "revoked_at"])
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["doc_user_1"],
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["doc1_grant"],
        )
    assert (
        doc_assigned.post(
            f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json"
        ).status_code
        == 403
    )

    # Restore valid grant, test INACTIVE doctor user -> denied
    fx["doc1_grant"].revoked_at = None
    fx["doc1_grant"].save(update_fields=["revoked_at"])
    fx["doc_user_1"].is_active = False
    fx["doc_user_1"].account_state = AccountState.SUSPENDED
    fx["doc_user_1"].save(update_fields=["is_active", "account_state"])
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["doc_user_1"],
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["doc1_grant"],
        )

    # Restore active user; verify state still untouched prior to authorized start
    fx["doc_user_1"].is_active = True
    fx["doc_user_1"].account_state = AccountState.ACTIVE
    fx["doc_user_1"].save(update_fields=["is_active", "account_state"])
    _assert_state_unchanged(
        enc,
        tok,
        appt,
        expected_enc_status=EncounterStatus.DRAFT,
        expected_tok_status=QueueTokenStatus.CALLED,
        expected_tok_ver=2,
        expected_appt_status=AppointmentStatus.CHECKED_IN,
        expected_appt_ver=2,
    )

    # Lifecycle rule check: cannot complete while still draft (409)
    with pytest.raises(NextCareApiError) as exc_info:
        complete_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["doc_user_1"],
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["doc1_grant"],
            required_permissions=QUEUE_CLINICAL_PERMISSIONS,
        )
    assert exc_info.value.status_code == 409

    # 7. Assigned active doctor starts consultation via Queue API -> Allowed
    start_res = doc_assigned.post(
        f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json"
    )
    assert start_res.status_code == 200
    assert start_res.json()["data"]["status"] == QueueTokenStatus.IN_SERVICE
    _assert_state_unchanged(
        enc,
        tok,
        appt,
        expected_enc_status=EncounterStatus.IN_PROGRESS,
        expected_tok_status=QueueTokenStatus.IN_SERVICE,
        expected_tok_ver=3,
        expected_appt_status=AppointmentStatus.IN_CONSULTATION,
        expected_appt_ver=3,
    )

    # 8. Different same-department doctor, cross-dept doctor, reception, revoked/expired grant DENIED on COMPLETE
    with pytest.raises(PermissionDenied):
        complete_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=peer_user,
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=peer_grant,
        )
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{token_id}/complete/", data={}, format="json"
        ).status_code
        == 403
    )
    assert (
        doc_other_dept.post(
            f"/api/v1/queue/tokens/{token_id}/complete/", data={}, format="json"
        ).status_code
        == 403
    )
    assert (
        rec_client.post(
            f"/api/v1/queue/tokens/{token_id}/complete/", data={}, format="json"
        ).status_code
        == 403
    )
    with pytest.raises(PermissionDenied):
        complete_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["rec_user"],
            actor_role_code="R-05",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["rec_grant"],
        )

    # Revoke temporarily during IN_PROGRESS -> completion denied cleanly without partial commit
    fx["doc1_grant"].revoked_at = timezone.now()
    fx["doc1_grant"].save(update_fields=["revoked_at"])
    with pytest.raises(PermissionDenied):
        complete_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["doc_user_1"],
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["doc1_grant"],
        )
    fx["doc1_grant"].revoked_at = None
    fx["doc1_grant"].save(update_fields=["revoked_at"])

    # In-progress state must remain completely untouched after all completion denials
    _assert_state_unchanged(
        enc,
        tok,
        appt,
        expected_enc_status=EncounterStatus.IN_PROGRESS,
        expected_tok_status=QueueTokenStatus.IN_SERVICE,
        expected_tok_ver=3,
        expected_appt_status=AppointmentStatus.IN_CONSULTATION,
        expected_appt_ver=3,
    )

    # 9. Authorized assigned doctor completes consultation -> Allowed
    comp_res = doc_assigned.post(
        f"/api/v1/queue/tokens/{token_id}/complete/", data={}, format="json"
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["data"]["status"] == QueueTokenStatus.COMPLETED
    _assert_state_unchanged(
        enc,
        tok,
        appt,
        expected_enc_status=EncounterStatus.COMPLETED,
        expected_tok_status=QueueTokenStatus.COMPLETED,
        expected_tok_ver=4,
        expected_appt_status=AppointmentStatus.COMPLETED,
        expected_appt_ver=4,
    )

    # Completed encounter cannot be restarted (409 lifecycle guard)
    with pytest.raises(NextCareApiError) as exc_restart:
        start_encounter_from_queue(
            encounter_id=enc.id,
            actor_user=fx["doc_user_1"],
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=fx["doc1_grant"],
            required_permissions=QUEUE_CLINICAL_PERMISSIONS,
        )
    assert exc_restart.value.status_code == 409

    # Audit events for denied attempts committed durably despite transaction rollbacks
    assert AuditEvent.objects.filter(
        action="auth.permission_denied",
        module_code="FR-OPD",
        resource_id=enc.id,
        outcome=AuditOutcome.DENIED,
    ).exists()
    assert AuditEvent.objects.filter(
        action="auth.permission_denied",
        module_code="FR-QUE",
        resource_id=tok.id,
        outcome=AuditOutcome.DENIED,
    ).exists()


@pytest.mark.django_db(transaction=True)
def test_b4_cd01_denial_audit_persists_with_rolled_back_real_pg_tx():
    """Verify real PG transaction rollback leaves state untouched while AuditEvent(DENIED) commits."""
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _grant_opd_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    peer_user, _, peer_grant, _ = _create_same_department_peer_doctor(fx)

    appt = _seed_confirmed_appointment(fx, hour=10, minute=0)
    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])
    ci = rec_client.post(
        f"/api/v1/appointments/{appt.id}/check-in/",
        data={},
        format="json",
        HTTP_IDEMPOTENCY_KEY="b4-cd01-pg-tx-ci",
    )
    assert ci.status_code == 200
    enc_id = uuid.UUID(ci.json()["data"]["encounter_id"])
    token_id = uuid.UUID(ci.json()["data"]["token_id"])
    assert (
        rec_client.post(
            f"/api/v1/queue/tokens/{token_id}/call/", data={}, format="json"
        ).status_code
        == 200
    )

    # Record baseline counts (AuditEvent is append-only), then trigger peer start denials
    before_opd_denials = AuditEvent.objects.filter(
        action="auth.permission_denied",
        module_code="FR-OPD",
        resource_id=enc_id,
        outcome=AuditOutcome.DENIED,
    ).count()
    before_que_denials = AuditEvent.objects.filter(
        action="auth.permission_denied",
        module_code="FR-QUE",
        resource_id=token_id,
        outcome=AuditOutcome.DENIED,
    ).count()
    with pytest.raises(PermissionDenied):
        start_encounter_from_queue(
            encounter_id=enc_id,
            actor_user=peer_user,
            actor_role_code="R-03",
            grant_department_id=fx["opd_dept"].id,
            actor_grant=peer_grant,
        )

    peer_client = APIClient()
    _attach_session(peer_client, peer_user, peer_grant)
    assert (
        peer_client.post(
            f"/api/v1/queue/tokens/{token_id}/start/", data={}, format="json"
        ).status_code
        == 403
    )

    enc = Encounter.objects.get(id=enc_id)
    tok = QueueToken.objects.get(id=token_id)
    appt.refresh_from_db()
    assert enc.status == EncounterStatus.DRAFT
    assert enc.started_at is None
    assert tok.status == QueueTokenStatus.CALLED
    assert appt.status == AppointmentStatus.CHECKED_IN
    assert (
        AuditEvent.objects.filter(
            action="auth.permission_denied",
            module_code="FR-OPD",
            resource_id=enc_id,
            outcome=AuditOutcome.DENIED,
        ).count()
        == before_opd_denials + 1
    )
    assert (
        AuditEvent.objects.filter(
            action="auth.permission_denied",
            module_code="FR-QUE",
            resource_id=token_id,
            outcome=AuditOutcome.DENIED,
        ).count()
        == before_que_denials + 1
    )


@pytest.mark.django_db
def test_b4_cd01_operational_queue_department_scope_call_recall_skip_vs_clinical():
    """Verify R-03 operational call/recall/skip remain department-scoped while start/complete are assigned-doctor-only."""
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _grant_opd_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    peer_user, _, peer_grant, _ = _create_same_department_peer_doctor(fx)

    appt = _seed_confirmed_appointment(fx, hour=10, minute=15)

    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])
    doc_assigned = APIClient()
    _attach_session(doc_assigned, fx["doc_user_1"], fx["doc1_grant"])
    doc_same_dept_peer = APIClient()
    _attach_session(doc_same_dept_peer, peer_user, peer_grant)
    doc_other_dept = APIClient()
    _attach_session(doc_other_dept, fx["doc_user_2"], fx["doc2_grant"])

    ci_res = rec_client.post(
        f"/api/v1/appointments/{appt.id}/check-in/",
        data={"counter_label": "OPD Room 1"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="b4-cd01-ops-ci-1",
    )
    assert ci_res.status_code == 200
    token_id = ci_res.json()["data"]["token_id"]
    enc_id = ci_res.json()["data"]["encounter_id"]

    unassigned_res = rec_client.post(
        "/api/v1/queue/tokens/",
        data={
            "patient_id": str(fx["patient_2"].id),
            "department_id": str(fx["opd_dept"].id),
            "doctor_id": None,
            "priority": 3,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="b4-cd01-ops-unassigned",
    )
    assert unassigned_res.status_code == 201
    unassigned_tok_id = unassigned_res.json()["data"]["id"]

    # Cross-department R-03 doctor denied on operational call/skip/recall (403 + durable AuditEvent)
    assert (
        doc_other_dept.post(
            f"/api/v1/queue/tokens/{token_id}/call/",
            data={"counter_label": "OPD Room 1"},
            format="json",
        ).status_code
        == 403
    )
    assert (
        doc_other_dept.post(
            f"/api/v1/queue/tokens/{token_id}/skip/",
            data={"reason": "Cross-dept attempt"},
            format="json",
        ).status_code
        == 403
    )
    assert (
        doc_other_dept.post(
            f"/api/v1/queue/tokens/{unassigned_tok_id}/call/",
            data={"counter_label": "Counter 1"},
            format="json",
        ).status_code
        == 403
    )
    assert AuditEvent.objects.filter(
        action="auth.permission_denied",
        module_code="FR-QUE",
        resource_id=uuid.UUID(token_id),
        outcome=AuditOutcome.DENIED,
    ).exists()

    # Same-department R-03 peer doctor ALLOWED on operational call, skip, recall (even on peer/unassigned tokens)
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{unassigned_tok_id}/call/",
            data={"counter_label": "Counter 1"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{token_id}/call/",
            data={"counter_label": "Counter 1"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{token_id}/skip/",
            data={"reason": "Waiting for triage"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{token_id}/recall/",
            data={"counter_label": "OPD Room 1"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        doc_other_dept.post(
            f"/api/v1/queue/tokens/{token_id}/recall/",
            data={},
            format="json",
        ).status_code
        == 403
    )

    # Same-department R-03 peer STILL denied on clinical start, while assigned doctor succeeds
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{token_id}/start/",
            data={},
            format="json",
        ).status_code
        == 403
    )
    enc = Encounter.objects.get(id=enc_id)
    assert enc.status == EncounterStatus.DRAFT

    assert (
        doc_assigned.post(
            f"/api/v1/queue/tokens/{token_id}/start/",
            data={},
            format="json",
        ).status_code
        == 200
    )
    assert (
        doc_same_dept_peer.post(
            f"/api/v1/queue/tokens/{token_id}/complete/",
            data={},
            format="json",
        ).status_code
        == 403
    )
    assert (
        doc_assigned.post(
            f"/api/v1/queue/tokens/{token_id}/complete/",
            data={},
            format="json",
        ).status_code
        == 200
    )
    enc.refresh_from_db()
    assert enc.status == EncounterStatus.COMPLETED
