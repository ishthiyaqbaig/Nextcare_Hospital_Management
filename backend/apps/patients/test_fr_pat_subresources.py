import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import close_old_connections, connections
from rest_framework.test import APIClient

from apps.administration.models import Department
from apps.audit.models import AuditEvent
from apps.iam.models import (
    IdentityType,
    Role,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)
from apps.opd.models import Encounter
from apps.patients.models import (
    ConsentStatus,
    IdentifierVerificationSource,
    IdentityStatus,
    Patient,
    PatientConsent,
    PatientEmergencyContact,
    PatientGuardian,
    PatientIdentifier,
    ReferralSourceType,
    RegistrationSource,
)
from apps.patients.tests import _attach_session, _seed_iam_patient_fixtures


def _register_sample(client: APIClient, key: str = "subres-p1") -> dict:
    resp = client.post(
        "/api/v1/patients/",
        data={
            "first_name": "Sita",
            "last_name": "Devi",
            "approximate_age": 36,
            "sex": "female",
            "district": "Guntur",
            "registration_source": "rural",
            "is_assisted_registration": True,
            "shared_phone_belongs_to": "Spouse (Raju)",
            "phone": "9876504444",
            "referral_source_type": ReferralSourceType.OUTREACH_CAMP,
            "referring_party_name": "Tadepalli Rural Camp",
            "referring_contact": "9876500001",
            "referral_notes": "Referred for general medicine evaluation",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=key,
    )
    assert resp.status_code == 201, resp.content
    return resp.json()["data"]


@pytest.mark.django_db
def test_rural_assisted_registration_and_referral_information():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])

    created = _register_sample(client, key="rural-ref-001")
    assert created["registration_source"] == RegistrationSource.RURAL
    assert created["is_assisted_registration"] is True
    assert created["shared_phone_belongs_to"] == "Spouse (Raju)"
    assert created["referral_source_type"] == ReferralSourceType.OUTREACH_CAMP
    assert created["referring_party_name"] == "Tadepalli Rural Camp"
    assert created["referring_contact"] == "9876500001"
    assert created["referral_notes"] == "Referred for general medicine evaluation"

    # Second patient sharing the same family mobile gets a distinct UHID cleanly
    second = client.post(
        "/api/v1/patients/",
        data={
            "first_name": "Kiran",
            "approximate_age": 8,
            "phone": "9876504444",
            "shared_phone_belongs_to": "Mother (Sita)",
            "registration_source": "rural",
            "is_assisted_registration": True,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="rural-ref-002",
    )
    assert second.status_code == 201, second.content
    assert second.json()["data"]["uhid"] != created["uhid"]

    # Patch referral metadata cleanly and record audit snapshot
    patched = client.patch(
        f"/api/v1/patients/{created['id']}/",
        data={
            "referral_source_type": ReferralSourceType.DOCTOR,
            "referring_party_name": "Dr. Narayana",
            "referring_contact": "",
        },
        format="json",
    )
    assert patched.status_code == 200, patched.content
    assert patched.json()["data"]["referral_source_type"] == ReferralSourceType.DOCTOR
    assert patched.json()["data"]["referring_party_name"] == "Dr. Narayana"
    assert patched.json()["data"]["referring_contact"] is None


@pytest.mark.django_db
def test_multiple_guardians_crud_primary_switch_and_soft_deactivate():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])
    patient_id = _register_sample(client, key="guard-001")["id"]

    g1 = client.post(
        f"/api/v1/patients/{patient_id}/guardians/",
        data={"full_name": "Raju K", "relationship": "Spouse", "is_primary": True},
        format="json",
        HTTP_IDEMPOTENCY_KEY="guard-create-1",
    )
    assert g1.status_code == 201, g1.content
    g1_id = g1.json()["data"]["id"]

    g2 = client.post(
        f"/api/v1/patients/{patient_id}/guardians/",
        data={
            "full_name": "Lakshmi M",
            "relationship": "Mother",
            "is_primary": True,
            "is_legal_guardian": True,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="guard-create-2",
    )
    assert g2.status_code == 201, g2.content
    g2_id = g2.json()["data"]["id"]

    # Only g2 should now be primary; both remain active
    assert PatientGuardian.objects.get(id=g1_id).is_primary is False
    assert PatientGuardian.objects.get(id=g2_id).is_primary is True

    listing = client.get(f"/api/v1/patients/{patient_id}/guardians/")
    assert listing.status_code == 200
    assert [row["id"] for row in listing.json()["data"]] == [g2_id, g1_id]

    # Soft-deactivate g2; record stays in DB (non-deletable)
    deact = client.patch(
        f"/api/v1/patients/{patient_id}/guardians/{g2_id}/",
        data={"is_active": False},
        format="json",
    )
    assert deact.status_code == 200
    assert deact.json()["data"]["is_active"] is False
    assert deact.json()["data"]["is_primary"] is False
    assert PatientGuardian.objects.filter(patient_id=patient_id).count() == 2
    assert AuditEvent.objects.filter(patient_id=patient_id, action="patient.guardian.created").count() == 2
    assert AuditEvent.objects.filter(patient_id=patient_id, action="patient.guardian.updated").count() == 1


@pytest.mark.django_db
def test_multiple_prioritized_emergency_contacts_crud_and_ordering():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])
    patient_id = _register_sample(client, key="ec-001")["id"]

    ec2 = client.post(
        f"/api/v1/patients/{patient_id}/emergency-contacts/",
        data={"contact_name": "Friend A", "phone": "9000011111", "priority_order": 2},
        format="json",
        HTTP_IDEMPOTENCY_KEY="ec-create-1",
    )
    assert ec2.status_code == 201
    ec1 = client.post(
        f"/api/v1/patients/{patient_id}/emergency-contacts/",
        data={"contact_name": "Brother B", "phone": "9000022222", "priority_order": 1},
        format="json",
        HTTP_IDEMPOTENCY_KEY="ec-create-2",
    )
    assert ec1.status_code == 201

    ordered = client.get(f"/api/v1/patients/{patient_id}/emergency-contacts/").json()["data"]
    assert [row["contact_name"] for row in ordered] == ["Brother B", "Friend A"]

    ec2_id = ec2.json()["data"]["id"]
    deact = client.patch(
        f"/api/v1/patients/{patient_id}/emergency-contacts/{ec2_id}/",
        data={"is_active": False},
        format="json",
    )
    assert deact.status_code == 200
    assert PatientEmergencyContact.objects.filter(patient_id=patient_id, is_active=True).count() == 1
    assert PatientEmergencyContact.objects.filter(patient_id=patient_id).count() == 2


@pytest.mark.django_db
def test_patient_identifiers_crud_abha_validation_duplicate_conflict_and_verify():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])
    patient_id = _register_sample(client, key="ident-001")["id"]

    bad_abha = client.post(
        f"/api/v1/patients/{patient_id}/identifiers/",
        data={"identifier_type": "abha_number", "identifier_value": "1234"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="ident-create-bad",
    )
    assert bad_abha.status_code == 400

    ok_abha = client.post(
        f"/api/v1/patients/{patient_id}/identifiers/",
        data={
            "identifier_type": "abha_number",
            "identifier_value": "12-3456-7890-1234",
            "issuing_authority": "ABDM",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="ident-create-ok",
    )
    assert ok_abha.status_code == 201, ok_abha.content
    ident_id = ok_abha.json()["data"]["id"]
    assert ok_abha.json()["data"]["is_verified"] is False
    assert ok_abha.json()["data"]["verification_source"] == IdentifierVerificationSource.NONE

    # Duplicate active identifier raises clean 409 DUPLICATE_IDENTIFIER
    dup = client.post(
        f"/api/v1/patients/{patient_id}/identifiers/",
        data={
            "identifier_type": "abha_number",
            "identifier_value": "12-3456-7890-1234",
            "issuing_authority": "ABDM",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="ident-create-dup",
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_IDENTIFIER"

    verify = client.patch(
        f"/api/v1/patients/{patient_id}/identifiers/{ident_id}/",
        data={"is_verified": True},
        format="json",
    )
    assert verify.status_code == 200
    assert verify.json()["data"]["is_verified"] is True
    assert verify.json()["data"]["verified_by_id"] == str(fx["rec_user"].id)
    assert PatientIdentifier.objects.filter(patient_id=patient_id, is_active=True).count() == 1


@pytest.mark.django_db
def test_consent_capture_and_withdrawal_lifecycle_and_audit():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])
    patient_id = _register_sample(client, key="cons-001")["id"]

    captured = client.post(
        f"/api/v1/patients/{patient_id}/consents/",
        data={
            "consent_type": "TREATMENT_GENERAL",
            "consent_status": "granted",
            "witness_name": "Nurse Anitha",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="cons-cap-1",
    )
    assert captured.status_code == 201, captured.content
    consent_id = captured.json()["data"]["id"]

    missing_reason = client.post(
        f"/api/v1/patients/{patient_id}/consents/{consent_id}/withdraw/",
        data={"withdrawal_reason": "   "},
        format="json",
        HTTP_IDEMPOTENCY_KEY="cons-wd-bad",
    )
    assert missing_reason.status_code == 400

    withdrawn = client.post(
        f"/api/v1/patients/{patient_id}/consents/{consent_id}/withdraw/",
        data={"withdrawal_reason": "Patient declined procedure"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="cons-wd-ok",
    )
    assert withdrawn.status_code == 200, withdrawn.content
    assert withdrawn.json()["data"]["consent_status"] == ConsentStatus.WITHDRAWN
    assert withdrawn.json()["data"]["withdrawal_reason"] == "Patient declined procedure"
    assert withdrawn.json()["data"]["withdrawn_at"] is not None

    # Cannot withdraw an already withdrawn consent
    re_withdraw = client.post(
        f"/api/v1/patients/{patient_id}/consents/{consent_id}/withdraw/",
        data={"withdrawal_reason": "Repeat"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="cons-wd-repeat",
    )
    assert re_withdraw.status_code == 409
    assert re_withdraw.json()["error"]["code"] == "CONSENT_NOT_WITHDRAWABLE"
    assert PatientConsent.objects.filter(patient_id=patient_id).count() == 1
    assert AuditEvent.objects.filter(patient_id=patient_id, action="patient.consent.withdrawn").count() == 1


@pytest.mark.django_db
def test_subresources_rbac_and_merged_patient_409_protection():
    fx = _seed_iam_patient_fixtures()
    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])
    patient_id = _register_sample(rec_client, key="rbac-001")["id"]

    # Unauthenticated -> 401
    anon_client = APIClient()
    assert anon_client.get(f"/api/v1/patients/{patient_id}/guardians/").status_code == 401

    # Doctor with FR-PAT view cannot mutate sub-resources -> 403
    doc_client = APIClient()
    _attach_session(doc_client, fx["doc_user"], fx["doc_grant"])
    assert (
        doc_client.get(
            f"/api/v1/patients/{patient_id}/guardians/?department_id={fx['doc_grant'].user_role.department_id}"
        ).status_code
        == 200
    )
    assert (
        doc_client.post(
            f"/api/v1/patients/{patient_id}/guardians/",
            data={"full_name": "Unauthorized"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rbac-doc-post",
        ).status_code
        == 403
    )

    # Unrelated role (Lab Tech R-07) cannot view or mutate -> 403
    lab_role, _ = Role.objects.get_or_create(
        code="R-07", defaults={"name": "Laboratory Technician"}
    )
    lab_ws, _ = Workspace.objects.get_or_create(
        slug="laboratory", defaults={"name": "Laboratory"}
    )
    lab_user = User.objects.create_user(
        username="pat.sub.lab",
        password="TestUser!2026#",
        first_name="Lab",
        account_state=fx["doc_user"].account_state,
        is_active=True,
        identity_type=IdentityType.STAFF,
    )
    lab_ur = UserRole.objects.create(
        user=lab_user,
        role=lab_role,
        valid_from=fx["doc_grant"].user_role.valid_from,
        assigned_by=fx["doc_grant"].user_role.assigned_by,
        is_active=True,
    )
    lab_grant = WorkspaceGrant.objects.create(
        user_role=lab_ur,
        workspace=lab_ws,
        valid_from=fx["doc_grant"].valid_from,
        approved_by=fx["doc_grant"].approved_by,
    )
    lab_client = APIClient()
    _attach_session(lab_client, lab_user, lab_grant)
    assert lab_client.get(f"/api/v1/patients/{patient_id}/consents/").status_code == 403

    # Merged patient blocks sub-resource mutations with 409
    Patient.objects.filter(id=patient_id).update(identity_status=IdentityStatus.MERGED)
    r_merged = rec_client.post(
        f"/api/v1/patients/{patient_id}/identifiers/",
        data={"identifier_type": "voter_id", "identifier_value": "ABC1234567"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="rbac-merged-post",
    )
    assert r_merged.status_code == 409
    assert r_merged.json()["error"]["code"] == "PATIENT_MERGED_IMMUTABLE"


@pytest.mark.django_db
def test_consent_rejects_arbitrary_document_id_and_withdrawn_on_initial_registration():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])

    # Reject non-null document_id during initial registration
    r_reg_doc = client.post(
        "/api/v1/patients/",
        data={
            "first_name": "DocCheck",
            "approximate_age": 30,
            "consents": [
                {
                    "consent_type": "TREATMENT_GENERAL",
                    "consent_status": "granted",
                    "document_id": str(uuid.uuid4()),
                }
            ],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="doc-reg-1",
    )
    assert r_reg_doc.status_code == 400

    # Reject withdrawn status during initial registration
    r_reg_wd = client.post(
        "/api/v1/patients/",
        data={
            "first_name": "WdCheck",
            "approximate_age": 30,
            "consents": [
                {
                    "consent_type": "TREATMENT_GENERAL",
                    "consent_status": "withdrawn",
                }
            ],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="wd-reg-1",
    )
    assert r_reg_wd.status_code == 400

    # Valid registration then reject non-null document_id & withdrawn on sub-resource capture
    patient_id = _register_sample(client, key="doc-sub-base")["id"]
    r_sub_doc = client.post(
        f"/api/v1/patients/{patient_id}/consents/",
        data={
            "consent_type": "TREATMENT_GENERAL",
            "consent_status": "granted",
            "document_id": str(uuid.uuid4()),
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="doc-sub-1",
    )
    assert r_sub_doc.status_code == 400

    r_sub_wd = client.post(
        f"/api/v1/patients/{patient_id}/consents/",
        data={
            "consent_type": "TREATMENT_GENERAL",
            "consent_status": "withdrawn",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="wd-sub-1",
    )
    assert r_sub_wd.status_code == 400


@pytest.mark.django_db
def test_identifier_distinguishes_manual_sighting_from_external_abdm_and_reactivation_conflict():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])
    patient_id = _register_sample(client, key="abdm-src-1")["id"]

    # Local ABHA address validation passes format check; staff sighting never claims external_abdm
    r_addr = client.post(
        f"/api/v1/patients/{patient_id}/identifiers/",
        data={
            "identifier_type": "abha_address",
            "identifier_value": "sita.devi@abdm",
            "is_verified": True,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="abha-addr-1",
    )
    assert r_addr.status_code == 201, r_addr.content
    addr_data = r_addr.json()["data"]
    assert addr_data["is_verified"] is True
    assert addr_data["verification_source"] == IdentifierVerificationSource.MANUAL_STAFF_SIGHTING

    # Invalid ABHA address rejected
    r_bad_addr = client.post(
        f"/api/v1/patients/{patient_id}/identifiers/",
        data={"identifier_type": "abha_address", "identifier_value": "bad-address"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="abha-addr-bad",
    )
    assert r_bad_addr.status_code == 400

    # Deactivating and re-creating same identifier succeeds, and reactivating old duplicate raises 409
    r_deact = client.patch(
        f"/api/v1/patients/{patient_id}/identifiers/{addr_data['id']}/",
        data={"is_active": False, "is_verified": False},
        format="json",
    )
    assert r_deact.status_code == 200
    assert r_deact.json()["data"]["verification_source"] == IdentifierVerificationSource.NONE

    r_readd = client.post(
        f"/api/v1/patients/{patient_id}/identifiers/",
        data={"identifier_type": "abha_address", "identifier_value": "sita.devi@abdm"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="abha-addr-2",
    )
    assert r_readd.status_code == 201

    r_reactivate = client.patch(
        f"/api/v1/patients/{patient_id}/identifiers/{addr_data['id']}/",
        data={"is_active": True},
        format="json",
    )
    assert r_reactivate.status_code == 409
    assert r_reactivate.json()["error"]["code"] == "DUPLICATE_IDENTIFIER"


@pytest.mark.django_db
def test_subresource_post_idempotency_replay_conflict_and_missing_key():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])
    patient_id = _register_sample(client, key="idem-sub-base")["id"]

    # Missing Idempotency-Key across all 5 sub-resource POST endpoints -> 400
    assert (
        client.post(
            f"/api/v1/patients/{patient_id}/guardians/",
            data={"full_name": "Missing Key"},
            format="json",
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/patients/{patient_id}/emergency-contacts/",
            data={"contact_name": "Missing Key"},
            format="json",
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/patients/{patient_id}/identifiers/",
            data={"identifier_type": "voter_id", "identifier_value": "XYZ999"},
            format="json",
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/patients/{patient_id}/consents/",
            data={"consent_type": "TREATMENT_GENERAL", "consent_status": "granted"},
            format="json",
        ).status_code
        == 400
    )

    # Identical retry replays 200 without duplicate record; payload mismatch with same key -> 409
    payload = {"full_name": "Idem Guardian", "relationship": "Father", "is_primary": True}
    first = client.post(
        f"/api/v1/patients/{patient_id}/guardians/",
        data=payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-g-key-1",
    )
    assert first.status_code == 201
    replay = client.post(
        f"/api/v1/patients/{patient_id}/guardians/",
        data=payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-g-key-1",
    )
    assert replay.status_code == 200
    assert replay.json()["data"]["id"] == first.json()["data"]["id"]
    assert PatientGuardian.objects.filter(patient_id=patient_id).count() == 1

    mismatch = client.post(
        f"/api/v1/patients/{patient_id}/guardians/",
        data={"full_name": "Different Guardian"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-g-key-1",
    )
    assert mismatch.status_code == 409

    # Consent capture + withdrawal replay cleanly on network retry
    c_first = client.post(
        f"/api/v1/patients/{patient_id}/consents/",
        data={"consent_type": "TELEMED", "consent_status": "granted"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-c-key-1",
    )
    assert c_first.status_code == 201
    cid = c_first.json()["data"]["id"]

    w_first = client.post(
        f"/api/v1/patients/{patient_id}/consents/{cid}/withdraw/",
        data={"withdrawal_reason": "Patient request"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-w-key-1",
    )
    assert w_first.status_code == 200
    w_replay = client.post(
        f"/api/v1/patients/{patient_id}/consents/{cid}/withdraw/",
        data={"withdrawal_reason": "Patient request"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-w-key-1",
    )
    assert w_replay.status_code == 200
    assert w_replay.json()["data"]["withdrawn_at"] == w_first.json()["data"]["withdrawn_at"]


@pytest.mark.django_db
def test_doctor_department_patient_scope_admin_audit_policy_and_merged_redirect():
    fx = _seed_iam_patient_fixtures()
    rec_client = APIClient()
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])

    target_pat = _register_sample(rec_client, key="scope-target")["id"]
    source_pat = _register_sample(rec_client, key="scope-source")["id"]
    other_dept_pat = _register_sample(rec_client, key="scope-other-dept")["id"]

    # Assign other_dept_pat to EMER encounter; target_pat has encounter in doctor's dept
    doc_dept = fx["doc_grant"].user_role.department
    emer_dept, _ = Department.objects.get_or_create(
        code="EMER",
        defaults={"hospital": fx["hospital"], "name": "Emergency", "is_clinical": True},
    )
    Encounter.objects.create(
        encounter_number="ENC-PAT-OTHER-1",
        patient_id=other_dept_pat,
        department=emer_dept,
    )
    Encounter.objects.create(
        encounter_number="ENC-PAT-OWN-1",
        patient_id=target_pat,
        department=doc_dept,
    )

    doc_client = APIClient()
    _attach_session(doc_client, fx["doc_user"], fx["doc_grant"])

    # R-03 omitting ?department_id= on sub-resources is denied (403)
    assert doc_client.get(f"/api/v1/patients/{target_pat}/guardians/").status_code == 403
    # R-03 with own department_id succeeds for patient in own department
    assert (
        doc_client.get(
            f"/api/v1/patients/{target_pat}/guardians/?department_id={doc_dept.id}"
        ).status_code
        == 200
    )
    # R-03 is denied (403) & excluded from directory for patient assigned solely to another clinical department
    assert doc_client.get(f"/api/v1/patients/{other_dept_pat}/").status_code == 403
    assert (
        doc_client.get(
            f"/api/v1/patients/{other_dept_pat}/guardians/?department_id={doc_dept.id}"
        ).status_code
        == 403
    )
    listed_ids = [row["id"] for row in doc_client.get("/api/v1/patients/").json()["data"]]
    assert other_dept_pat not in listed_ids
    assert target_pat in listed_ids

    # Admin R-01 & Auditor R-15 remain denied without approved FR-PAT IAM grant
    for rcode, ws_slug in [("R-01", "administration"), ("R-15", "administration")]:
        role, _ = Role.objects.get_or_create(code=rcode, defaults={"name": rcode})
        ws, _ = Workspace.objects.get_or_create(slug=ws_slug, defaults={"name": ws_slug})
        u = User.objects.create_user(
            username=f"pat.{rcode.lower()}",
            password="SyntheticTest!Pass99",
            first_name=rcode,
            account_state=fx["doc_user"].account_state,
            is_active=True,
            identity_type=IdentityType.STAFF,
        )
        ur = UserRole.objects.create(
            user=u,
            role=role,
            valid_from=fx["doc_grant"].user_role.valid_from,
            assigned_by=fx["doc_grant"].user_role.assigned_by,
            is_active=True,
        )
        grant = WorkspaceGrant.objects.create(
            user_role=ur,
            workspace=ws,
            valid_from=fx["doc_grant"].valid_from,
            approved_by=fx["doc_grant"].approved_by,
        )
        c = APIClient()
        _attach_session(c, u, grant)
        assert c.get(f"/api/v1/patients/{target_pat}/").status_code == 403
        assert c.get(f"/api/v1/patients/{target_pat}/consents/").status_code == 403

    # Canonical merged patient reference exposed cleanly to authorized caller
    Patient.objects.filter(id=source_pat).update(
        identity_status=IdentityStatus.MERGED,
        merged_into_patient_id=target_pat,
    )
    r_merged_detail = rec_client.get(f"/api/v1/patients/{source_pat}/")
    assert r_merged_detail.status_code == 200
    assert r_merged_detail.json()["data"]["merged_into_patient_id"] == str(target_pat)


@pytest.mark.django_db
def test_inactive_guardian_cannot_clear_primary_and_plural_reg_audit_and_spoof_check():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])

    # Block registration_source spoofing ("er" / "portal" rejected at counter endpoint)
    assert (
        client.post(
            "/api/v1/patients/",
            data={"first_name": "Spoof", "approximate_age": 20, "registration_source": "portal"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="spoof-src-1",
        ).status_code
        == 400
    )

    # Plural guardians / emergency_contacts / identifiers recorded accurately in AuditEvent snapshot
    reg = client.post(
        "/api/v1/patients/",
        data={
            "first_name": "Plural",
            "approximate_age": 45,
            "registration_source": "rural",
            "is_assisted_registration": True,
            "referral_source_type": ReferralSourceType.DOCTOR,
            "guardians": [
                {"full_name": "G One", "is_primary": True},
                {"full_name": "G Two", "is_primary": False},
            ],
            "emergency_contacts": [
                {"contact_name": "EC One", "priority_order": 1},
                {"contact_name": "EC Two", "priority_order": 2},
            ],
            "identifiers": [
                {"identifier_type": "voter_id", "identifier_value": "VOT-1001"},
            ],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="plural-reg-1",
    )
    assert reg.status_code == 201, reg.content
    pid = reg.json()["data"]["id"]
    audit = AuditEvent.objects.get(action="patient.registered", patient_id=pid)
    assert audit.after_snapshot["has_guardian"] is True
    assert audit.after_snapshot["guardian_count"] == 2
    assert audit.after_snapshot["has_emergency_contact"] is True
    assert audit.after_snapshot["emergency_contact_count"] == 2
    assert audit.after_snapshot["identifier_count"] == 1
    assert audit.after_snapshot["registration_source"] == RegistrationSource.RURAL
    assert audit.after_snapshot["is_assisted_registration"] is True

    g1 = PatientGuardian.objects.get(patient_id=pid, guardian_name="G One")
    g2 = PatientGuardian.objects.get(patient_id=pid, guardian_name="G Two")
    assert client.patch(
        f"/api/v1/patients/{pid}/guardians/{g2.id}/",
        data={"is_active": False},
        format="json",
    ).status_code == 200

    # Marking inactive guardian g2 as primary must fail (400) without clearing g1.is_primary
    r_bad_primary = client.patch(
        f"/api/v1/patients/{pid}/guardians/{g2.id}/",
        data={"is_primary": True},
        format="json",
    )
    assert r_bad_primary.status_code == 400
    g1.refresh_from_db()
    assert g1.is_primary is True


@pytest.mark.django_db(transaction=True)
def test_concurrent_primary_guardian_switch_retains_single_primary():
    fx = _seed_iam_patient_fixtures()
    client = APIClient()
    _attach_session(client, fx["rec_user"], fx["rec_grant"])
    pid = _register_sample(client, key="conc-g-base")["id"]

    g_a = client.post(
        f"/api/v1/patients/{pid}/guardians/",
        data={"full_name": "Alpha", "is_primary": True},
        format="json",
        HTTP_IDEMPOTENCY_KEY="conc-g-a",
    ).json()["data"]["id"]
    g_b = client.post(
        f"/api/v1/patients/{pid}/guardians/",
        data={"full_name": "Beta", "is_primary": False},
        format="json",
        HTTP_IDEMPOTENCY_KEY="conc-g-b",
    ).json()["data"]["id"]

    def _promote(gid: str) -> int:
        close_old_connections()
        try:
            c = APIClient()
            _attach_session(c, fx["rec_user"], fx["rec_grant"])
            res = c.patch(
                f"/api/v1/patients/{pid}/guardians/{gid}/",
                data={"is_primary": True},
                format="json",
            )
            return res.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(_promote, [g_a, g_b]))

    assert all(code == 200 for code in statuses)
    assert PatientGuardian.objects.filter(patient_id=pid, is_active=True, is_primary=True).count() == 1

