import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.apps import apps
from django.db import connections
from django.test import override_settings
from django.utils import timezone
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient

from apps.administration.services import allocate_sequence_number
from apps.appointments.tests import _attach_session, seed_appointment_fixtures
from apps.audit.models import AuditEvent, AuditOutcome
from apps.emr.contracts import (
    EMR_REALTIME_APPROVED_EVENTS,
    EMR_REALTIME_APPROVED_STATUSES,
    EMR_REALTIME_RESOURCE_MAPPINGS,
    PENDING_SHARED_DEPENDENCIES,
    CanonicalEmrEncounterContext,
)
from apps.emr.services import (
    _build_emr_realtime_envelope,
    _safe_emit_emr_realtime,
    assert_encounter_write_boundary,
    get_authorized_encounter_context_for_emr,
    list_patient_encounter_history_for_emr,
)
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
from apps.opd.models import (
    ConsultationServiceSnapshotStatus,
    Encounter,
    EncounterStatus,
)
from apps.opd.tests import _create_same_department_peer_doctor, _grant_opd_permissions

EMR_INSTALLED = apps.is_installed("apps.emr")
SKIP_UNREGISTERED_REASON = (
    "Pending Developer A registration of 'apps.emr' in INSTALLED_APPS; "
    "run with --ds=apps.emr.testing_settings for isolated PostgreSQL execution."
)


def _grant_emr_permissions():
    r03 = Role.objects.get(code="R-03")
    r04, _ = Role.objects.get_or_create(
        code="R-04",
        defaults={"name": "Nurse", "is_system_role": True},
    )
    for resource_code, actions in (
        ("patient_timeline", (PermissionAction.VIEW,)),
        ("allergy", (PermissionAction.VIEW, PermissionAction.CREATE)),
        ("diagnosis", (PermissionAction.VIEW, PermissionAction.CREATE)),
        ("clinical_note", (PermissionAction.VIEW, PermissionAction.CREATE, PermissionAction.UPDATE)),
    ):
        for act in actions:
            perm, _ = Permission.objects.get_or_create(
                module_code="FR-EMR", resource_code=resource_code, action=act
            )
            RolePermission.objects.get_or_create(
                role=r03, permission=perm, scope_type=ScopeType.DEPARTMENT
            )
            if act == PermissionAction.VIEW:
                RolePermission.objects.get_or_create(
                    role=r04, permission=perm, scope_type=ScopeType.DEPARTMENT
                )


def _grant_r03_rx_view_permission():
    """Mirror seed_demo R-03 DEPARTMENT FR-RX:prescription:view grant when apps.prescriptions is active."""
    r03 = Role.objects.get(code="R-03")
    perm, _ = Permission.objects.get_or_create(
        module_code="FR-RX",
        resource_code="prescription",
        action=PermissionAction.VIEW,
    )
    RolePermission.objects.get_or_create(
        role=r03,
        permission=perm,
        scope_type=ScopeType.DEPARTMENT,
    )


def _grant_r03_nur_view_permission():
    """Mirror seed_demo R-03 DEPARTMENT FR-NUR:assessment:view grant when apps.nursing is active."""
    r03 = Role.objects.get(code="R-03")
    perm, _ = Permission.objects.get_or_create(
        module_code="FR-NUR",
        resource_code="assessment",
        action=PermissionAction.VIEW,
    )
    RolePermission.objects.get_or_create(
        role=r03,
        permission=perm,
        scope_type=ScopeType.DEPARTMENT,
    )


def _create_nurse_user(fx):
    now = timezone.now()
    admin_actor = fx["doc1_grant"].approved_by
    r04, _ = Role.objects.get_or_create(
        code="R-04",
        defaults={"name": "Nurse", "is_system_role": True},
    )
    ws_nurse = Workspace.objects.filter(slug="nursing").first()
    if ws_nurse is None:
        ws_nurse = Workspace.objects.create(
            portal_index=94,
            slug="nursing",
            name="Nursing Workspace",
        )
    nurse_user = User.objects.create_user(
        username=f"nurse_{uuid.uuid4().hex[:6]}",
        password="synthetic-dev-password-only",
        first_name="Meera",
        last_name="Nair",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    nurse_role = UserRole.objects.create(
        user=nurse_user,
        role=r04,
        department=fx["opd_dept"],
        valid_from=now - timedelta(hours=1),
        assigned_by=admin_actor,
        is_active=True,
    )
    nurse_grant = WorkspaceGrant.objects.create(
        user_role=nurse_role,
        workspace=ws_nurse,
        valid_from=now - timedelta(hours=1),
        approved_by=admin_actor,
    )
    return nurse_user, nurse_grant


def _create_encounter(*, patient, doctor, department, created_by, status=EncounterStatus.IN_PROGRESS):
    num, _, _ = allocate_sequence_number("ENCOUNTER", default_prefix="ENC", default_padding=6)
    return Encounter.objects.create(
        encounter_number=num,
        patient=patient,
        doctor=doctor,
        department=department,
        status=status,
        created_by=created_by,
        reason="Fever and cough",
    )


def _emr_headers(key: str | None = None) -> dict[str, str]:
    return {"HTTP_IDEMPOTENCY_KEY": key or f"emr-{uuid.uuid4().hex}"}


@pytest.mark.django_db
def test_b5_emr_uses_canonical_encounter_and_enforces_assigned_doctor_isolation():
    """Verify B5 EMR prep reuses opd.Encounter without duplicate Encounter models or auth relaxation."""
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    peer_user, _, peer_grant, peer_profile = _create_same_department_peer_doctor(fx)

    # Confirm zero duplicate Encounter models across registered Django apps
    encounter_models = [
        m for m in apps.get_models() if m.__name__ == "Encounter"
    ]
    assert encounter_models == [Encounter]
    assert len(PENDING_SHARED_DEPENDENCIES) >= 3

    num1, _, _ = allocate_sequence_number("ENCOUNTER", default_prefix="ENC", default_padding=6)
    enc1 = Encounter.objects.create(
        encounter_number=num1,
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        status=EncounterStatus.IN_PROGRESS,
        created_by=fx["rec_user"],
    )
    num2, _, _ = allocate_sequence_number("ENCOUNTER", default_prefix="ENC", default_padding=6)
    peer_enc = Encounter.objects.create(
        encounter_number=num2,
        patient=fx["patient_1"],
        doctor=peer_profile,
        department=fx["opd_dept"],
        status=EncounterStatus.DRAFT,
        created_by=fx["rec_user"],
    )

    ctx = get_authorized_encounter_context_for_emr(
        enc1.id, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
    )
    assert isinstance(ctx, CanonicalEmrEncounterContext)
    assert ctx.encounter_id == enc1.id
    assert ctx.consultation_service_snapshot_status == ConsultationServiceSnapshotStatus.LEGACY_UNKNOWN

    # Timeline for patient_1 includes ONLY assigned doc_user_1 encounter, NOT peer encounter
    timeline = list_patient_encounter_history_for_emr(
        patient_id=fx["patient_1"].id,
        actor_user=fx["doc_user_1"],
        actor_grant=fx["doc1_grant"],
    )
    assert [e.id for e in timeline] == [enc1.id]

    assert_encounter_write_boundary(
        enc1, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
    )

    with pytest.raises(PermissionDenied):
        get_authorized_encounter_context_for_emr(
            enc1.id, actor_user=peer_user, actor_grant=peer_grant
        )
    with pytest.raises(PermissionDenied):
        assert_encounter_write_boundary(
            peer_enc, actor_user=fx["doc_user_1"], actor_grant=fx["doc1_grant"]
        )


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_end_to_end_allergies_diagnoses_notes_amendment_and_timeline():
    from apps.emr.models import NoteVersionApprovalStatus
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    if apps.is_installed("apps.nursing"):
        _grant_r03_nur_view_permission()
    if apps.is_installed("apps.prescriptions"):
        _grant_r03_rx_view_permission()
    peer_user, _, peer_grant, peer_profile = _create_same_department_peer_doctor(fx)

    enc_older = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.COMPLETED,
    )
    enc_active = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.IN_PROGRESS,
    )
    # Peer doctor also has an encounter for patient_1; doc_user_1 must NEVER see it on timeline.
    peer_enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=peer_profile,
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.IN_PROGRESS,
    )

    client = APIClient()
    _attach_session(client, fx["doc_user_1"], fx["doc1_grant"])

    # 1. Record Allergy
    allergy_resp = client.post(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
        {
            "encounter_id": str(enc_active.id),
            "substance": "Penicillin",
            "reaction": "Urticaria",
            "severity": "high",
            "status": "active",
        },
        format="json",
        **_emr_headers("allergy-create-1"),
    )
    assert allergy_resp.status_code == 201
    allergy_data = allergy_resp.json()["data"]
    assert allergy_data["substance"] == "Penicillin"
    assert allergy_data["recorded_by_id"] == str(fx["doc_user_1"].id)

    allergy_list = client.get(f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/")
    assert allergy_list.status_code == 200
    assert [row["id"] for row in allergy_list.json()["data"]] == [allergy_data["id"]]

    # 2. Record Diagnosis
    diag_resp = client.post(
        f"/api/v1/emr/encounters/{enc_active.id}/diagnoses/",
        {
            "code_system": "ICD-10",
            "diagnosis_code": "J06.9",
            "diagnosis_text": "Acute upper respiratory infection",
            "diagnosis_type": "provisional",
            "is_primary": True,
            "status": "active",
        },
        format="json",
        **_emr_headers("diag-create-1"),
    )
    assert diag_resp.status_code == 201
    diag_data = diag_resp.json()["data"]
    assert diag_data["diagnosis_code"] == "J06.9"
    assert diag_data["is_primary"] is True

    diag_list = client.get(f"/api/v1/emr/encounters/{enc_active.id}/diagnoses/")
    assert diag_list.status_code == 200
    assert [d["id"] for d in diag_list.json()["data"]] == [diag_data["id"]]

    # 3. Record Clinical Note directly as FINAL, then amend AFTER Encounter completion
    note_resp = client.post(
        f"/api/v1/emr/encounters/{enc_active.id}/notes/",
        {
            "note_type": "consultation",
            "note_status": "final",
            "content": {
                "subjective": "Fever x 2 days",
                "assessment": "Viral URI",
                "plan": "Hydration and follow-up",
            },
        },
        format="json",
        **_emr_headers("note-create-final-1"),
    )
    assert note_resp.status_code == 201
    note_data = note_resp.json()["data"]
    assert note_data["note_status"] == "final"
    assert note_data["current_version"] == 1
    assert len(note_data["versions"]) == 1
    assert note_data["versions"][0]["version_number"] == 1
    assert note_data["versions"][0]["approval_status"] == NoteVersionApprovalStatus.FINAL
    note_id = note_data["id"]

    # Mark active encounter completed to verify controlled post-completion addendum behavior
    enc_active.status = EncounterStatus.COMPLETED
    enc_active.save(update_fields=["status", "updated_at"])
    enc_completed_at_before = enc_active.completed_at

    # New diagnosis/note creation must be blocked on completed encounter
    blocked_diag = client.post(
        f"/api/v1/emr/encounters/{enc_active.id}/diagnoses/",
        {"diagnosis_text": "Post-completion diagnosis"},
        format="json",
        **_emr_headers(),
    )
    assert blocked_diag.status_code == 409
    assert blocked_diag.json()["error"]["code"] == "ENCOUNTER_ALREADY_COMPLETED"

    blocked_note = client.post(
        f"/api/v1/emr/encounters/{enc_active.id}/notes/",
        {"note_status": "draft", "content": {"subjective": "Late note"}},
        format="json",
        **_emr_headers(),
    )
    assert blocked_note.status_code == 409
    assert blocked_note.json()["error"]["code"] == "ENCOUNTER_ALREADY_COMPLETED"

    # Controlled amendment on finalized note succeeds WITHOUT mutating Encounter status
    amend_resp = client.post(
        f"/api/v1/emr/notes/{note_id}/amend/",
        {
            "content": {
                "subjective": "Fever x 2 days",
                "assessment": "Viral URI, afebrile on review",
                "plan": "Return if symptoms worsen",
            },
            "amendment_reason": "Updated plan after patient callback clarification",
            "expected_version": 1,
        },
        format="json",
        **_emr_headers("note-amend-1"),
    )
    assert amend_resp.status_code == 200
    amended = amend_resp.json()["data"]
    assert amended["note_status"] == "amended"
    assert amended["current_version"] == 2
    assert len(amended["versions"]) == 2
    assert amended["versions"][0]["content"]["assessment"] == "Viral URI"
    assert amended["versions"][1]["version_number"] == 2
    assert amended["versions"][1]["supersedes_version_id"] == amended["versions"][0]["id"]
    assert (
        amended["versions"][1]["amendment_reason"]
        == "Updated plan after patient callback clarification"
    )
    enc_active.refresh_from_db()
    assert enc_active.status == EncounterStatus.COMPLETED
    assert enc_active.completed_at == enc_completed_at_before

    # 4. Longitudinal timeline & pagination (must omit peer_enc!)
    tl_page1 = client.get(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/timeline/?page=1&page_size=1"
    )
    assert tl_page1.status_code == 200
    tl1_body = tl_page1.json()
    assert tl1_body["meta"]["pagination"]["count"] == 2
    assert tl1_body["data"]["has_active_allergies"] is True
    assert len(tl1_body["data"]["encounters"]) == 1
    assert tl1_body["data"]["encounters"][0]["id"] == str(enc_active.id)
    if apps.is_installed("apps.nursing"):
        assert (
            tl1_body["data"]["nursing_integration"]["integration_status"]
            == "integrated"
        )
    else:
        assert (
            tl1_body["data"]["nursing_integration"]["integration_status"]
            == "pending_integration"
        )
    if apps.is_installed("apps.prescriptions"):
        assert (
            tl1_body["data"]["prescription_integration"]["integration_status"]
            == "integrated"
        )
    else:
        assert (
            tl1_body["data"]["prescription_integration"]["integration_status"]
            == "pending_integration"
        )

    tl_page2 = client.get(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/timeline/?page=2&page_size=1"
    )
    assert tl_page2.status_code == 200
    tl2_body = tl_page2.json()
    assert [e["id"] for e in tl2_body["data"]["encounters"]] == [str(enc_older.id)]
    assert str(peer_enc.id) not in {
        tl1_body["data"]["encounters"][0]["id"],
        tl2_body["data"]["encounters"][0]["id"],
    }


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_rbac_isolation_and_denial_audit():
    from apps.emr.models import ClinicalDiagnosis, PatientAllergy
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    peer_user, _, peer_grant, peer_profile = _create_same_department_peer_doctor(fx)
    nurse_user, nurse_grant = _create_nurse_user(fx)

    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )
    note_client = APIClient()
    _attach_session(note_client, fx["doc_user_1"], fx["doc1_grant"])
    created_note = note_client.post(
        f"/api/v1/emr/encounters/{enc.id}/notes/",
        {"note_status": "final", "content": {"assessment": "Initial finding"}},
        format="json",
        **_emr_headers(),
    )
    assert created_note.status_code == 201
    note_id = created_note.json()["data"]["id"]

    # Unauthorized actors: Reception, Billing, Same-Dept Peer Doctor, Cross-Dept Doctor
    denied_actors = [
        ("rec", fx["rec_user"], fx["rec_grant"]),
        ("bil", fx["bil_user"], fx["bil_grant"]),
        ("peer_doc", peer_user, peer_grant),
        ("cross_dept_doc", fx["doc_user_2"], fx["doc2_grant"]),
    ]

    for label, actor, grant in denied_actors:
        c = APIClient()
        _attach_session(c, actor, grant)
        before_audit = AuditEvent.objects.filter(
            actor_user=actor, outcome=AuditOutcome.DENIED
        ).count()

        r_tl = c.get(f"/api/v1/emr/patients/{fx['patient_1'].id}/timeline/")
        assert r_tl.status_code == 403, label
        r_allergy = c.post(
            f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
            {"substance": "Sulfa"},
            format="json",
            **_emr_headers(),
        )
        assert r_allergy.status_code == 403, label
        r_diag = c.post(
            f"/api/v1/emr/encounters/{enc.id}/diagnoses/",
            {"diagnosis_text": "Unauthorized dx"},
            format="json",
            **_emr_headers(),
        )
        assert r_diag.status_code == 403, label
        r_note = c.post(
            f"/api/v1/emr/encounters/{enc.id}/notes/",
            {"note_status": "final", "content": {"assessment": "Unauthorized"}},
            format="json",
            **_emr_headers(),
        )
        assert r_note.status_code == 403, label
        r_amend = c.post(
            f"/api/v1/emr/notes/{note_id}/amend/",
            {"content": {"assessment": "Tamper"}, "amendment_reason": "Unauthorized"},
            format="json",
            **_emr_headers(),
        )
        assert r_amend.status_code == 403, label

        after_audit = AuditEvent.objects.filter(
            actor_user=actor, outcome=AuditOutcome.DENIED
        ).count()
        assert after_audit > before_audit

    # Assigned R-03 doctor cannot access a patient without an assigned encounter
    r_unassigned_pat = note_client.get(
        f"/api/v1/emr/patients/{fx['patient_2'].id}/timeline/"
    )
    assert r_unassigned_pat.status_code == 403
    r_unassigned_allergy = note_client.post(
        f"/api/v1/emr/patients/{fx['patient_2'].id}/allergies/",
        {"substance": "Latex"},
        format="json",
        **_emr_headers(),
    )
    assert r_unassigned_allergy.status_code == 403
    assert not PatientAllergy.objects.filter(patient=fx["patient_2"]).exists()
    assert not ClinicalDiagnosis.objects.filter(diagnosis_text="Unauthorized dx").exists()


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_integrity_immutability_and_validation_guards():
    from apps.emr.models import ClinicalNote, NoteStatus
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()

    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )
    other_pat_enc = _create_encounter(
        patient=fx["patient_2"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )
    merged_enc = _create_encounter(
        patient=fx["merged_patient"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )

    client = APIClient()
    _attach_session(client, fx["doc_user_1"], fx["doc1_grant"])

    # Mismatched encounter_id on allergy
    bad_allergy = client.post(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
        {"encounter_id": str(other_pat_enc.id), "substance": "Dust"},
        format="json",
        **_emr_headers(),
    )
    assert bad_allergy.status_code == 409
    assert bad_allergy.json()["error"]["code"] == "PATIENT_ENCOUNTER_MISMATCH"

    # Mismatched patient_id on diagnosis & note
    bad_diag = client.post(
        f"/api/v1/emr/encounters/{enc.id}/diagnoses/",
        {"patient_id": str(fx["patient_2"].id), "diagnosis_text": "Mismatch"},
        format="json",
        **_emr_headers(),
    )
    assert bad_diag.status_code == 409
    assert bad_diag.json()["error"]["code"] == "PATIENT_ENCOUNTER_MISMATCH"

    bad_note = client.post(
        f"/api/v1/emr/encounters/{enc.id}/notes/",
        {"patient_id": str(fx["patient_2"].id), "content": {"subjective": "Mismatch"}},
        format="json",
        **_emr_headers(),
    )
    assert bad_note.status_code == 409
    assert bad_note.json()["error"]["code"] == "PATIENT_ENCOUNTER_MISMATCH"

    # Merged patient writes rejected
    merged_write = client.post(
        f"/api/v1/emr/encounters/{merged_enc.id}/diagnoses/",
        {"diagnosis_text": "Should block"},
        format="json",
        **_emr_headers(),
    )
    assert merged_write.status_code == 409
    assert merged_write.json()["error"]["code"] == "PATIENT_IDENTITY_MERGED"

    # Forbidden server-controlled keys rejected
    spoof_resp = client.post(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
        {"substance": "Ibuprofen", "recorded_by_id": str(fx["rec_user"].id)},
        format="json",
        **_emr_headers(),
    )
    assert spoof_resp.status_code == 400

    # Draft note cannot be amended (must use final status first)
    draft_resp = client.post(
        f"/api/v1/emr/encounters/{enc.id}/notes/",
        {"note_status": "draft", "content": {"subjective": "Working draft"}},
        format="json",
        **_emr_headers(),
    )
    assert draft_resp.status_code == 201
    draft_id = draft_resp.json()["data"]["id"]

    amend_draft = client.post(
        f"/api/v1/emr/notes/{draft_id}/amend/",
        {"content": {"subjective": "Edit"}, "amendment_reason": "Try draft amend"},
        format="json",
        **_emr_headers(),
    )
    assert amend_draft.status_code == 409
    assert amend_draft.json()["error"]["code"] == "INVALID_NOTE_TRANSITION"

    # Final note amendment validates non-blank reason & expected_version
    final_resp = client.post(
        f"/api/v1/emr/encounters/{enc.id}/notes/",
        {"note_status": "final", "content": {"subjective": "Final v1"}},
        format="json",
        **_emr_headers(),
    )
    assert final_resp.status_code == 201
    final_id = final_resp.json()["data"]["id"]

    blank_reason = client.post(
        f"/api/v1/emr/notes/{final_id}/amend/",
        {"content": {"subjective": "v2"}, "amendment_reason": "   "},
        format="json",
        **_emr_headers(),
    )
    assert blank_reason.status_code == 400

    stale_ver = client.post(
        f"/api/v1/emr/notes/{final_id}/amend/",
        {
            "content": {"subjective": "v2"},
            "amendment_reason": "Stale client copy",
            "expected_version": 99,
        },
        format="json",
        **_emr_headers(),
    )
    assert stale_ver.status_code == 409
    assert stale_ver.json()["error"]["code"] == "VERSION_CONFLICT"

    # ORM / model immutability guards
    note_obj = ClinicalNote.objects.get(id=final_id)
    v1_obj = note_obj.versions.get(version_number=1)

    with pytest.raises(PermissionError):
        v1_obj.content = {"subjective": "Mutated"}
        v1_obj.save()

    with pytest.raises(PermissionError):
        v1_obj.delete()

    with pytest.raises(PermissionError):
        note_obj.note_status = NoteStatus.DRAFT
        note_obj.save()

    with pytest.raises(PermissionError):
        note_obj.delete()


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_idempotency_replay_and_conflict():
    from apps.emr.models import ClinicalDiagnosis
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )

    client = APIClient()
    _attach_session(client, fx["doc_user_1"], fx["doc1_grant"])

    # Missing Idempotency-Key -> 400
    missing_key = client.post(
        f"/api/v1/emr/encounters/{enc.id}/diagnoses/",
        {"diagnosis_text": "Migraine"},
        format="json",
    )
    assert missing_key.status_code == 400

    # Same key + same payload -> idempotent replay
    r1 = client.post(
        f"/api/v1/emr/encounters/{enc.id}/diagnoses/",
        {"diagnosis_text": "Migraine"},
        format="json",
        **_emr_headers("diag-idem-key-1"),
    )
    r2 = client.post(
        f"/api/v1/emr/encounters/{enc.id}/diagnoses/",
        {"diagnosis_text": "Migraine"},
        format="json",
        **_emr_headers("diag-idem-key-1"),
    )
    assert r1.status_code == 201
    assert r2.status_code == 200
    assert r1.json()["data"]["id"] == r2.json()["data"]["id"]
    assert ClinicalDiagnosis.objects.filter(encounter=enc).count() == 1

    # Same key + changed payload -> 409 conflict
    r_conflict = client.post(
        f"/api/v1/emr/encounters/{enc.id}/diagnoses/",
        {"diagnosis_text": "Different diagnosis"},
        format="json",
        **_emr_headers("diag-idem-key-1"),
    )
    assert r_conflict.status_code == 409


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db(transaction=True)
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_concurrent_note_amendment_version_conflict():
    from apps.emr.models import ClinicalNote, ClinicalNoteVersion
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )

    client = APIClient()
    _attach_session(client, fx["doc_user_1"], fx["doc1_grant"])
    created = client.post(
        f"/api/v1/emr/encounters/{enc.id}/notes/",
        {"note_status": "final", "content": {"assessment": "Baseline final note"}},
        format="json",
        **_emr_headers(),
    )
    assert created.status_code == 201
    note_id = created.json()["data"]["id"]

    barrier = threading.Barrier(2)

    def _worker(tag: str) -> int:
        connections.close_all()
        worker_client = APIClient()
        try:
            _attach_session(worker_client, fx["doc_user_1"], fx["doc1_grant"])
            barrier.wait(timeout=10)
            resp = worker_client.post(
                f"/api/v1/emr/notes/{note_id}/amend/",
                {
                    "content": {"assessment": f"Concurrent update {tag}"},
                    "amendment_reason": f"Concurrent clarification {tag}",
                    "expected_version": 1,
                },
                format="json",
                **_emr_headers(f"race-{tag}-{uuid.uuid4().hex}"),
            )
            return resp.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(list(pool.map(_worker, ["A", "B"])))

    assert statuses == [200, 409]
    note_obj = ClinicalNote.objects.get(id=note_id)
    assert note_obj.current_version == 2
    assert ClinicalNoteVersion.objects.filter(clinical_note=note_obj).count() == 2


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_audit_realtime_zero_phi_and_canonical_integration_adapters():
    from apps.emr.models import NoteStatus

    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )

    client = APIClient()
    _attach_session(client, fx["doc_user_1"], fx["doc1_grant"])

    resp = client.post(
        f"/api/v1/emr/encounters/{enc.id}/notes/",
        {"note_status": "final", "content": {"assessment": "Sensitive clinical text"}},
        format="json",
        **_emr_headers(),
    )
    assert resp.status_code == 201
    note_id = uuid.UUID(resp.json()["data"]["id"])

    assert AuditEvent.objects.filter(
        actor_user=fx["doc_user_1"],
        module_code="FR-EMR",
        resource_type="ClinicalNote",
        outcome=AuditOutcome.SUCCESS,
    ).exists()

    # Zero-PHI realtime envelope check + unregistered safe skip verification
    envelope = _build_emr_realtime_envelope(
        event_type="emr.clinical_note.recorded",
        resource_type=EMR_REALTIME_RESOURCE_MAPPINGS["clinical_note"],
        resource_id=note_id,
        version=1,
        department_id=fx["opd_dept"].id,
        status_value=NoteStatus.FINAL,
        occurred_at=timezone.now(),
        correlation_id=uuid.uuid4(),
    )
    forbidden_phi_keys = {
        "patient_id",
        "patient_name",
        "uhid",
        "substance",
        "diagnosis_text",
        "content",
        "amendment_reason",
    }
    assert forbidden_phi_keys.isdisjoint(envelope.keys())
    assert envelope["event_type"] in EMR_REALTIME_APPROVED_EVENTS
    assert envelope["status"] in EMR_REALTIME_APPROVED_STATUSES["clinical_note"]

    from apps.common.realtime import APPROVED_WS_EVENT_TYPES

    assert "emr.clinical_note.finalized" in APPROVED_WS_EVENT_TYPES
    with patch("apps.emr.services.emit_workspace_event") as mocked_emit:
        _safe_emit_emr_realtime(envelope)
        if "emr.clinical_note.recorded" in APPROVED_WS_EVENT_TYPES:
            mocked_emit.assert_called_once_with("workspace_doctor", envelope)
        else:
            mocked_emit.assert_not_called()


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_r04_nursing_scoped_readonly_and_write_denials():
    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    nurse_user, nurse_grant = _create_nurse_user(fx)

    # Same-dept encounter for patient_1 + cross-dept encounter for patient_1 and patient_2
    enc_dept1 = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
    )
    enc_dept2_p1 = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_2"],
        department=fx["cardio_dept"],
        created_by=fx["rec_user"],
    )
    enc_dept2_p2 = _create_encounter(
        patient=fx["patient_2"],
        doctor=fx["doc_profile_2"],
        department=fx["cardio_dept"],
        created_by=fx["rec_user"],
    )

    doc_client = APIClient()
    _attach_session(doc_client, fx["doc_user_1"], fx["doc1_grant"])
    assert (
        doc_client.post(
            f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
            {"substance": "Penicillin", "severity": "moderate"},
            format="json",
            **_emr_headers(),
        ).status_code
        == 201
    )
    assert (
        doc_client.post(
            f"/api/v1/emr/encounters/{enc_dept1.id}/diagnoses/",
            {"diagnosis_text": "Acute viral fever", "is_primary": True},
            format="json",
            **_emr_headers(),
        ).status_code
        == 201
    )
    note_resp = doc_client.post(
        f"/api/v1/emr/encounters/{enc_dept1.id}/notes/",
        {"note_status": "final", "content": {"assessment": "Hydration advised"}},
        format="json",
        **_emr_headers(),
    )
    assert note_resp.status_code == 201
    note_id = note_resp.json()["data"]["id"]

    nurse_client = APIClient()
    _attach_session(nurse_client, nurse_user, nurse_grant)

    # Scoped GET succeeds in Nurse's department; timeline excludes cross-dept encounters
    r_tl = nurse_client.get(f"/api/v1/emr/patients/{fx['patient_1'].id}/timeline/")
    assert r_tl.status_code == 200
    tl_enc_ids = [item["id"] for item in r_tl.json()["data"]["encounters"]]
    assert str(enc_dept1.id) in tl_enc_ids
    assert str(enc_dept2_p1.id) not in tl_enc_ids

    r_alg = nurse_client.get(f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/")
    assert r_alg.status_code == 200
    assert len(r_alg.json()["data"]) == 1

    r_diag = nurse_client.get(f"/api/v1/emr/encounters/{enc_dept1.id}/diagnoses/")
    assert r_diag.status_code == 200
    assert len(r_diag.json()["data"]) == 1

    r_notes = nurse_client.get(f"/api/v1/emr/encounters/{enc_dept1.id}/notes/")
    assert r_notes.status_code == 200
    assert len(r_notes.json()["data"]) == 1

    # Cross-department encounter and unassigned-department patient reads -> 403 + AuditEvent
    before_denied = AuditEvent.objects.filter(
        actor_user=nurse_user, outcome=AuditOutcome.DENIED
    ).count()
    assert (
        nurse_client.get(
            f"/api/v1/emr/patients/{fx['patient_2'].id}/timeline/"
        ).status_code
        == 403
    )
    assert (
        nurse_client.get(
            f"/api/v1/emr/patients/{fx['patient_2'].id}/allergies/"
        ).status_code
        == 403
    )
    assert (
        nurse_client.get(
            f"/api/v1/emr/encounters/{enc_dept2_p2.id}/diagnoses/"
        ).status_code
        == 403
    )
    assert (
        nurse_client.get(
            f"/api/v1/emr/encounters/{enc_dept2_p2.id}/notes/"
        ).status_code
        == 403
    )

    # All R-04 write operations (even in same department) -> strict 403
    assert (
        nurse_client.post(
            f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
            {"substance": "Sulfa"},
            format="json",
            **_emr_headers(),
        ).status_code
        == 403
    )
    assert (
        nurse_client.post(
            f"/api/v1/emr/encounters/{enc_dept1.id}/diagnoses/",
            {"diagnosis_text": "Nurse unauthorized dx"},
            format="json",
            **_emr_headers(),
        ).status_code
        == 403
    )
    assert (
        nurse_client.post(
            f"/api/v1/emr/encounters/{enc_dept1.id}/notes/",
            {"note_status": "final", "content": {"assessment": "Nurse unauthorized"}},
            format="json",
            **_emr_headers(),
        ).status_code
        == 403
    )
    assert (
        nurse_client.post(
            f"/api/v1/emr/notes/{note_id}/amend/",
            {"content": {"assessment": "Tamper"}, "amendment_reason": "Nurse write"},
            format="json",
            **_emr_headers(),
        ).status_code
        == 403
    )
    assert (
        nurse_client.patch(
            f"/api/v1/emr/encounters/{enc_dept1.id}/notes/",
            {},
            format="json",
        ).status_code
        == 403
    )
    after_denied = AuditEvent.objects.filter(
        actor_user=nurse_user, outcome=AuditOutcome.DENIED
    ).count()
    assert after_denied >= before_denied + 9


@pytest.mark.skipif(not EMR_INSTALLED, reason=SKIP_UNREGISTERED_REASON)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_draft_note_finalized_on_opd_consultation_completion():
    from apps.emr.models import (
        ClinicalNote,
        ClinicalNoteVersion,
        NoteStatus,
        NoteVersionApprovalStatus,
    )
    from apps.opd.services import complete_consultation

    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()

    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.IN_PROGRESS,
    )

    doc_client = APIClient()
    _attach_session(doc_client, fx["doc_user_1"], fx["doc1_grant"])

    draft_resp = doc_client.post(
        f"/api/v1/emr/encounters/{enc.id}/notes/",
        {
            "note_type": "consultation",
            "note_status": "draft",
            "content": {"subjective": "Mild headache", "plan": "Observe"},
        },
        format="json",
        **_emr_headers(),
    )
    assert draft_resp.status_code == 201
    draft_id = uuid.UUID(draft_resp.json()["data"]["id"])

    # Draft cannot be amended prior to finalization
    assert (
        doc_client.post(
            f"/api/v1/emr/notes/{draft_id}/amend/",
            {"content": {"subjective": "Update"}, "amendment_reason": "Too early"},
            format="json",
            **_emr_headers(),
        ).status_code
        == 409
    )

    # Complete OPD consultation -> draft note must finalize cleanly with actor & immutable v1
    completed_enc = complete_consultation(
        encounter_id=enc.id,
        actor_user=fx["doc_user_1"],
        actor_grant=fx["doc1_grant"],
    )
    assert completed_enc.status == EncounterStatus.COMPLETED

    note_obj = ClinicalNote.objects.get(id=draft_id)
    assert note_obj.note_status == NoteStatus.FINAL
    assert note_obj.finalized_by_id == fx["doc_user_1"].id
    assert note_obj.finalized_at is not None
    assert note_obj.version == 2
    assert note_obj.current_version == 1

    ver_1 = ClinicalNoteVersion.objects.get(clinical_note=note_obj, version_number=1)
    assert ver_1.approval_status == NoteVersionApprovalStatus.FINAL
    with pytest.raises(PermissionError):
        ver_1.content = {"subjective": "Mutate"}
        ver_1.save()

    assert AuditEvent.objects.filter(
        actor_user=fx["doc_user_1"],
        module_code="FR-EMR",
        action="emr.clinical_note.finalized",
        resource_type="ClinicalNote",
        resource_id=note_obj.id,
        outcome=AuditOutcome.SUCCESS,
    ).exists()

    # After completion, the auto-finalized note supports controlled reasoned amendments cleanly
    amend_resp = doc_client.post(
        f"/api/v1/emr/notes/{draft_id}/amend/",
        {
            "content": {"subjective": "Mild headache", "plan": "Hydration + Paracetamol PRN"},
            "amendment_reason": "Post-completion clinical addendum",
            "expected_version": note_obj.version,
        },
        format="json",
        **_emr_headers(),
    )
    assert amend_resp.status_code == 200
    assert amend_resp.json()["data"]["note_status"] == NoteStatus.AMENDED
    assert amend_resp.json()["data"]["current_version"] == 2


@pytest.mark.skipif(
    not (EMR_INSTALLED and apps.is_installed("apps.notifications")),
    reason="Requires both apps.emr and apps.notifications installed.",
)
@pytest.mark.django_db
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_allergy_changed_notification_producer_zero_phi():
    from apps.notifications.models import Notification, NotificationPriority

    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    nurse_user, nurse_grant = _create_nurse_user(fx)

    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.IN_PROGRESS,
    )

    doc_client = APIClient()
    _attach_session(doc_client, fx["doc_user_1"], fx["doc1_grant"])
    allergy_resp = doc_client.post(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
        {
            "encounter_id": str(enc.id),
            "substance": "SecretSulfaCompound",
            "reaction": "Anaphylaxis",
            "severity": "severe",
            "status": "active",
        },
        format="json",
        **_emr_headers(),
    )
    assert allergy_resp.status_code == 201
    allergy_id = uuid.UUID(allergy_resp.json()["data"]["id"])

    nur_notifs = Notification.objects.filter(
        recipient_user=nurse_user,
        workspace_slug="nursing",
        event_type="emr.allergy_changed",
        resource_id=allergy_id,
    )
    doc_notifs = Notification.objects.filter(
        recipient_user=fx["doc_user_1"],
        workspace_slug="doctor",
        event_type="emr.allergy_changed",
        resource_id=allergy_id,
    )
    assert nur_notifs.count() == 1
    assert doc_notifs.count() == 1
    n_row = nur_notifs.first()
    assert n_row is not None
    assert n_row.priority == NotificationPriority.HIGH
    assert n_row.department_id == fx["opd_dept"].id
    assert "SecretSulfaCompound" not in n_row.title + n_row.message
    assert "Anaphylaxis" not in n_row.title + n_row.message
    assert fx["patient_1"].first_name not in n_row.title + n_row.message
    _ = nurse_grant


def _create_department_nurse(fx, department):
    now = timezone.now()
    admin_actor = fx["doc1_grant"].approved_by
    r04 = Role.objects.get(code="R-04")
    ws_nurse = Workspace.objects.get(slug="nursing")
    user = User.objects.create_user(
        username=f"emr_nurse_{uuid.uuid4().hex[:6]}",
        password="synthetic-dev-password-only",
        first_name="Meera",
        last_name="Nurse",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur = UserRole.objects.create(
        user=user,
        role=r04,
        department=department,
        valid_from=now - timedelta(hours=1),
        assigned_by=admin_actor,
        is_active=True,
    )
    grant = WorkspaceGrant.objects.create(
        user_role=ur,
        workspace=ws_nurse,
        valid_from=now - timedelta(hours=1),
        approved_by=admin_actor,
    )
    return user, grant


@pytest.mark.skipif(
    not (EMR_INSTALLED and apps.is_installed("apps.notifications")),
    reason="Requires both apps.emr and apps.notifications installed.",
)
@pytest.mark.django_db(transaction=True)
@override_settings(ROOT_URLCONF="apps.emr.testing_urls")
def test_emr_allergy_changed_scoping_replay_rollback_and_failure_isolation():
    from apps.emr.models import PatientAllergy
    from apps.notifications.models import Notification
    from apps.notifications.services import try_notify_scoped_recipients

    fx = seed_appointment_fixtures()
    _grant_opd_permissions()
    _grant_emr_permissions()
    nurse_opd, _ = _create_nurse_user(fx)
    nurse_cardio, _ = _create_department_nurse(fx, fx["cardio_dept"])
    peer_doc_user, _, _, peer_doc_profile = _create_same_department_peer_doctor(fx)
    ungranted_doc_user, _, ungranted_doc_grant, ungranted_doc_profile = (
        _create_same_department_peer_doctor(fx)
    )
    ungranted_doc_grant.revoked_at = timezone.now()
    ungranted_doc_grant.save(update_fields=["revoked_at"])

    # Historical completed encounter in OPD for a third doctor must NOT receive future alerts
    hist_doc_user, _, _, hist_profile = _create_same_department_peer_doctor(fx)
    _create_encounter(
        patient=fx["patient_1"],
        doctor=hist_profile,
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.COMPLETED,
    )
    # Patient has an active OPD encounter with ungranted_doc_profile (revoked grant -> excluded)
    _create_encounter(
        patient=fx["patient_1"],
        doctor=ungranted_doc_profile,
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.IN_PROGRESS,
    )

    enc = _create_encounter(
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        created_by=fx["rec_user"],
        status=EncounterStatus.IN_PROGRESS,
    )

    doc_client = APIClient()
    _attach_session(doc_client, fx["doc_user_1"], fx["doc1_grant"])

    # 1. Assigned Doctor & department Nursing receive alert; unassigned same-dept,
    #    historical completed-encounter doctor, ungranted active doctor, cross-dept,
    #    and unrelated roles receive zero notifications.
    idem_key = f"emr-allergy-replay-{uuid.uuid4().hex}"
    allergy_payload = {
        "encounter_id": str(enc.id),
        "substance": "SecretLatexCompound",
        "reaction": "Urticaria",
        "severity": "moderate",
        "status": "active",
    }
    r1 = doc_client.post(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
        allergy_payload,
        format="json",
        **_emr_headers(idem_key),
    )
    assert r1.status_code == 201
    allergy_id = uuid.UUID(r1.json()["data"]["id"])

    r2 = doc_client.post(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
        allergy_payload,
        format="json",
        **_emr_headers(idem_key),
    )
    assert r2.status_code == 200
    assert uuid.UUID(r2.json()["data"]["id"]) == allergy_id

    for excluded_user in (
        peer_doc_user,
        hist_doc_user,
        ungranted_doc_user,
        nurse_cardio,
        fx["doc_user_2"],
        fx["bil_user"],
        fx["rec_user"],
    ):
        assert not Notification.objects.filter(
            recipient_user=excluded_user,
            event_type="emr.allergy_changed",
            resource_id=allergy_id,
        ).exists()

    assert Notification.objects.filter(
        recipient_user=fx["doc_user_1"],
        workspace_slug="doctor",
        event_type="emr.allergy_changed",
        resource_id=allergy_id,
    ).count() == 1

    # Also test patient-level allergy post without encounter_id:
    # notifies active assigned doctor (doc_user_1) ONLY, excludes unassigned peer,
    # historical completed-encounter doctor (hist_doc_user), and revoked-grant doctor!
    r_no_enc = doc_client.post(
        f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
        {"substance": "SecretPatientLevel", "status": "active"},
        format="json",
        **_emr_headers(),
    )
    assert r_no_enc.status_code == 201
    no_enc_id = uuid.UUID(r_no_enc.json()["data"]["id"])
    assert Notification.objects.filter(
        recipient_user=fx["doc_user_1"],
        event_type="emr.allergy_changed",
        resource_id=no_enc_id,
    ).count() == 1
    assert Notification.objects.filter(
        recipient_user=nurse_opd,
        event_type="emr.allergy_changed",
        resource_id=no_enc_id,
    ).count() == 1
    for excluded_user in (peer_doc_user, hist_doc_user, ungranted_doc_user, fx["doc_user_2"]):
        assert not Notification.objects.filter(
            recipient_user=excluded_user,
            event_type="emr.allergy_changed",
            resource_id=no_enc_id,
        ).exists()
    _ = peer_doc_profile

    assert Notification.objects.filter(
        recipient_user=nurse_opd,
        event_type="emr.allergy_changed",
        resource_id=allergy_id,
    ).count() == 1
    first_nur_notif = Notification.objects.get(
        recipient_user=nurse_opd,
        event_type="emr.allergy_changed",
        resource_id=allergy_id,
    )
    dup_rows = try_notify_scoped_recipients(
        workspace_slug="nursing",
        department_id=fx["opd_dept"].id,
        role_codes=("R-04",),
        required_permission=("FR-EMR", "allergy", PermissionAction.VIEW),
        event_type="emr.allergy_changed",
        event_key=f"emr-allergy-nur-{allergy_id}",
        title="Duplicate replay",
        message="Must preserve original row.",
        resource_type="patient_allergy",
        resource_id=allergy_id,
        module_code="FR-EMR",
        action_path="/portal/nursing",
    )
    assert len(dup_rows) == 1
    assert dup_rows[0].id == first_nur_notif.id

    # 2. Unregistered apps.notifications guard keeps allergy persistence working
    orig_is_installed = apps.is_installed
    with patch(
        "apps.emr.services.django_apps.is_installed",
        side_effect=lambda app_label: False if app_label == "apps.notifications" else orig_is_installed(app_label),
    ):
        r_unreg = doc_client.post(
            f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
            {"encounter_id": str(enc.id), "substance": "UnregAllergy", "status": "active"},
            format="json",
            **_emr_headers(),
        )
    assert r_unreg.status_code == 201
    unreg_id = uuid.UUID(r_unreg.json()["data"]["id"])
    assert PatientAllergy.objects.filter(id=unreg_id).exists()
    assert not Notification.objects.filter(resource_id=unreg_id).exists()

    # 3. Outer TX rollback leaves zero allergy rows, zero notifications, zero WS events
    before_allergies = PatientAllergy.objects.count()
    before_notifs = Notification.objects.count()
    with (
        patch("apps.notifications.services.emit_workspace_event") as mocked_ws,
        patch(
            "apps.emr.services.complete_idempotency_lease",
            side_effect=RuntimeError("abort_after_allergy_notify"),
        ),
    ):
        r_rb = doc_client.post(
            f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
            {"encounter_id": str(enc.id), "substance": "RollbackAllergy", "status": "active"},
            format="json",
            **_emr_headers(),
        )
    assert r_rb.status_code == 500
    assert PatientAllergy.objects.count() == before_allergies
    assert Notification.objects.count() == before_notifs
    assert mocked_ws.call_count == 0

    # 4. Savepoint failure isolation preserves primary allergy commit when notification lookup errors
    def _failing_resolver(**_kwargs):
        with connections["default"].cursor() as cur:
            cur.execute("SELECT 1 / 0")
        return []

    with patch(
        "apps.notifications.services.resolve_scoped_recipients",
        side_effect=_failing_resolver,
    ):
        r_sp = doc_client.post(
            f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
            {"encounter_id": str(enc.id), "substance": "SavepointAllergy", "status": "active"},
            format="json",
            **_emr_headers(),
        )
    assert r_sp.status_code == 201
    sp_id = uuid.UUID(r_sp.json()["data"]["id"])
    assert PatientAllergy.objects.filter(id=sp_id).exists()
    assert not Notification.objects.filter(resource_id=sp_id).exists()

    # 5. Post-commit Redis WS failure preserves allergy & durable notification rows
    with patch(
        "apps.notifications.services.emit_workspace_event",
        side_effect=RedisConnectionError("redis down"),
    ):
        r_ws_err = doc_client.post(
            f"/api/v1/emr/patients/{fx['patient_1'].id}/allergies/",
            {"encounter_id": str(enc.id), "substance": "WsDownAllergy", "status": "active"},
            format="json",
            **_emr_headers(),
        )
    assert r_ws_err.status_code == 201
    ws_down_id = uuid.UUID(r_ws_err.json()["data"]["id"])
    assert PatientAllergy.objects.filter(id=ws_down_id).exists()
    assert Notification.objects.filter(
        recipient_user=nurse_opd,
        event_key=f"emr-allergy-nur-{ws_down_id}",
    ).exists()
