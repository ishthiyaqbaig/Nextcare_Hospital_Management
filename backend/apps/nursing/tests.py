import asyncio
import json
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from asgiref.sync import sync_to_async
from django.conf import settings as django_settings
from django.core.management import call_command
from django.db import close_old_connections, connections
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import (
    Department,
    DocumentNumberSequence,
    HospitalProfile,
)
from apps.appointments.models import (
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
from apps.common.realtime import validate_realtime_envelope_async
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
from apps.nursing.models import NursingAssessment, NursingAssessmentStatus
from apps.opd.models import Encounter, EncounterStatus
from apps.patients.models import IdentityStatus, Patient, PatientType
from config.asgi import application


def _grant_nursing_permissions():
    perms = {
        (mod, res, act): Permission.objects.get_or_create(
            module_code=mod, resource_code=res, action=act
        )[0]
        for mod, res, act in [
            ("FR-NUR", "worklist", PermissionAction.VIEW),
            ("FR-NUR", "assessment", PermissionAction.VIEW),
            ("FR-NUR", "assessment", PermissionAction.CREATE),
            ("FR-NUR", "assessment", PermissionAction.UPDATE),
        ]
    }
    nurse_role, _ = Role.objects.get_or_create(
        code="R-04",
        defaults={"name": "Nurse", "is_system_role": True, "is_active": True},
    )
    doctor_role, _ = Role.objects.get_or_create(
        code="R-03",
        defaults={"name": "Doctor", "is_system_role": True, "is_active": True},
    )
    for key in [
        ("FR-NUR", "worklist", PermissionAction.VIEW),
        ("FR-NUR", "assessment", PermissionAction.VIEW),
        ("FR-NUR", "assessment", PermissionAction.CREATE),
        ("FR-NUR", "assessment", PermissionAction.UPDATE),
    ]:
        RolePermission.objects.get_or_create(
            role=nurse_role, permission=perms[key], scope_type=ScopeType.DEPARTMENT
        )
    RolePermission.objects.get_or_create(
        role=doctor_role,
        permission=perms[("FR-NUR", "assessment", PermissionAction.VIEW)],
        scope_type=ScopeType.DEPARTMENT,
    )
    return nurse_role, doctor_role


def _seed_nursing_staff(fx):
    now = timezone.now()
    admin_user = fx["rec_grant"].approved_by
    nurse_role, _ = _grant_nursing_permissions()
    nur_ws, _ = Workspace.objects.get_or_create(
        slug="nursing",
        defaults={
            "portal_index": 5,
            "name": "Nursing",
            "audience": "staff",
            "accent_hex": "#2563EB",
            "requires_grant": True,
            "is_enabled": True,
        },
    )
    DocumentNumberSequence.objects.get_or_create(
        document_type="NURSING_ASSESSMENT",
        financial_year="2026-27",
        defaults={"prefix": "NUR", "current_value": 1000, "padding_length": 6},
    )

    sfx = uuid.uuid4().hex[:6]
    nurse_opd_user = User.objects.create_user(
        username=f"nurse.opd.{sfx}",
        password="SyntheticPassword123!",
        first_name="Lakshmi",
        last_name="Nurse",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_opd = UserRole.objects.create(
        user=nurse_opd_user,
        role=nurse_role,
        department=fx["opd_dept"],
        valid_from=now,
        assigned_by=admin_user,
        is_active=True,
    )
    grant_opd = WorkspaceGrant.objects.create(
        workspace=nur_ws,
        user_role=ur_opd,
        valid_from=now,
        approved_by=admin_user,
    )

    nurse_cardio_user = User.objects.create_user(
        username=f"nurse.cardio.{sfx}",
        password="SyntheticPassword123!",
        first_name="Kiran",
        last_name="CardioNurse",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_cardio = UserRole.objects.create(
        user=nurse_cardio_user,
        role=nurse_role,
        department=fx["cardio_dept"],
        valid_from=now,
        assigned_by=admin_user,
        is_active=True,
    )
    grant_cardio = WorkspaceGrant.objects.create(
        workspace=nur_ws,
        user_role=ur_cardio,
        valid_from=now,
        approved_by=admin_user,
    )

    # Second doctor inside same OPD department (assigned-doctor isolation tests)
    doc_role = Role.objects.get(code="R-03")
    doc_ws = Workspace.objects.get(slug="doctor")
    peer_doc_user = User.objects.create_user(
        username=f"doc.opd.peer.{sfx}",
        password="SyntheticPassword123!",
        first_name="Dr",
        last_name="PeerOpd",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_peer = UserRole.objects.create(
        user=peer_doc_user,
        role=doc_role,
        department=fx["opd_dept"],
        valid_from=now,
        assigned_by=admin_user,
        is_active=True,
    )
    grant_peer_doc = WorkspaceGrant.objects.create(
        workspace=doc_ws,
        user_role=ur_peer,
        valid_from=now,
        approved_by=admin_user,
    )
    peer_profile = DoctorProfile.objects.create(
        user=peer_doc_user,
        department=fx["opd_dept"],
        registration_number=f"NMC-OPD-PEER-{sfx}",
        consultation_room_label="OPD Room 2",
        default_service=fx["svc_gen"],
    )

    # Extra Finance role without clinical access to Nursing
    hospital = HospitalProfile.objects.get(hospital_code="LKSH")
    fin_dept, _ = Department.objects.get_or_create(
        code="FIN",
        defaults={
            "hospital": hospital,
            "name": "Billing & Finance",
            "is_clinical": False,
            "allows_appointments": False,
            "is_active": True,
        },
    )
    fin_role, _ = Role.objects.get_or_create(
        code="R-11",
        defaults={"name": "Accountant", "is_system_role": True, "is_active": True},
    )
    fin_ws, _ = Workspace.objects.get_or_create(
        slug="finance",
        defaults={
            "portal_index": 16,
            "name": "Finance",
            "audience": "staff",
            "accent_hex": "#4338CA",
            "requires_grant": True,
            "is_enabled": True,
        },
    )
    fin_user = User.objects.create_user(
        username=f"fin.opd.{sfx}",
        password="SyntheticPassword123!",
        first_name="Finance",
        last_name="Officer",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_fin = UserRole.objects.create(
        user=fin_user,
        role=fin_role,
        department=fin_dept,
        valid_from=now,
        assigned_by=admin_user,
        is_active=True,
    )
    grant_fin = WorkspaceGrant.objects.create(
        workspace=fin_ws,
        user_role=ur_fin,
        valid_from=now,
        approved_by=admin_user,
    )

    return {
        "nurse_opd_user": nurse_opd_user,
        "grant_opd": grant_opd,
        "nurse_cardio_user": nurse_cardio_user,
        "grant_cardio": grant_cardio,
        "peer_doc_user": peer_doc_user,
        "grant_peer_doc": grant_peer_doc,
        "peer_profile": peer_profile,
        "bil_user": fx["bil_user"],
        "grant_bil": fx["bil_grant"],
        "fin_user": fin_user,
        "grant_fin": grant_fin,
    }


def _checked_in_encounter(fx, *, hour=10, minute=0, key_suffix="1"):
    appt = _seed_confirmed_appointment(fx, hour=hour, minute=minute)
    rec = APIClient()
    _attach_session(rec, fx["rec_user"], fx["rec_grant"])
    res = rec.post(
        f"/api/v1/appointments/{appt.id}/check-in/",
        data={"counter_label": "OPD Room 1"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"nur-ci-{key_suffix}",
    )
    assert res.status_code == 200
    body = res.json()["data"]
    return (
        appt,
        Encounter.objects.get(id=body["encounter_id"]),
        QueueToken.objects.get(id=body["token_id"]),
    )


@pytest.mark.django_db
def test_nursing_worklist_rbac_isolation_and_context_validation():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    staff = _seed_nursing_staff(fx)
    appt, enc, _ = _checked_in_encounter(fx, hour=10, minute=0, key_suffix="wl-1")

    nurse_opd = APIClient()
    _attach_session(nurse_opd, staff["nurse_opd_user"], staff["grant_opd"])
    nurse_cardio = APIClient()
    _attach_session(nurse_cardio, staff["nurse_cardio_user"], staff["grant_cardio"])
    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])
    bil_client = APIClient()
    _attach_session(bil_client, staff["bil_user"], staff["grant_bil"])
    fin_client = APIClient()
    _attach_session(fin_client, staff["fin_user"], staff["grant_fin"])

    # Unauthenticated access rejected 401
    assert APIClient().get("/api/v1/nursing/worklist/").status_code == 401

    # Reception, Billing, Finance denied on worklist & assessments + durable audit
    for non_clinical in (rec_client, bil_client, fin_client):
        assert non_clinical.get("/api/v1/nursing/worklist/").status_code == 403
        assert non_clinical.get("/api/v1/nursing/assessments/").status_code == 403
        assert (
            non_clinical.post(
                "/api/v1/nursing/assessments/",
                data={"encounter_id": str(enc.id), "pulse_bpm": 76},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"deny-{uuid.uuid4()}",
            ).status_code
            == 403
        )
    assert AuditEvent.objects.filter(
        action="auth.permission_denied",
        module_code="FR-NUR",
        outcome=AuditOutcome.DENIED,
    ).exists()

    # OPD Nurse sees OPD encounter on worklist with queue linkage
    wl_res = nurse_opd.get("/api/v1/nursing/worklist/")
    assert wl_res.status_code == 200
    rows = wl_res.json()["data"]
    assert len(rows) == 1
    assert rows[0]["encounter_id"] == str(enc.id)
    assert rows[0]["patient_uhid"] == enc.patient.uhid
    assert rows[0]["assigned_doctor_id"] == str(fx["doc_profile_1"].id)
    assert rows[0]["has_draft"] is False
    assert rows[0]["has_completed"] is False

    # Cross-department query by OPD Nurse against Cardiology fails 403
    assert (
        nurse_opd.get(
            f"/api/v1/nursing/worklist/?department_id={fx['cardio_dept'].id}"
        ).status_code
        == 403
    )

    # Cardio Nurse worklist excludes OPD encounter and cannot create against OPD encounter
    cardio_wl = nurse_cardio.get("/api/v1/nursing/worklist/")
    assert cardio_wl.status_code == 200
    assert cardio_wl.json()["data"] == []

    cross_create = nurse_cardio.post(
        "/api/v1/nursing/assessments/",
        data={"encounter_id": str(enc.id), "pulse_bpm": 80},
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-cross-dept-create",
    )
    assert cross_create.status_code == 403

    # Mismatched client patient_id rejected 409 (never silently overrides)
    mismatch_pat = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={
            "encounter_id": str(enc.id),
            "patient_id": str(fx["patient_2"].id),
            "pulse_bpm": 72,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-mismatch-pat",
    )
    assert mismatch_pat.status_code == 409
    assert mismatch_pat.json()["error"]["code"] == "PATIENT_ENCOUNTER_MISMATCH"

    # Merged patient rejected 409
    hospital = HospitalProfile.objects.get(hospital_code="LKSH")
    merged_pat = Patient.objects.create(
        hospital=hospital,
        uhid="NC-2026-888111",
        first_name="Merged",
        last_name="Sample",
        patient_type=PatientType.REGULAR,
        age_years_estimate=35,
        identity_status=IdentityStatus.MERGED,
    )
    merged_enc = Encounter.objects.create(
        encounter_number="ENC-2026-990001",
        patient=merged_pat,
        department=fx["opd_dept"],
        doctor=fx["doc_profile_1"],
        status=EncounterStatus.DRAFT,
    )
    merged_res = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={"encounter_id": str(merged_enc.id), "pulse_bpm": 74},
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-merged-pat",
    )
    assert merged_res.status_code == 409
    assert merged_res.json()["error"]["code"] == "PATIENT_IDENTITY_MERGED"

    # Completed encounter blocks new routine nursing assessments
    enc.status = EncounterStatus.COMPLETED
    enc.save(update_fields=["status", "updated_at"])
    comp_enc_res = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={"encounter_id": str(enc.id), "pulse_bpm": 74},
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-comp-enc-block",
    )
    assert comp_enc_res.status_code == 409
    assert comp_enc_res.json()["error"]["code"] == "ENCOUNTER_ALREADY_COMPLETED"


@pytest.mark.django_db
def test_nursing_draft_vitals_nulls_validation_completion_immutability_and_handoff():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    staff = _seed_nursing_staff(fx)
    appt, enc, tok = _checked_in_encounter(fx, hour=10, minute=15, key_suffix="flow-1")

    nurse_opd = APIClient()
    _attach_session(nurse_opd, staff["nurse_opd_user"], staff["grant_opd"])
    doc_assigned = APIClient()
    _attach_session(doc_assigned, fx["doc_user_1"], fx["doc1_grant"])
    doc_peer = APIClient()
    _attach_session(doc_peer, staff["peer_doc_user"], staff["grant_peer_doc"])
    doc_other_dept = APIClient()
    _attach_session(doc_other_dept, fx["doc_user_2"], fx["doc2_grant"])

    # Invalid measurements rejected cleanly (no coercion to 0)
    for bad_payload in [
        {"encounter_id": str(enc.id), "temperature_c": "99.9"},
        {"encounter_id": str(enc.id), "pulse_bpm": 0},
        {"encounter_id": str(enc.id), "spo2_percent": "101.5"},
        {"encounter_id": str(enc.id), "weight_kg": "0.00"},
        {"encounter_id": str(enc.id), "pain_score": 11},
        {
            "encounter_id": str(enc.id),
            "systolic_bp_mmhg": 80,
            "diastolic_bp_mmhg": 120,
        },
        {"encounter_id": str(enc.id), "status": "completed"},
    ]:
        bad_res = nurse_opd.post(
            "/api/v1/nursing/assessments/",
            data=bad_payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"bad-{uuid.uuid4()}",
        )
        assert bad_res.status_code == 400

    # Create draft leaving optional measurements omitted -> stay SQL NULL / JSON null (never 0)
    create_payload = {
        "encounter_id": str(enc.id),
        "temperature_c": "37.20",
        "pulse_bpm": 78,
        "pain_score": 0,  # Explicit NRS 0 is valid, distinct from missing
        "observations": "Patient calm and cooperative at OPD triage desk.",
    }
    create_res = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data=create_payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-draft-create-1",
    )
    assert create_res.status_code == 201
    created = create_res.json()["data"]
    assmt_id = created["id"]
    assert created["assessment_number"].startswith("NUR-2026-")
    assert created["status"] == NursingAssessmentStatus.DRAFT
    assert created["temperature_c"] == "37.20"
    assert created["pulse_bpm"] == 78
    assert created["pain_score"] == 0
    assert created["respiratory_rate"] is None
    assert created["systolic_bp_mmhg"] is None
    assert created["diastolic_bp_mmhg"] is None
    assert created["spo2_percent"] is None
    assert created["weight_kg"] is None
    assert created["height_cm"] is None
    assert created["patient_id"] == str(enc.patient_id)
    assert created["department_id"] == str(enc.department_id)

    # Same key + same payload replays safely without creating duplicate row
    replay_res = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data=create_payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-draft-create-1",
    )
    assert replay_res.status_code == 200
    assert replay_res.json()["data"]["id"] == assmt_id
    assert NursingAssessment.objects.filter(encounter=enc).count() == 1

    # Same key + changed payload -> 409 IDEMPOTENCY_PAYLOAD_CONFLICT
    conflict_res = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={**create_payload, "pulse_bpm": 88},
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-draft-create-1",
    )
    assert conflict_res.status_code == 409

    # Doctor cannot view DRAFT assessments before completion & handoff
    doc_list_before = doc_assigned.get(
        f"/api/v1/nursing/assessments/?encounter_id={enc.id}"
    )
    assert doc_list_before.status_code == 200
    assert doc_list_before.json()["data"] == []
    assert (
        doc_assigned.get(f"/api/v1/nursing/assessments/{assmt_id}/").status_code == 403
    )

    # Nurse updates draft with BP, SpO2, weight, height, escalation flag + clears pain_score to null
    patch_res = nurse_opd.patch(
        f"/api/v1/nursing/assessments/{assmt_id}/",
        data={
            "systolic_bp_mmhg": 122,
            "diastolic_bp_mmhg": 78,
            "spo2_percent": "98.50",
            "weight_kg": "68.50",
            "height_cm": "171.00",
            "pain_score": None,
            "respiratory_rate": 16,
            "escalation_flag": True,
            "escalation_note": "Patient reports mild dizziness on standing; inform physician.",
            "expected_version": 1,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-draft-patch-1",
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()["data"]
    assert patched["version"] == 2
    assert patched["pain_score"] is None
    assert patched["systolic_bp_mmhg"] == 122
    assert patched["escalation_flag"] is True

    # Completion requires explicit handoff confirmation
    assert (
        nurse_opd.post(
            f"/api/v1/nursing/assessments/{assmt_id}/complete/",
            data={"handoff_confirmed": False},
            format="json",
            HTTP_IDEMPOTENCY_KEY="nur-comp-no-confirm",
        ).status_code
        == 400
    )

    # Authorized nurse completes assessment & confirms handoff
    comp_res = nurse_opd.post(
        f"/api/v1/nursing/assessments/{assmt_id}/complete/",
        data={
            "handoff_confirmed": True,
            "handoff_note": "Vitals recorded and handed over for OPD Dr. Demo review.",
            "expected_version": 2,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-comp-confirm-1",
    )
    assert comp_res.status_code == 200
    completed = comp_res.json()["data"]
    assert completed["status"] == NursingAssessmentStatus.COMPLETED
    assert completed["handoff_confirmed"] is True
    assert completed["completed_by_id"] == str(staff["nurse_opd_user"].id)
    assert completed["completed_at"] is not None
    assert completed["version"] == 3

    # Nursing completion MUST NOT alter OPD Encounter, QueueToken, or Appointment lifecycle
    enc.refresh_from_db()
    tok.refresh_from_db()
    appt.refresh_from_db()
    assert enc.status == EncounterStatus.DRAFT
    assert enc.started_at is None
    assert enc.completed_at is None
    assert tok.status == QueueTokenStatus.WAITING
    assert appt.status == AppointmentStatus.CHECKED_IN

    # Completed assessment immutability (API PATCH, re-complete, ORM save, ORM delete)
    assert (
        nurse_opd.patch(
            f"/api/v1/nursing/assessments/{assmt_id}/",
            data={"pulse_bpm": 99},
            format="json",
            HTTP_IDEMPOTENCY_KEY="nur-edit-after-complete",
        ).status_code
        == 409
    )
    assert (
        nurse_opd.post(
            f"/api/v1/nursing/assessments/{assmt_id}/complete/",
            data={"handoff_confirmed": True},
            format="json",
            HTTP_IDEMPOTENCY_KEY="nur-recomplete-diff-key",
        ).status_code
        == 409
    )
    assmt_obj = NursingAssessment.objects.get(id=assmt_id)
    assmt_obj.observations = "Tamper attempt"
    with pytest.raises(PermissionError):
        assmt_obj.save()
    with pytest.raises(PermissionError):
        assmt_obj.delete()
    with pytest.raises(PermissionError):
        NursingAssessment.objects.filter(id=assmt_id).delete()

    # Assigned doctor reads completed assessment cleanly; cannot mutate; peer/other doctor denied 403
    doc_read_list = doc_assigned.get(
        f"/api/v1/nursing/assessments/?encounter_id={enc.id}"
    )
    assert doc_read_list.status_code == 200
    assert len(doc_read_list.json()["data"]) == 1
    assert doc_read_list.json()["data"][0]["id"] == assmt_id

    doc_read_detail = doc_assigned.get(f"/api/v1/nursing/assessments/{assmt_id}/")
    assert doc_read_detail.status_code == 200
    assert doc_read_detail.json()["data"]["temperature_c"] == "37.20"

    assert (
        doc_assigned.post(
            "/api/v1/nursing/assessments/",
            data={"encounter_id": str(enc.id), "pulse_bpm": 70},
            format="json",
            HTTP_IDEMPOTENCY_KEY="doc-write-denied",
        ).status_code
        == 403
    )
    assert (
        doc_peer.get(f"/api/v1/nursing/assessments/{assmt_id}/").status_code == 403
    )
    assert (
        doc_peer.get(f"/api/v1/nursing/assessments/?encounter_id={enc.id}").status_code
        == 403
    )
    assert (
        doc_other_dept.get(f"/api/v1/nursing/assessments/{assmt_id}/").status_code
        == 403
    )

    # Support multiple legitimate serial assessments for same open encounter
    second_res = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={
            "encounter_id": str(enc.id),
            "pulse_bpm": 74,
            "observations": "Follow-up standing vitals after rest.",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-second-serial-1",
    )
    assert second_res.status_code == 201
    assert NursingAssessment.objects.filter(encounter=enc).count() == 2


@pytest.mark.django_db(transaction=True)
def test_concurrent_nursing_completion_and_seed_demo_nurse_idempotency():
    """Real PostgreSQL concurrency test on completion + demo.nurse idempotent seeding."""
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    staff = _seed_nursing_staff(fx)
    _, enc, _ = _checked_in_encounter(fx, hour=11, minute=0, key_suffix="conc-1")

    nurse_opd = APIClient()
    _attach_session(nurse_opd, staff["nurse_opd_user"], staff["grant_opd"])
    draft = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={
            "encounter_id": str(enc.id),
            "temperature_c": "36.90",
            "pulse_bpm": 76,
            "spo2_percent": "99.00",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-conc-draft",
    )
    assert draft.status_code == 201
    assmt_id = draft.json()["data"]["id"]

    def attempt_complete(idx: int):
        close_old_connections()
        try:
            c = APIClient()
            _attach_session(c, staff["nurse_opd_user"], staff["grant_opd"])
            return c.post(
                f"/api/v1/nursing/assessments/{assmt_id}/complete/",
                data={"handoff_confirmed": True, "handoff_note": f"Attempt {idx}"},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"nur-conc-comp-{idx}",
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_complete, [1, 2]))

    codes = sorted(r.status_code for r in results)
    assert codes == [200, 409]
    assert (
        AuditEvent.objects.filter(
            action="nursing.assessment.completed",
            resource_id=uuid.UUID(assmt_id),
            outcome=AuditOutcome.SUCCESS,
        ).count()
        == 1
    )

    with override_settings(DEBUG=True):
        call_command("seed_demo")
        call_command("seed_demo")
    assert User.objects.filter(username="demo.nurse").count() == 1
    demo_nurse = User.objects.get(username="demo.nurse")
    assert WorkspaceGrant.objects.filter(
        user_role__user=demo_nurse, workspace__slug="nursing", revoked_at__isnull=True
    ).count() == 1


@pytest.mark.django_db(transaction=True)
@override_settings(
    CHANNEL_LAYERS={"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
)
def test_nursing_completion_zero_phi_post_commit_realtime_scoped():
    """Verify post-commit zero-PHI nursing.assessment.completed reaches OPD doctor WS only."""
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    staff = _seed_nursing_staff(fx)
    _, enc, _ = _checked_in_encounter(fx, hour=11, minute=30, key_suffix="ws-1")

    nurse_opd = APIClient()
    _attach_session(nurse_opd, staff["nurse_opd_user"], staff["grant_opd"])
    doc_opd = APIClient()
    _attach_session(doc_opd, fx["doc_user_1"], fx["doc1_grant"])
    doc_cardio = APIClient()
    _attach_session(doc_cardio, fx["doc_user_2"], fx["doc2_grant"])

    draft = nurse_opd.post(
        "/api/v1/nursing/assessments/",
        data={
            "encounter_id": str(enc.id),
            "temperature_c": "37.10",
            "pulse_bpm": 72,
            "observations": "Sensitive PHI clinical observation text never broadcast over WS",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="nur-ws-draft-1",
    )
    assert draft.status_code == 201
    assmt_id = draft.json()["data"]["id"]

    cookie_name = django_settings.SESSION_COOKIE_NAME

    def _ws_headers(client: APIClient):
        return [
            (b"host", b"127.0.0.1:8000"),
            (b"origin", b"http://127.0.0.1:8000"),
            (b"cookie", f"{cookie_name}={client.cookies[cookie_name].value}".encode("ascii")),
        ]

    nur_headers = _ws_headers(nurse_opd)
    doc1_headers = _ws_headers(doc_opd)
    doc2_headers = _ws_headers(doc_cardio)
    connections.close_all()

    async def _connect_and_wait(
        path: str,
        *,
        headers,
        query_string: bytes = b"",
        expect_domain_event: bool = False,
        trigger_fn=None,
    ):
        incoming: asyncio.Queue = asyncio.Queue()
        await incoming.put({"type": "websocket.connect"})
        sent: list[dict] = []
        accepted = False
        connected_event = asyncio.Event()
        domain_event = asyncio.Event()

        async def receive():
            return await incoming.get()

        async def send(message: dict):
            nonlocal accepted
            if message["type"] == "websocket.accept":
                accepted = True
            elif message["type"] == "websocket.send":
                parsed = json.loads(message["text"])
                sent.append(parsed)
                if parsed.get("event_type") == "workspace.ws.connected":
                    connected_event.set()
                elif parsed.get("event_type") != "notification.created":
                    domain_event.set()

        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "scheme": "ws",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": query_string,
            "headers": headers,
            "client": ("127.0.0.1", 12345),
            "server": ("127.0.0.1", 8000),
            "subprotocols": [],
        }
        task = asyncio.create_task(application(scope, receive, send))
        await asyncio.wait_for(connected_event.wait(), timeout=15.0)
        if trigger_fn is not None:
            await trigger_fn()
        if expect_domain_event:
            await asyncio.wait_for(domain_event.wait(), timeout=15.0)
        await incoming.put({"type": "websocket.disconnect", "code": 1000})
        await asyncio.wait_for(task, timeout=15.0)
        return accepted, sent

    async def _run():
        complete_done = asyncio.Event()

        async def _trigger_complete():
            res = await sync_to_async(
                lambda: nurse_opd.post(
                    f"/api/v1/nursing/assessments/{assmt_id}/complete/",
                    data={"handoff_confirmed": True},
                    format="json",
                    HTTP_IDEMPOTENCY_KEY="nur-ws-comp-1",
                ),
                thread_sensitive=True,
            )()
            assert res.status_code == 200
            complete_done.set()

        async def _wait_complete_for_cardio():
            await asyncio.wait_for(complete_done.wait(), timeout=15.0)
            await asyncio.sleep(0.1)

        (
            (acc_nur, nur_msgs),
            (acc_doc1, doc1_msgs),
            (acc_doc2, doc2_msgs),
        ) = await asyncio.gather(
            _connect_and_wait(
                "/ws/v1/workspace/nursing/",
                headers=nur_headers,
                expect_domain_event=True,
                trigger_fn=_trigger_complete,
            ),
            _connect_and_wait(
                "/ws/v1/workspace/doctor/",
                headers=doc1_headers,
                query_string=f"department_id={fx['opd_dept'].id}".encode("ascii"),
                expect_domain_event=True,
            ),
            _connect_and_wait(
                "/ws/v1/workspace/doctor/",
                headers=doc2_headers,
                query_string=f"department_id={fx['cardio_dept'].id}".encode("ascii"),
                trigger_fn=_wait_complete_for_cardio,
            ),
        )

        assert acc_nur and acc_doc1 and acc_doc2
        nur_events = [
            m
            for m in nur_msgs
            if m.get("event_type") not in ("workspace.ws.connected", "notification.created")
        ]
        doc1_events = [
            m
            for m in doc1_msgs
            if m.get("event_type") not in ("workspace.ws.connected", "notification.created")
        ]
        doc2_events = [
            m
            for m in doc2_msgs
            if m.get("event_type") not in ("workspace.ws.connected", "notification.created")
        ]

        assert any(m["event_type"] == "nursing.assessment.completed" for m in nur_events)
        assert any(m["event_type"] == "nursing.assessment.completed" for m in doc1_events)
        assert doc2_events == []

        for msg in (*nur_events, *doc1_events):
            await validate_realtime_envelope_async(msg)
            raw_text = str(msg)
            assert fx["patient_1"].first_name not in raw_text
            assert fx["patient_1"].uhid not in raw_text
            assert "Sensitive PHI" not in raw_text
            assert "37.10" not in raw_text

    asyncio.run(_run())
