import asyncio
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from asgiref.sync import sync_to_async
from django.conf import settings as django_settings
from django.core.management import call_command
from django.db import close_old_connections, connections
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import DocumentNumberSequence, HospitalProfile
from apps.appointments.models import DoctorProfile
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
from apps.opd.models import Encounter, EncounterStatus
from apps.patients.models import IdentityStatus, Patient, PatientType
from apps.prescriptions.models import (
    Medicine,
    MedicineDosageForm,
    Prescription,
    PrescriptionItem,
    PrescriptionStatus,
)
from config.asgi import application


def _grant_rx_permissions(*, include_doctor_update=True, include_doctor_approve=True, include_doctor_cancel=True):
    perms = {
        (mod, res, act): Permission.objects.get_or_create(
            module_code=mod, resource_code=res, action=act
        )[0]
        for mod, res, act in [
            ("FR-RX", "medicine", PermissionAction.VIEW),
            ("FR-RX", "medicine", PermissionAction.CONFIGURE),
            ("FR-RX", "prescription", PermissionAction.VIEW),
            ("FR-RX", "prescription", PermissionAction.CREATE),
            ("FR-RX", "prescription", PermissionAction.UPDATE),
            ("FR-RX", "prescription", PermissionAction.APPROVE),
            ("FR-RX", "prescription", PermissionAction.CANCEL),
        ]
    }
    doc_role, _ = Role.objects.get_or_create(
        code="R-03",
        defaults={"name": "Doctor", "is_system_role": True, "is_active": True},
    )
    phm_role, _ = Role.objects.get_or_create(
        code="R-06",
        defaults={"name": "Pharmacist", "is_system_role": True, "is_active": True},
    )
    adm_role, _ = Role.objects.get_or_create(
        code="R-01",
        defaults={"name": "Hospital Administrator", "is_system_role": True, "is_active": True},
    )

    doc_keys = [
        ("FR-RX", "medicine", PermissionAction.VIEW),
        ("FR-RX", "prescription", PermissionAction.VIEW),
        ("FR-RX", "prescription", PermissionAction.CREATE),
    ]
    if include_doctor_update:
        doc_keys.append(("FR-RX", "prescription", PermissionAction.UPDATE))
    if include_doctor_approve:
        doc_keys.append(("FR-RX", "prescription", PermissionAction.APPROVE))
    if include_doctor_cancel:
        doc_keys.append(("FR-RX", "prescription", PermissionAction.CANCEL))

    for key in doc_keys:
        RolePermission.objects.get_or_create(
            role=doc_role, permission=perms[key], scope_type=ScopeType.DEPARTMENT
        )

    for key in [
        ("FR-RX", "medicine", PermissionAction.VIEW),
        ("FR-RX", "prescription", PermissionAction.VIEW),
    ]:
        RolePermission.objects.get_or_create(
            role=phm_role, permission=perms[key], scope_type=ScopeType.DEPARTMENT
        )

    for key in [
        ("FR-RX", "medicine", PermissionAction.VIEW),
        ("FR-RX", "medicine", PermissionAction.CONFIGURE),
    ]:
        RolePermission.objects.get_or_create(
            role=adm_role, permission=perms[key], scope_type=ScopeType.HOSPITAL
        )
    return perms


def _seed_rx_fixtures(fx):
    now = timezone.now()
    admin_user = fx["rec_grant"].approved_by
    _grant_rx_permissions()

    DocumentNumberSequence.objects.get_or_create(
        document_type="PRESCRIPTION",
        financial_year="2026-27",
        defaults={"prefix": "RX", "current_value": 1000, "padding_length": 6},
    )

    med_para, _ = Medicine.objects.get_or_create(
        medicine_code="MED-PARA-500",
        defaults={
            "generic_name": "Paracetamol",
            "brand_name": "Calpol Demo 500",
            "strength": "500 mg",
            "dosage_form": MedicineDosageForm.TABLET,
            "applicable_routes": ["oral"],
            "default_route": "oral",
            "is_active": True,
            "created_by": admin_user,
            "updated_by": admin_user,
        },
    )
    med_salb, _ = Medicine.objects.get_or_create(
        medicine_code="MED-SALB-100",
        defaults={
            "generic_name": "Salbutamol",
            "brand_name": "AsthaDemo Inhaler",
            "strength": "100 mcg/puff",
            "dosage_form": MedicineDosageForm.INHALER,
            "applicable_routes": ["inhalation"],
            "default_route": "inhalation",
            "is_active": True,
            "created_by": admin_user,
            "updated_by": admin_user,
        },
    )
    med_inactive, _ = Medicine.objects.get_or_create(
        medicine_code="MED-INACT-99",
        defaults={
            "generic_name": "Archived Compound",
            "strength": "10 mg",
            "dosage_form": MedicineDosageForm.TABLET,
            "applicable_routes": ["oral"],
            "default_route": "oral",
            "is_active": False,
            "created_by": admin_user,
            "updated_by": admin_user,
        },
    )

    sfx = uuid.uuid4().hex[:6]
    # Admin user + grant
    adm_role = Role.objects.get(code="R-01")
    adm_ws, _ = Workspace.objects.get_or_create(
        slug="administration",
        defaults={"portal_index": 0, "name": "Administration", "audience": "staff", "requires_grant": True},
    )
    ur_adm = UserRole.objects.create(
        user=admin_user,
        role=adm_role,
        department=None,
        valid_from=now,
        assigned_by=admin_user,
        is_active=True,
    )
    adm_grant = WorkspaceGrant.objects.create(
        workspace=adm_ws,
        user_role=ur_adm,
        valid_from=now,
        approved_by=admin_user,
    )

    # Second OPD peer doctor
    doc_role = Role.objects.get(code="R-03")
    doc_ws = Workspace.objects.get(slug="doctor")
    peer_doc_user = User.objects.create_user(
        username=f"doc.rx.peer.{sfx}",
        password="SyntheticPassword123!",
        first_name="Dr",
        last_name="Peer",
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
    peer_doc_grant = WorkspaceGrant.objects.create(
        workspace=doc_ws,
        user_role=ur_peer,
        valid_from=now,
        approved_by=admin_user,
    )
    DoctorProfile.objects.create(
        user=peer_doc_user,
        department=fx["opd_dept"],
        registration_number=f"NMC-PEER-{sfx}",
        consultation_room_label="OPD Room 2",
        default_service=fx["svc_gen"],
    )

    # Pharmacist
    from apps.administration.models import Department

    hosp = HospitalProfile.objects.get(hospital_code="LKSH")
    phm_dept, _ = Department.objects.get_or_create(
        code="PHM",
        defaults={
            "hospital": hosp,
            "name": "Pharmacy",
            "is_clinical": True,
            "allows_appointments": False,
            "is_active": True,
        },
    )
    phm_role = Role.objects.get(code="R-06")
    phm_ws, _ = Workspace.objects.get_or_create(
        slug="pharmacy",
        defaults={"portal_index": 13, "name": "Pharmacy", "audience": "staff", "requires_grant": True},
    )
    phm_user = User.objects.create_user(
        username=f"phm.{sfx}",
        password="SyntheticPassword123!",
        first_name="Pharm",
        last_name="Staff",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_phm = UserRole.objects.create(
        user=phm_user,
        role=phm_role,
        department=phm_dept,
        valid_from=now,
        assigned_by=admin_user,
        is_active=True,
    )
    phm_grant = WorkspaceGrant.objects.create(
        workspace=phm_ws,
        user_role=ur_phm,
        valid_from=now,
        approved_by=admin_user,
    )

    # Nurse
    nur_role, _ = Role.objects.get_or_create(
        code="R-04",
        defaults={"name": "Nurse", "is_system_role": True, "is_active": True},
    )
    nur_ws, _ = Workspace.objects.get_or_create(
        slug="nursing",
        defaults={"portal_index": 5, "name": "Nursing", "audience": "staff", "requires_grant": True},
    )
    nur_user = User.objects.create_user(
        username=f"nur.{sfx}",
        password="SyntheticPassword123!",
        first_name="Ward",
        last_name="Nurse",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_nur = UserRole.objects.create(
        user=nur_user,
        role=nur_role,
        department=fx["opd_dept"],
        valid_from=now,
        assigned_by=admin_user,
        is_active=True,
    )
    nur_grant = WorkspaceGrant.objects.create(
        workspace=nur_ws,
        user_role=ur_nur,
        valid_from=now,
        approved_by=admin_user,
    )

    return {
        "admin_user": admin_user,
        "adm_grant": adm_grant,
        "peer_doc_user": peer_doc_user,
        "peer_doc_grant": peer_doc_grant,
        "phm_user": phm_user,
        "phm_grant": phm_grant,
        "nur_user": nur_user,
        "nur_grant": nur_grant,
        "med_para": med_para,
        "med_salb": med_salb,
        "med_inactive": med_inactive,
    }


def _checked_in_encounter(fx, *, hour=10, minute=0, key_suffix="1"):
    appt = _seed_confirmed_appointment(fx, hour=hour, minute=minute)
    rec = APIClient()
    _attach_session(rec, fx["rec_user"], fx["rec_grant"])
    res = rec.post(
        f"/api/v1/appointments/{appt.id}/check-in/",
        data={"counter_label": "OPD Room 1"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"rx-ci-{key_suffix}",
    )
    assert res.status_code == 200
    body = res.json()["data"]
    return appt, Encounter.objects.get(id=body["encounter_id"])


@pytest.mark.django_db
def test_rx_medicine_master_rbac_assigned_doctor_isolation_and_context_guards():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    rx_fx = _seed_rx_fixtures(fx)
    _, enc = _checked_in_encounter(fx, hour=10, minute=0, key_suffix="1")

    doc1 = APIClient()
    _attach_session(doc1, fx["doc_user_1"], fx["doc1_grant"])
    doc_peer = APIClient()
    _attach_session(doc_peer, rx_fx["peer_doc_user"], rx_fx["peer_doc_grant"])
    doc_other = APIClient()
    _attach_session(doc_other, fx["doc_user_2"], fx["doc2_grant"])
    adm = APIClient()
    _attach_session(adm, rx_fx["admin_user"], rx_fx["adm_grant"])
    rec = APIClient()
    _attach_session(rec, fx["rec_user"], fx["rec_grant"])
    bil = APIClient()
    _attach_session(bil, fx["bil_user"], fx["bil_grant"])
    nur = APIClient()
    _attach_session(nur, rx_fx["nur_user"], rx_fx["nur_grant"])

    # Medicine master search: doctor sees active only; admin creates & toggles active
    med_res = doc1.get("/api/v1/prescriptions/medicines/?search=para")
    assert med_res.status_code == 200
    assert [m["medicine_code"] for m in med_res.json()["data"]] == ["MED-PARA-500"]
    assert all(m["is_active"] for m in med_res.json()["data"])

    # Doctor/Reception/Billing/Nurse cannot create medicine master
    for non_adm in (doc1, rec, bil, nur):
        assert (
            non_adm.post(
                "/api/v1/prescriptions/medicines/",
                data={
                    "medicine_code": "MED-TEST-1",
                    "generic_name": "TestMed",
                    "dosage_form": "tablet",
                },
                format="json",
            ).status_code
            == 403
        )
    # Admin creates new medicine cleanly
    adm_med = adm.post(
        "/api/v1/prescriptions/medicines/",
        data={
            "medicine_code": "MED-ORS-20",
            "generic_name": "ORS Oral Powder",
            "strength": "20.5 g",
            "dosage_form": "powder",
            "applicable_routes": ["oral"],
            "default_route": "oral",
        },
        format="json",
    )
    assert adm_med.status_code == 201

    # Non-doctor roles cannot list/create/finalize prescriptions
    for non_doc in (rec, bil, nur):
        assert non_doc.get("/api/v1/prescriptions/").status_code == 403
        assert (
            non_doc.post(
                "/api/v1/prescriptions/",
                data={"encounter_id": str(enc.id), "items": []},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"rx-deny-{uuid.uuid4()}",
            ).status_code
            == 403
        )

    # Peer same-dept and cross-dept doctors denied creation on doc1's encounter
    for unauth_doc in (doc_peer, doc_other):
        assert (
            unauth_doc.post(
                "/api/v1/prescriptions/",
                data={"encounter_id": str(enc.id), "items": []},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"rx-peer-{uuid.uuid4()}",
            ).status_code
            == 403
        )
    assert AuditEvent.objects.filter(
        action="auth.permission_denied",
        module_code="FR-RX",
        outcome=AuditOutcome.DENIED,
    ).exists()

    # Exact permission checks: revoke UPDATE / APPROVE -> 403 (NO fallback to CREATE)
    RolePermission.objects.filter(
        role__code="R-03",
        permission__module_code="FR-RX",
        permission__resource_code="prescription",
        permission__action=PermissionAction.UPDATE,
    ).delete()
    draft_res = doc1.post(
        "/api/v1/prescriptions/",
        data={
            "encounter_id": str(enc.id),
            "clinical_instructions": "Take fluids and rest.",
            "items": [
                {
                    "medicine_id": str(rx_fx["med_para"].id),
                    "dose": "500",
                    "dose_unit": "mg",
                    "route": "oral",
                    "frequency": "TID",
                    "duration": 3,
                    "duration_unit": "days",
                }
            ],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-exact-perm-create",
    )
    assert draft_res.status_code == 201
    rx_id = draft_res.json()["data"]["id"]

    # Without UPDATE, doc1 CANNOT patch despite having CREATE
    assert (
        doc1.patch(
            f"/api/v1/prescriptions/{rx_id}/",
            data={"clinical_instructions": "Updated without UPDATE perm"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-no-update-perm",
        ).status_code
        == 403
    )

    # Restore UPDATE, revoke APPROVE -> CANNOT finalize despite having CREATE & UPDATE
    _grant_rx_permissions(include_doctor_update=True, include_doctor_approve=True)
    RolePermission.objects.filter(
        role__code="R-03",
        permission__module_code="FR-RX",
        permission__resource_code="prescription",
        permission__action=PermissionAction.APPROVE,
    ).delete()
    assert (
        doc1.post(
            f"/api/v1/prescriptions/{rx_id}/finalize/",
            data={},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-no-approve-perm",
        ).status_code
        == 403
    )

    # Merged patient & wrong patient mismatch rejected 409
    assert (
        doc1.post(
            "/api/v1/prescriptions/",
            data={"encounter_id": str(enc.id), "patient_id": str(fx["patient_2"].id)},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-pat-mismatch",
        ).status_code
        == 409
    )
    hosp = HospitalProfile.objects.get(hospital_code="LKSH")
    merged_pat = Patient.objects.create(
        hospital=hosp,
        uhid="NC-2026-991122",
        first_name="Merged",
        last_name="Rx",
        date_of_birth=date(1995, 1, 1),
        patient_type=PatientType.REGULAR,
        identity_status=IdentityStatus.MERGED,
    )
    merged_enc = Encounter.objects.create(
        encounter_number="ENC-2026-991122",
        patient=merged_pat,
        department=fx["opd_dept"],
        doctor=fx["doc_profile_1"],
        status=EncounterStatus.DRAFT,
    )
    assert (
        doc1.post(
            "/api/v1/prescriptions/",
            data={"encounter_id": str(merged_enc.id)},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-merged-pat",
        ).status_code
        == 409
    )

    # Completed encounter blocks new prescription creation without reopening
    enc.status = EncounterStatus.COMPLETED
    enc.save(update_fields=["status", "updated_at"])
    comp_create = doc1.post(
        "/api/v1/prescriptions/",
        data={"encounter_id": str(enc.id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-completed-enc",
    )
    assert comp_create.status_code == 409
    assert comp_create.json()["error"]["code"] == "ENCOUNTER_ALREADY_COMPLETED"


@pytest.mark.django_db
def test_rx_draft_finalize_snapshots_immutability_pdf_and_controlled_cancel():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    rx_fx = _seed_rx_fixtures(fx)
    appt, enc = _checked_in_encounter(fx, hour=10, minute=30, key_suffix="2")

    doc1 = APIClient()
    _attach_session(doc1, fx["doc_user_1"], fx["doc1_grant"])
    doc_peer = APIClient()
    _attach_session(doc_peer, rx_fx["peer_doc_user"], rx_fx["peer_doc_grant"])
    phm = APIClient()
    _attach_session(phm, rx_fx["phm_user"], rx_fx["phm_grant"])
    adm = APIClient()
    _attach_session(adm, rx_fx["admin_user"], rx_fx["adm_grant"])
    rec = APIClient()
    _attach_session(rec, fx["rec_user"], fx["rec_grant"])

    # Reject inactive medicine & unapproved route (zero silent substitution)
    assert (
        doc1.post(
            "/api/v1/prescriptions/",
            data={
                "encounter_id": str(enc.id),
                "items": [
                    {
                        "medicine_id": str(rx_fx["med_inactive"].id),
                        "dose": "10",
                        "dose_unit": "mg",
                        "route": "oral",
                        "frequency": "OD",
                        "duration": 5,
                        "duration_unit": "days",
                    }
                ],
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-inactive-med",
        ).status_code
        == 409
    )
    assert (
        doc1.post(
            "/api/v1/prescriptions/",
            data={
                "encounter_id": str(enc.id),
                "items": [
                    {
                        "medicine_id": str(rx_fx["med_salb"].id),
                        "dose": "2",
                        "dose_unit": "puff",
                        "route": "intravenous",
                        "frequency": "PRN",
                        "duration": 5,
                        "duration_unit": "days",
                    }
                ],
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-bad-route",
        ).status_code
        == 400
    )

    # Create empty draft -> finalize blocked (requires item + instructions)
    create_payload = {
        "encounter_id": str(enc.id),
        "clinical_instructions": "",
        "items": [],
    }
    draft_res = doc1.post(
        "/api/v1/prescriptions/",
        data=create_payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-lifecycle-create",
    )
    assert draft_res.status_code == 201
    rx_id = draft_res.json()["data"]["id"]
    assert draft_res.json()["data"]["prescription_number"].startswith("RX-2026-")

    # Same-key replay returns 200 without duplicating; changed payload returns 409
    assert (
        doc1.post(
            "/api/v1/prescriptions/",
            data=create_payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-lifecycle-create",
        ).status_code
        == 200
    )
    assert (
        doc1.post(
            "/api/v1/prescriptions/",
            data={**create_payload, "clinical_instructions": "Changed"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-lifecycle-create",
        ).status_code
        == 409
    )

    assert (
        doc1.post(
            f"/api/v1/prescriptions/{rx_id}/finalize/",
            data={},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-fin-empty",
        ).status_code
        == 400
    )

    # Draft PDF marked DRAFT; Pharmacist denied viewing draft
    draft_pdf = doc1.get(f"/api/v1/prescriptions/{rx_id}/pdf/")
    assert draft_pdf.status_code == 200
    assert draft_pdf["Content-Type"] == "application/pdf"
    assert draft_pdf["Cache-Control"].startswith("no-store")
    assert b"%PDF" in draft_pdf.content
    assert phm.get(f"/api/v1/prescriptions/{rx_id}/").status_code == 403
    assert phm.get(f"/api/v1/prescriptions/{rx_id}/pdf/").status_code == 403

    # Update draft with valid medicine item + clinical instructions
    patch_res = doc1.patch(
        f"/api/v1/prescriptions/{rx_id}/",
        data={
            "clinical_instructions": "Take Paracetamol after food; maintain hydration.",
            "items": [
                {
                    "medicine_id": str(rx_fx["med_para"].id),
                    "dose": "500",
                    "dose_unit": "mg",
                    "route": "oral",
                    "frequency": "TID",
                    "duration": 5,
                    "duration_unit": "days",
                    "quantity": "15",
                    "instructions": "After meals",
                }
            ],
            "expected_version": 1,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-patch-1",
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["version"] == 2
    assert len(patch_res.json()["data"]["items"]) == 1

    # Finalize atomically
    fin_res = doc1.post(
        f"/api/v1/prescriptions/{rx_id}/finalize/",
        data={"expected_version": 2},
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-fin-ok",
    )
    assert fin_res.status_code == 200
    fin_data = fin_res.json()["data"]
    assert fin_data["status"] == PrescriptionStatus.FINALIZED
    assert fin_data["finalized_by_id"] == str(fx["doc_user_1"].id)
    assert fin_data["prescriber_registration_number_snapshot"] == fx["doc_profile_1"].registration_number
    assert fin_data["items"][0]["generic_name_snapshot"] == "Paracetamol"
    assert fin_data["items"][0]["strength_snapshot"] == "500 mg"

    # Consultation & Appointment untouched
    enc.refresh_from_db()
    appt.refresh_from_db()
    assert enc.status == EncounterStatus.DRAFT
    assert appt.status == "checked_in"

    # Immutability after finalization (API PATCH + ORM save/delete)
    assert (
        doc1.patch(
            f"/api/v1/prescriptions/{rx_id}/",
            data={"clinical_instructions": "Overwrite attempt"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-edit-finalized",
        ).status_code
        == 409
    )
    rx_obj = Prescription.objects.get(id=rx_id)
    rx_obj.clinical_instructions = "ORM tamper"
    with pytest.raises(PermissionError):
        rx_obj.save()
    with pytest.raises(PermissionError):
        rx_obj.delete()
    item_obj = PrescriptionItem.objects.filter(prescription=rx_obj).first()
    with pytest.raises(PermissionError):
        item_obj.delete()

    # Admin updates & deactivates Medicine AFTER finalization -> Rx snapshot & PDF unchanged
    adm_patch = adm.patch(
        f"/api/v1/prescriptions/medicines/{rx_fx['med_para'].id}/",
        data={
            "generic_name": "Paracetamol Reformulated",
            "strength": "650 mg",
            "is_active": False,
        },
        format="json",
    )
    assert adm_patch.status_code == 200

    # Pharmacist & assigned doctor read finalized prescription & PDF with original 500 mg snapshot
    phm_list = phm.get("/api/v1/prescriptions/")
    assert phm_list.status_code == 200
    assert len(phm_list.json()["data"]) == 1
    assert phm_list.json()["data"][0]["items"][0]["strength_snapshot"] == "500 mg"
    assert phm.get(f"/api/v1/prescriptions/{rx_id}/pdf/").status_code == 200
    assert doc_peer.get(f"/api/v1/prescriptions/{rx_id}/pdf/").status_code == 403
    assert rec.get(f"/api/v1/prescriptions/{rx_id}/pdf/").status_code == 403

    # Controlled cancellation requires reason; preserves snapshots; blocks second cancel
    assert (
        doc1.post(
            f"/api/v1/prescriptions/{rx_id}/cancel/",
            data={"cancellation_reason": ""},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-cancel-blank",
        ).status_code
        == 400
    )
    cancel_res = doc1.post(
        f"/api/v1/prescriptions/{rx_id}/cancel/",
        data={"cancellation_reason": "Patient reported prior gastric intolerance."},
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-cancel-ok",
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["data"]["status"] == PrescriptionStatus.CANCELLED
    assert cancel_res.json()["data"]["items"][0]["strength_snapshot"] == "500 mg"
    assert (
        doc1.post(
            f"/api/v1/prescriptions/{rx_id}/cancel/",
            data={"cancellation_reason": "Second cancel"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="rx-cancel-dup",
        ).status_code
        == 409
    )
    assert doc1.get(f"/api/v1/prescriptions/{rx_id}/pdf/?download=true").status_code == 200
    assert AuditEvent.objects.filter(
        action="prescription.pdf_viewed",
        resource_id=uuid.UUID(rx_id),
        outcome=AuditOutcome.SUCCESS,
    ).exists()


@pytest.mark.django_db(transaction=True)
def test_concurrent_rx_finalization_and_seed_idempotency():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    rx_fx = _seed_rx_fixtures(fx)
    _, enc = _checked_in_encounter(fx, hour=11, minute=0, key_suffix="3")

    doc1 = APIClient()
    _attach_session(doc1, fx["doc_user_1"], fx["doc1_grant"])
    draft = doc1.post(
        "/api/v1/prescriptions/",
        data={
            "encounter_id": str(enc.id),
            "clinical_instructions": "Take as prescribed with water.",
            "items": [
                {
                    "medicine_id": str(rx_fx["med_para"].id),
                    "dose": "500",
                    "dose_unit": "mg",
                    "route": "oral",
                    "frequency": "BID",
                    "duration": 3,
                    "duration_unit": "days",
                }
            ],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-conc-draft",
    )
    assert draft.status_code == 201
    rx_id = draft.json()["data"]["id"]

    def attempt_finalize(idx: int):
        close_old_connections()
        c = APIClient()
        _attach_session(c, fx["doc_user_1"], fx["doc1_grant"])
        return c.post(
            f"/api/v1/prescriptions/{rx_id}/finalize/",
            data={},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"rx-conc-fin-{idx}",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_finalize, [1, 2]))

    assert sorted(r.status_code for r in results) == [200, 409]
    assert (
        AuditEvent.objects.filter(
            action="prescription.finalized",
            resource_id=uuid.UUID(rx_id),
            outcome=AuditOutcome.SUCCESS,
        ).count()
        == 1
    )

    with override_settings(DEBUG=True):
        call_command("seed_demo")
        call_command("seed_demo")
    assert Medicine.objects.filter(medicine_code="MED-PARA-500").count() == 1


@pytest.mark.django_db(transaction=True)
@override_settings(
    CHANNEL_LAYERS={"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
)
def test_rx_finalized_zero_phi_post_commit_realtime():
    fx = seed_appointment_fixtures()
    _grant_que_permissions()
    _seed_approved_counters(fx["opd_dept"], fx["rec_dept"])
    rx_fx = _seed_rx_fixtures(fx)
    _, enc = _checked_in_encounter(fx, hour=11, minute=30, key_suffix="4")

    doc1 = APIClient()
    _attach_session(doc1, fx["doc_user_1"], fx["doc1_grant"])
    doc_cardio = APIClient()
    _attach_session(doc_cardio, fx["doc_user_2"], fx["doc2_grant"])
    phm = APIClient()
    _attach_session(phm, rx_fx["phm_user"], rx_fx["phm_grant"])

    draft = doc1.post(
        "/api/v1/prescriptions/",
        data={
            "encounter_id": str(enc.id),
            "clinical_instructions": "Confidential PHI instruction must not appear in WS",
            "items": [
                {
                    "medicine_id": str(rx_fx["med_para"].id),
                    "dose": "500",
                    "dose_unit": "mg",
                    "route": "oral",
                    "frequency": "TID",
                    "duration": 3,
                    "duration_unit": "days",
                }
            ],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="rx-ws-draft",
    )
    assert draft.status_code == 201
    rx_id = draft.json()["data"]["id"]

    cookie_name = django_settings.SESSION_COOKIE_NAME

    def _ws_headers(c: APIClient):
        return [
            (b"host", b"127.0.0.1:8000"),
            (b"origin", b"http://127.0.0.1:8000"),
            (b"cookie", f"{cookie_name}={c.cookies[cookie_name].value}".encode("ascii")),
        ]

    doc1_headers = _ws_headers(doc1)
    phm_headers = _ws_headers(phm)
    doc2_headers = _ws_headers(doc_cardio)
    connections.close_all()

    async def _connect_and_wait(path: str, *, headers, query_string: bytes = b"", expect_event=False, trigger_fn=None):
        incoming: asyncio.Queue = asyncio.Queue()
        await incoming.put({"type": "websocket.connect"})
        sent: list[dict] = []
        accepted = False
        connected_ev = asyncio.Event()
        domain_ev = asyncio.Event()

        async def receive():
            return await incoming.get()

        async def send(msg: dict):
            nonlocal accepted
            if msg["type"] == "websocket.accept":
                accepted = True
            elif msg["type"] == "websocket.send":
                parsed = json.loads(msg["text"])
                sent.append(parsed)
                if parsed.get("event_type") == "workspace.ws.connected":
                    connected_ev.set()
                elif parsed.get("event_type") != "notification.created":
                    domain_ev.set()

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
        await asyncio.wait_for(connected_ev.wait(), timeout=15.0)
        if trigger_fn is not None:
            await trigger_fn()
        if expect_event:
            await asyncio.wait_for(domain_ev.wait(), timeout=15.0)
        await incoming.put({"type": "websocket.disconnect", "code": 1000})
        await asyncio.wait_for(task, timeout=15.0)
        return accepted, sent

    async def _run():
        fin_done = asyncio.Event()

        async def _trigger_fin():
            res = await sync_to_async(
                lambda: doc1.post(
                    f"/api/v1/prescriptions/{rx_id}/finalize/",
                    data={},
                    format="json",
                    HTTP_IDEMPOTENCY_KEY="rx-ws-fin-1",
                ),
                thread_sensitive=True,
            )()
            assert res.status_code == 200
            fin_done.set()

        async def _wait_fin():
            await asyncio.wait_for(fin_done.wait(), timeout=15.0)
            await asyncio.sleep(0.1)

        (
            (acc1, doc1_msgs),
            (acc_phm, phm_msgs),
            (acc2, doc2_msgs),
        ) = await asyncio.gather(
            _connect_and_wait(
                "/ws/v1/workspace/doctor/",
                headers=doc1_headers,
                query_string=f"department_id={fx['opd_dept'].id}".encode("ascii"),
                expect_event=True,
                trigger_fn=_trigger_fin,
            ),
            _connect_and_wait(
                "/ws/v1/workspace/pharmacy/",
                headers=phm_headers,
                expect_event=True,
            ),
            _connect_and_wait(
                "/ws/v1/workspace/doctor/",
                headers=doc2_headers,
                query_string=f"department_id={fx['cardio_dept'].id}".encode("ascii"),
                trigger_fn=_wait_fin,
            ),
        )

        assert acc1 and acc_phm and acc2
        doc1_evs = [
            m
            for m in doc1_msgs
            if m.get("event_type") not in ("workspace.ws.connected", "notification.created")
        ]
        phm_evs = [
            m
            for m in phm_msgs
            if m.get("event_type") not in ("workspace.ws.connected", "notification.created")
        ]
        doc2_evs = [
            m
            for m in doc2_msgs
            if m.get("event_type") not in ("workspace.ws.connected", "notification.created")
        ]

        assert any(m["event_type"] == "prescription.finalized" for m in doc1_evs)
        assert any(m["event_type"] == "prescription.finalized" for m in phm_evs)
        assert doc2_evs == []

        for msg in (*doc1_evs, *phm_evs):
            await validate_realtime_envelope_async(msg)
            s = str(msg)
            assert fx["patient_1"].first_name not in s
            assert fx["patient_1"].uhid not in s
            assert "Paracetamol" not in s
            assert "Confidential PHI" not in s

    asyncio.run(_run())
