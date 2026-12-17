import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, Mock

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import DocumentNumberSequence, SystemConfiguration
from apps.appointments.tests import _attach_session, seed_appointment_fixtures
from apps.audit.models import AuditEvent
from apps.beds.models import (
    Bed,
    BedStatus,
    BedType,
    Room,
    RoomType,
    Ward,
    WardGenderPolicy,
    WardType,
)
from apps.emr.models import AllergyStatus, PatientAllergy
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
from apps.ipd.models import (
    Admission,
    AdmissionCategory,
    AdmissionSource,
    AdmissionStatus,
)
from apps.notifications.models import Notification
from apps.nursing.contracts import get_admission_nursing_summary
from apps.nursing.models import (
    AssessmentType,
    CarePlanStatus,
    CareSetting,
    CareTaskStatus,
    EscalationLevel,
    IntakeOutputRecord,
    IoCategory,
    IoEntryType,
    MarAdministrationStatus,
    MedicationAdministrationRecord,
    NursingCarePlan,
    NursingCareTask,
    SeniorApprovalRequestType,
    SeniorApprovalStatus,
    SeniorNursingApproval,
    ShiftCode,
    ShiftHandover,
    ShiftHandoverStatus,
)
from apps.opd.models import (
    ConsultationServiceSnapshotStatus,
    Encounter,
    EncounterStatus,
)
from apps.prescriptions.models import (
    Medicine,
    MedicineDosageForm,
    Prescription,
    PrescriptionItem,
    PrescriptionStatus,
)


def _grant_inpatient_nursing_permissions():
    perm_specs = [
        ("worklist", PermissionAction.VIEW),
        ("assessment", PermissionAction.VIEW),
        ("assessment", PermissionAction.CREATE),
        ("assessment", PermissionAction.UPDATE),
        ("care_plan", PermissionAction.VIEW),
        ("care_plan", PermissionAction.CREATE),
        ("care_plan", PermissionAction.UPDATE),
        ("mar", PermissionAction.VIEW),
        ("mar", PermissionAction.CREATE),
        ("mar", PermissionAction.ADMINISTER),
        ("intake_output", PermissionAction.VIEW),
        ("intake_output", PermissionAction.CREATE),
        ("handover", PermissionAction.VIEW),
        ("handover", PermissionAction.CREATE),
        ("handover", PermissionAction.UPDATE),
        ("senior_approval", PermissionAction.APPROVE),
        ("senior_approval", PermissionAction.REJECT),
    ]
    perms = {}
    for res, act in perm_specs:
        perm, _ = Permission.objects.get_or_create(
            module_code="FR-NUR",
            resource_code=res,
            action=act,
            defaults={"description": f"FR-NUR {res}:{act}"},
        )
        perms[(res, act)] = perm

    matrix = {
        "R-01": (ScopeType.HOSPITAL, perm_specs),
        "R-02": (
            ScopeType.HOSPITAL,
            [
                ("assessment", PermissionAction.VIEW),
                ("care_plan", PermissionAction.VIEW),
                ("mar", PermissionAction.VIEW),
                ("intake_output", PermissionAction.VIEW),
                ("handover", PermissionAction.VIEW),
            ],
        ),
        "R-03": (
            ScopeType.DEPARTMENT,
            [
                ("assessment", PermissionAction.VIEW),
                ("care_plan", PermissionAction.VIEW),
                ("care_plan", PermissionAction.CREATE),
                ("care_plan", PermissionAction.UPDATE),
                ("mar", PermissionAction.VIEW),
                ("mar", PermissionAction.CREATE),
                ("mar", PermissionAction.ADMINISTER),
                ("intake_output", PermissionAction.VIEW),
                ("intake_output", PermissionAction.CREATE),
                ("handover", PermissionAction.VIEW),
                ("senior_approval", PermissionAction.APPROVE),
                ("senior_approval", PermissionAction.REJECT),
            ],
        ),
        "R-04": (
            ScopeType.DEPARTMENT,
            [
                ("worklist", PermissionAction.VIEW),
                ("assessment", PermissionAction.VIEW),
                ("assessment", PermissionAction.CREATE),
                ("assessment", PermissionAction.UPDATE),
                ("care_plan", PermissionAction.VIEW),
                ("care_plan", PermissionAction.CREATE),
                ("care_plan", PermissionAction.UPDATE),
                ("mar", PermissionAction.VIEW),
                ("mar", PermissionAction.CREATE),
                ("mar", PermissionAction.ADMINISTER),
                ("intake_output", PermissionAction.VIEW),
                ("intake_output", PermissionAction.CREATE),
                ("handover", PermissionAction.VIEW),
                ("handover", PermissionAction.CREATE),
                ("handover", PermissionAction.UPDATE),
            ],
        ),
    }
    for role_code, (scope, items) in matrix.items():
        role, _ = Role.objects.get_or_create(
            code=role_code,
            defaults={"name": role_code, "is_system_role": True, "is_active": True},
        )
        for item in items:
            RolePermission.objects.get_or_create(
                role=role,
                permission=perms[item],
                defaults={"scope_type": scope},
            )


def _seed_nursing_sequences():
    for doc_type, prefix in (
        ("NURSING_ASSESSMENT", "NUR"),
        ("NURSING_CARE_PLAN", "NURCP"),
        ("NURSING_MAR", "MAR"),
        ("NURSING_IO", "NURIO"),
        ("NURSING_SHIFT_HANDOVER", "NURSH"),
        ("NURSING_SENIOR_APPROVAL", "NURSA"),
    ):
        DocumentNumberSequence.objects.get_or_create(
            document_type=doc_type,
            financial_year="2026-27",
            defaults={"prefix": prefix, "current_value": 1000, "padding_length": 6},
        )


def _setup_inpatient_nursing_env():
    fx = seed_appointment_fixtures()
    _grant_inpatient_nursing_permissions()
    _seed_nursing_sequences()
    now = timezone.now()
    hospital = fx["hospital"]
    fixture_admin = fx["rec_grant"].approved_by

    nur_ws, _ = Workspace.objects.get_or_create(
        slug="nursing",
        defaults={
            "portal_index": 6,
            "name": "Nursing",
            "audience": "Nurses",
            "accent_hex": "#2563EB",
            "requires_grant": True,
            "is_enabled": True,
        },
    )
    ipd_ws, _ = Workspace.objects.get_or_create(
        slug="ipd",
        defaults={
            "portal_index": 7,
            "name": "IPD",
            "audience": "Doctors & nurses",
            "accent_hex": "#2563EB",
            "requires_grant": True,
            "is_enabled": True,
        },
    )
    admin_ws, _ = Workspace.objects.get_or_create(
        slug="administration",
        defaults={
            "portal_index": 1,
            "name": "Administration",
            "audience": "Admins",
            "accent_hex": "#102D43",
            "requires_grant": True,
            "is_enabled": True,
        },
    )

    r01 = Role.objects.get(code="R-01")
    r04 = Role.objects.get(code="R-04")

    def _mk_user(username: str, role_obj: Role, dept, ws: Workspace):
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                "first_name": "Nurse",
                "last_name": username,
                "identity_type": IdentityType.STAFF,
                "account_state": AccountState.ACTIVE,
                "is_active": True,
            },
        )
        ur, _ = UserRole.objects.get_or_create(
            user=user,
            role=role_obj,
            department=dept,
            is_active=True,
            defaults={"valid_from": now, "assigned_by": fixture_admin},
        )
        grant, _ = WorkspaceGrant.objects.get_or_create(
            user_role=ur,
            workspace=ws,
            revoked_at__isnull=True,
            defaults={"valid_from": now, "approved_by": fixture_admin},
        )
        return user, grant

    admin_user, admin_grant = _mk_user("nur.admin", r01, None, admin_ws)
    nurse_1, nurse_1_grant = _mk_user("nur.ward1", r04, fx["opd_dept"], nur_ws)
    nurse_2, nurse_2_grant = _mk_user("nur.ward2", r04, fx["opd_dept"], nur_ws)
    nurse_card, nurse_card_grant = _mk_user("nur.card", r04, fx["cardio_dept"], nur_ws)

    doc1_nur_grant, _ = WorkspaceGrant.objects.get_or_create(
        user_role=fx["doc1_grant"].user_role,
        workspace=nur_ws,
        revoked_at__isnull=True,
        defaults={"valid_from": now, "approved_by": fixture_admin},
    )
    doc2_nur_grant, _ = WorkspaceGrant.objects.get_or_create(
        user_role=fx["doc2_grant"].user_role,
        workspace=nur_ws,
        revoked_at__isnull=True,
        defaults={"valid_from": now, "approved_by": fixture_admin},
    )

    ward = Ward.objects.create(
        hospital=hospital,
        department=fx["opd_dept"],
        code="NUR-W-01",
        name="Medical Ward & ICU",
        ward_type=WardType.GENERAL,
        floor_label="2F",
        gender_policy=WardGenderPolicy.ANY,
        created_by=admin_user,
    )
    room = Room.objects.create(
        hospital=hospital,
        ward=ward,
        room_number="201",
        room_type=RoomType.GENERAL_BAY,
        floor_label="2F",
        bed_capacity=4,
        created_by=admin_user,
    )
    bed = Bed.objects.create(
        hospital=hospital,
        ward=ward,
        room=room,
        bed_code="NUR-BED-01",
        bed_label="Ward Bed 01",
        bed_type=BedType.STANDARD,
        status=BedStatus.AVAILABLE,
        is_clean=True,
        created_by=admin_user,
    )

    enc = Encounter.objects.create(
        encounter_number=f"ENC-NUR-{uuid.uuid4().hex[:6].upper()}",
        patient=fx["patient_1"],
        department=fx["opd_dept"],
        doctor=fx["doc_profile_1"],
        consultation_service=fx["svc_gen"],
        consultation_service_code=fx["svc_gen"].service_code,
        consultation_service_name=fx["svc_gen"].name,
        consultation_service_snapshot_status=ConsultationServiceSnapshotStatus.CAPTURED,
        consultation_service_snapshot_at=now,
        status=EncounterStatus.IN_PROGRESS,
        started_at=now,
        created_by=fx["doc_user_1"],
    )
    admission = Admission.objects.create(
        admission_number=f"IPD-NUR-{uuid.uuid4().hex[:6].upper()}",
        hospital=hospital,
        patient=fx["patient_1"],
        encounter=enc,
        admission_source=AdmissionSource.DIRECT_INPATIENT,
        admission_category=AdmissionCategory.ICU,
        department=fx["opd_dept"],
        admitting_doctor=fx["doc_profile_1"],
        attending_doctor=fx["doc_profile_1"],
        bed_exception_approved=True,
        bed_exception_reason="ICU stabilization holding bed pending transfer",
        bed_exception_approved_by=fx["doc_user_1"],
        provisional_diagnosis="Acute febrile illness",
        status=AdmissionStatus.ADMITTED,
        created_by=fx["doc_user_1"],
    )

    med_amox, _ = Medicine.objects.get_or_create(
        medicine_code="MED-AMOX-500",
        defaults={
            "generic_name": "Amoxicillin",
            "brand_name": "AmoxDemo 500",
            "strength": "500 mg",
            "dosage_form": MedicineDosageForm.CAPSULE,
            "applicable_routes": ["oral", "iv"],
            "default_route": "oral",
            "is_active": True,
            "created_by": admin_user,
            "updated_by": admin_user,
        },
    )
    med_heparin, _ = Medicine.objects.get_or_create(
        medicine_code="MED-HEP-5000",
        defaults={
            "generic_name": "Heparin",
            "brand_name": "HeparinDemo",
            "strength": "5000 IU",
            "dosage_form": MedicineDosageForm.INJECTION,
            "applicable_routes": ["iv", "subcutaneous"],
            "default_route": "subcutaneous",
            "is_active": True,
            "created_by": admin_user,
            "updated_by": admin_user,
        },
    )

    # Create draft prescription -> items -> finalize (per FR-RX immutability rule)
    rx = Prescription.objects.create(
        prescription_number=f"RX-NUR-{uuid.uuid4().hex[:6].upper()}",
        encounter=enc,
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        prescribed_by=fx["doc_user_1"],
        prescriber_name_snapshot=fx["doc_profile_1"].display_name,
        department_name_snapshot=fx["opd_dept"].name,
        status=PrescriptionStatus.DRAFT,
    )
    rx_item_amox = PrescriptionItem.objects.create(
        prescription=rx,
        line_number=1,
        medicine=med_amox,
        medicine_code_snapshot=med_amox.medicine_code,
        medicine_name_snapshot=f"{med_amox.generic_name} {med_amox.strength}",
        generic_name_snapshot=med_amox.generic_name,
        brand_name_snapshot=med_amox.brand_name,
        strength_snapshot=med_amox.strength,
        dosage_form_snapshot=med_amox.dosage_form,
        dose=Decimal("500.000"),
        dose_unit="mg",
        route="oral",
        frequency="TID",
        duration=5,
    )
    rx_item_heparin = PrescriptionItem.objects.create(
        prescription=rx,
        line_number=2,
        medicine=med_heparin,
        medicine_code_snapshot=med_heparin.medicine_code,
        medicine_name_snapshot=f"{med_heparin.generic_name} {med_heparin.strength}",
        generic_name_snapshot=med_heparin.generic_name,
        brand_name_snapshot=med_heparin.brand_name,
        strength_snapshot=med_heparin.strength,
        dosage_form_snapshot=med_heparin.dosage_form,
        dose=Decimal("5000.000"),
        dose_unit="IU",
        route="subcutaneous",
        frequency="BD",
        duration=3,
    )
    rx.status = PrescriptionStatus.FINALIZED
    rx.finalized_by = fx["doc_user_1"]
    rx.finalized_at = now
    rx.save()

    draft_rx = Prescription.objects.create(
        prescription_number=f"RX-DRF-{uuid.uuid4().hex[:6].upper()}",
        encounter=enc,
        patient=fx["patient_1"],
        doctor=fx["doc_profile_1"],
        department=fx["opd_dept"],
        prescribed_by=fx["doc_user_1"],
        status=PrescriptionStatus.DRAFT,
    )
    draft_item = PrescriptionItem.objects.create(
        prescription=draft_rx,
        line_number=1,
        medicine=med_amox,
        medicine_code_snapshot=med_amox.medicine_code,
        medicine_name_snapshot=med_amox.generic_name,
        generic_name_snapshot=med_amox.generic_name,
        dosage_form_snapshot=med_amox.dosage_form,
        dose=Decimal("500.000"),
        dose_unit="mg",
        route="oral",
        frequency="OD",
        duration=1,
    )

    nurse1_client = APIClient()
    _attach_session(nurse1_client, nurse_1, nurse_1_grant)
    nurse2_client = APIClient()
    _attach_session(nurse2_client, nurse_2, nurse_2_grant)
    nurse_card_client = APIClient()
    _attach_session(nurse_card_client, nurse_card, nurse_card_grant)
    doc1_client = APIClient()
    _attach_session(doc1_client, fx["doc_user_1"], doc1_nur_grant)
    doc2_client = APIClient()
    _attach_session(doc2_client, fx["doc_user_2"], doc2_nur_grant)
    admin_client = APIClient()
    _attach_session(admin_client, admin_user, admin_grant)

    return {
        **fx,
        "nur_ws": nur_ws,
        "ipd_ws": ipd_ws,
        "admin_user": admin_user,
        "nurse_1": nurse_1,
        "nurse_2": nurse_2,
        "nurse_card": nurse_card,
        "nurse1_client": nurse1_client,
        "nurse2_client": nurse2_client,
        "nurse_card_client": nurse_card_client,
        "doc1_client": doc1_client,
        "doc2_client": doc2_client,
        "admin_client": admin_client,
        "ward": ward,
        "bed": bed,
        "enc": enc,
        "admission": admission,
        "rx": rx,
        "rx_item_amox": rx_item_amox,
        "rx_item_heparin": rx_item_heparin,
        "draft_rx": draft_rx,
        "draft_item": draft_item,
    }


@pytest.mark.django_db
def test_inpatient_nursing_models_non_deletable_and_db_constraints():
    env = _setup_inpatient_nursing_env()
    adm = env["admission"]
    now = timezone.now()

    cp = NursingCarePlan.objects.create(
        plan_number="NURCP-2026-000001",
        admission=adm,
        patient=env["patient_1"],
        encounter=env["enc"],
        department=env["opd_dept"],
        care_setting=CareSetting.ICU,
        problem_statement="Hyperthermia",
        nursing_diagnosis="Ineffective thermoregulation",
        goal_description="Afebrile < 37.5 C within 24h",
        interventions="Tepid sponging & antipyretics per Rx",
        created_by=env["nurse_1"],
    )
    task = NursingCareTask.objects.create(
        care_plan=cp,
        admission=adm,
        title="4-hourly vitals & SpO2 check",
        created_by=env["nurse_1"],
    )
    mar = MedicationAdministrationRecord.objects.create(
        mar_number="MAR-2026-000001",
        admission=adm,
        patient=env["patient_1"],
        encounter=env["enc"],
        department=env["opd_dept"],
        prescription=env["rx"],
        prescription_item=env["rx_item_amox"],
        dose_slot_key="2026-12-11:08:00",
        scheduled_for=now,
        administration_status=MarAdministrationStatus.ADMINISTERED,
        allergy_checked=True,
        administered_by=env["nurse_1"],
        administered_at=now,
        recorded_by=env["nurse_1"],
    )

    # Duplicate administered dose on same prescription_item + slot blocked by DB unique constraint
    with pytest.raises(IntegrityError), transaction.atomic():
        MedicationAdministrationRecord.objects.create(
            mar_number="MAR-2026-000002",
            admission=adm,
            patient=env["patient_1"],
            encounter=env["enc"],
            department=env["opd_dept"],
            prescription=env["rx"],
            prescription_item=env["rx_item_amox"],
            dose_slot_key="2026-12-11:08:00",
            scheduled_for=now + timedelta(minutes=5),
            administration_status=MarAdministrationStatus.ADMINISTERED,
            allergy_checked=True,
            administered_by=env["nurse_2"],
            administered_at=now,
            recorded_by=env["nurse_2"],
        )

    # Missed dose without exception_reason violates ck_nur_mar_exception_reason
    with pytest.raises(IntegrityError), transaction.atomic():
        MedicationAdministrationRecord.objects.create(
            mar_number="MAR-2026-000003",
            admission=adm,
            patient=env["patient_1"],
            encounter=env["enc"],
            department=env["opd_dept"],
            prescription=env["rx"],
            prescription_item=env["rx_item_amox"],
            dose_slot_key="2026-12-11:16:00",
            scheduled_for=now,
            administration_status=MarAdministrationStatus.MISSED,
            exception_reason="",
            recorded_by=env["nurse_1"],
        )

    io = IntakeOutputRecord.objects.create(
        record_number="NURIO-2026-000001",
        admission=adm,
        patient=env["patient_1"],
        encounter=env["enc"],
        department=env["opd_dept"],
        entry_type=IoEntryType.INTAKE,
        category=IoCategory.IV_FLUID,
        volume_ml=Decimal("500.00"),
        recorded_by=env["nurse_1"],
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        IntakeOutputRecord.objects.create(
            record_number="NURIO-2026-000002",
            admission=adm,
            patient=env["patient_1"],
            encounter=env["enc"],
            department=env["opd_dept"],
            entry_type=IoEntryType.OUTPUT,
            category=IoCategory.URINE,
            volume_ml=Decimal("0.00"),
            recorded_by=env["nurse_1"],
        )

    sh = ShiftHandover.objects.create(
        handover_number="NURSH-2026-000001",
        department=env["opd_dept"],
        admission=adm,
        shift_code=ShiftCode.MORNING,
        shift_date=timezone.localdate(),
        outgoing_nurse=env["nurse_1"],
        summary_notes="Patient stable; monitor afternoon fever spike",
    )

    sa = SeniorNursingApproval.objects.create(
        approval_number="NURSA-2026-000001",
        department=env["opd_dept"],
        admission=adm,
        patient=env["patient_1"],
        request_type=SeniorApprovalRequestType.CLINICAL_ESCALATION,
        target_resource_type="nursing_care_plan",
        target_resource_id=cp.id,
        clinical_justification="Escalating persistent hypoxia",
        requested_by=env["nurse_1"],
    )
    # Self-approval blocked by DB ck_nur_sa_no_self_approval
    with pytest.raises(IntegrityError), transaction.atomic():
        SeniorNursingApproval.objects.create(
            approval_number="NURSA-2026-000002",
            department=env["opd_dept"],
            admission=adm,
            patient=env["patient_1"],
            request_type=SeniorApprovalRequestType.CLINICAL_ESCALATION,
            target_resource_type="nursing_care_plan",
            target_resource_id=cp.id,
            clinical_justification="Self decision check",
            status=SeniorApprovalStatus.APPROVED,
            requested_by=env["nurse_1"],
            reviewed_by=env["nurse_1"],
            reviewed_at=now,
        )

    for obj in (cp, task, mar, io, sh, sa):
        with pytest.raises(PermissionError):
            obj.delete()


@pytest.mark.django_db
def test_inpatient_assessments_care_plans_tasks_and_department_isolation():
    env = _setup_inpatient_nursing_env()
    n1 = env["nurse1_client"]

    # Record ICU vitals keeping unmeasured pain_score=None (not coerced to zero) + escalation
    assmt_res = n1.post(
        "/api/v1/nursing/inpatient/assessments/",
        data={
            "admission_id": str(env["admission"].id),
            "care_context": CareSetting.ICU,
            "assessment_type": AssessmentType.ICU_MONITORING,
            "temperature_c": "38.90",
            "pulse_bpm": 112,
            "spo2_percent": "93.00",
            "observations": "Requires 2L O2 nasal cannula",
            "escalation_flag": True,
            "escalation_note": "SpO2 dropped to 93%, escalating to senior nurse & ICU doctor",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"ipd-assmt-{uuid.uuid4().hex}",
    )
    assert assmt_res.status_code == 201
    assert assmt_res.json()["data"]["pain_score"] is None
    assert SeniorNursingApproval.objects.filter(
        admission=env["admission"],
        request_type=SeniorApprovalRequestType.CLINICAL_ESCALATION,
        status=SeniorApprovalStatus.PENDING,
    ).exists()

    # Cross-department nurse (Cardiology) blocked from OPD-GEN admission
    xdept = env["nurse_card_client"].get(
        f"/api/v1/nursing/inpatient/assessments/?admission_id={env['admission'].id}"
    )
    assert xdept.status_code == 403
    assert AuditEvent.objects.filter(
        module_code="FR-NUR", action="auth.permission_denied"
    ).exists()

    # Create Care Plan with tasks and advance task to completed
    cp_res = n1.post(
        "/api/v1/nursing/care-plans/",
        data={
            "admission_id": str(env["admission"].id),
            "care_setting": CareSetting.ICU,
            "problem_statement": "Hypoxemia & pyrexia",
            "nursing_diagnosis": "Impaired gas exchange",
            "goal_description": "Maintain SpO2 >= 95% on room air",
            "interventions": "Hourly SpO2 + O2 titration + position change",
            "tasks": [
                {
                    "title": "Reassess SpO2 after 1 hour O2 therapy",
                    "frequency_label": "q1h",
                }
            ],
        },
        format="json",
    )
    assert cp_res.status_code == 201
    cp_data = cp_res.json()["data"]
    assert cp_data["status"] == CarePlanStatus.ACTIVE
    task_id = cp_data["tasks"][0]["id"]

    t_upd = n1.patch(
        f"/api/v1/nursing/care-tasks/{task_id}/",
        data={"status": CareTaskStatus.COMPLETED, "outcome_note": "SpO2 improved to 97%"},
        format="json",
    )
    assert t_upd.status_code == 200
    assert t_upd.json()["data"]["status"] == CareTaskStatus.COMPLETED


@pytest.mark.django_db
def test_mar_prescription_validity_allergy_safety_high_alert_and_escalation(
    monkeypatch, django_capture_on_commit_callbacks
):
    env = _setup_inpatient_nursing_env()
    n1 = env["nurse1_client"]
    n2 = env["nurse2_client"]
    doc1 = env["doc1_client"]
    now = timezone.now()

    layer = Mock()
    layer.group_send = AsyncMock()
    monkeypatch.setattr("apps.common.realtime.get_channel_layer", lambda: layer)

    # Draft prescription rejected 409 PRESCRIPTION_NOT_FINALIZED
    bad_rx = n1.post(
        "/api/v1/nursing/mar/",
        data={
            "admission_id": str(env["admission"].id),
            "prescription_id": str(env["draft_rx"].id),
            "prescription_item_id": str(env["draft_item"].id),
            "dose_slot_key": "2026-12-11:09:00",
            "scheduled_for": now.isoformat(),
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"brx-{uuid.uuid4().hex}",
    )
    assert bad_rx.status_code == 409
    assert bad_rx.json()["error"]["code"] == "PRESCRIPTION_NOT_FINALIZED"

    # Schedule Amoxicillin from finalized Rx
    mar_res = n1.post(
        "/api/v1/nursing/mar/",
        data={
            "admission_id": str(env["admission"].id),
            "prescription_id": str(env["rx"].id),
            "prescription_item_id": str(env["rx_item_amox"].id),
            "dose_slot_key": "2026-12-11:08:00",
            "scheduled_for": now.isoformat(),
            "care_setting": CareSetting.WARD,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"mar1-{uuid.uuid4().hex}",
    )
    assert mar_res.status_code == 201
    mar_id = mar_res.json()["data"]["id"]

    # Record active Amoxicillin allergy -> administration MUST fail closed 409 ALLERGY_CONFLICT
    PatientAllergy.objects.create(
        patient=env["patient_1"],
        encounter=env["enc"],
        substance="Amoxicillin",
        reaction="Urticaria",
        severity="high",
        status=AllergyStatus.ACTIVE,
        recorded_by=env["doc_user_1"],
    )
    blocked = n1.post(
        f"/api/v1/nursing/mar/{mar_id}/administer/",
        data={"allergy_checked": True, "batch_number": "AMX-09"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"alg-blk-{uuid.uuid4().hex}",
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "ALLERGY_CONFLICT"

    # Nurse requests allergy override approval
    sa_res = n1.post(
        "/api/v1/nursing/senior-approvals/",
        data={
            "admission_id": str(env["admission"].id),
            "patient_id": str(env["patient_1"].id),
            "request_type": SeniorApprovalRequestType.ALLERGY_OVERRIDE,
            "target_resource_type": "mar_entry",
            "target_resource_id": mar_id,
            "clinical_justification": "Desensitization protocol cleared with clinician",
            "escalation_level": EscalationLevel.CRITICAL,
        },
        format="json",
    )
    assert sa_res.status_code == 201
    sa_id = sa_res.json()["data"]["id"]

    # Standard R-04 nurse (nurse_2) lacks senior_approval:approve -> 403
    assert (
        n2.post(
            f"/api/v1/nursing/senior-approvals/{sa_id}/decide/",
            data={"decision": "approve", "review_decision_note": "Unauthorized nurse"},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"sad-unauth-{uuid.uuid4().hex}",
        ).status_code
        == 403
    )

    # Requester self-approval blocked even if given permission -> test with doc1 requesting & trying to self-approve!
    sa_self = doc1.post(
        "/api/v1/nursing/senior-approvals/",
        data={
            "admission_id": str(env["admission"].id),
            "patient_id": str(env["patient_1"].id),
            "request_type": SeniorApprovalRequestType.CLINICAL_ESCALATION,
            "target_resource_type": "mar_entry",
            "target_resource_id": mar_id,
            "clinical_justification": "Self approval guard check",
        },
        format="json",
    )
    assert sa_self.status_code == 201
    assert (
        doc1.post(
            f"/api/v1/nursing/senior-approvals/{sa_self.json()['data']['id']}/decide/",
            data={"decision": "approve", "review_decision_note": "Self approve attempt"},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"self-{uuid.uuid4().hex}",
        ).status_code
        == 403
    )

    # Authorized clinician/senior approver (doc1 != nurse_1) approves allergy override
    dec = doc1.post(
        f"/api/v1/nursing/senior-approvals/{sa_id}/decide/",
        data={"decision": "approve", "review_decision_note": "Approved under close SpO2 monitoring"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"dec-{uuid.uuid4().hex}",
    )
    assert dec.status_code == 200
    assert dec.json()["data"]["status"] == SeniorApprovalStatus.APPROVED

    # Now nurse_1 administers safely + realtime event has event_id and zero PHI
    with django_capture_on_commit_callbacks(execute=True):
        adm_dose = n1.post(
            f"/api/v1/nursing/mar/{mar_id}/administer/",
            data={"allergy_checked": True, "batch_number": "AMX-09"},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"ok-adm-{uuid.uuid4().hex}",
        )
    assert adm_dose.status_code == 200
    assert adm_dose.json()["data"]["administration_status"] == MarAdministrationStatus.ADMINISTERED

    mar_events = [
        call.args[1]["payload"]
        for call in layer.group_send.await_args_list
        if call.args[1].get("payload", {}).get("resource_type") == "mar_entry"
    ]
    assert mar_events
    for ev in mar_events:
        assert ev["event_id"]
        assert "patient_id" not in ev
        assert env["patient_1"].uhid not in str(ev)

    # Refused second dose slot triggers missed-dose senior escalation + notification
    mar2 = n1.post(
        "/api/v1/nursing/mar/",
        data={
            "admission_id": str(env["admission"].id),
            "prescription_id": str(env["rx"].id),
            "prescription_item_id": str(env["rx_item_amox"].id),
            "dose_slot_key": "2026-12-11:16:00",
            "scheduled_for": (now + timedelta(hours=8)).isoformat(),
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"mar2-{uuid.uuid4().hex}",
    )
    assert mar2.status_code == 201
    exc_res = n1.post(
        f"/api/v1/nursing/mar/{mar2.json()['data']['id']}/exception/",
        data={
            "administration_status": MarAdministrationStatus.REFUSED,
            "exception_reason": "Patient refused oral dose due to nausea",
            "escalation_required": True,
            "escalation_note": "Notify attending doctor for IV switch",
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"exc-{uuid.uuid4().hex}",
    )
    assert exc_res.status_code == 200
    assert Notification.objects.filter(event_type="nur.mar_exception").exists()

    # High-alert configured drug blocks without senior verification
    SystemConfiguration.objects.create(
        config_key="nursing.high_alert_medicines",
        config_value={"medicine_codes": ["MED-HEP-5000"], "generic_names": ["heparin"]},
        effective_from=now - timedelta(hours=1),
        is_active=True,
    )
    mar_hep = n1.post(
        "/api/v1/nursing/mar/",
        data={
            "admission_id": str(env["admission"].id),
            "prescription_id": str(env["rx"].id),
            "prescription_item_id": str(env["rx_item_heparin"].id),
            "dose_slot_key": "2026-12-11:10:00",
            "scheduled_for": now.isoformat(),
            "care_setting": CareSetting.ICU,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"hep-{uuid.uuid4().hex}",
    )
    assert mar_hep.status_code == 201
    ha_blk = n1.post(
        f"/api/v1/nursing/mar/{mar_hep.json()['data']['id']}/administer/",
        data={"allergy_checked": True},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"hablk-{uuid.uuid4().hex}",
    )
    assert ha_blk.status_code == 409
    assert ha_blk.json()["error"]["code"] == "SENIOR_APPROVAL_REQUIRED"


@pytest.mark.django_db(transaction=True)
def test_concurrent_mar_administration_prevents_double_dosing():
    env = _setup_inpatient_nursing_env()
    now = timezone.now()
    mar = MedicationAdministrationRecord.objects.create(
        mar_number=f"MAR-CC-{uuid.uuid4().hex[:6]}",
        admission=env["admission"],
        patient=env["patient_1"],
        encounter=env["enc"],
        department=env["opd_dept"],
        prescription=env["rx"],
        prescription_item=env["rx_item_amox"],
        dose_slot_key="2026-12-11:12:00",
        scheduled_for=now,
        administration_status=MarAdministrationStatus.SCHEDULED,
        recorded_by=env["nurse_1"],
    )

    def _administer_attempt(idx: int):
        try:
            client = APIClient()
            grant = WorkspaceGrant.objects.filter(
                user_role__user=env["nurse_1"],
                workspace=env["nur_ws"],
                revoked_at__isnull=True,
            ).first()
            _attach_session(client, env["nurse_1"], grant)
            res = client.post(
                f"/api/v1/nursing/mar/{mar.id}/administer/",
                data={"allergy_checked": True, "batch_number": f"B-{idx}"},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"cc-mar-{idx}-{uuid.uuid4().hex}",
            )
            return res.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(_administer_attempt, range(4)))

    assert statuses.count(200) == 1
    assert statuses.count(409) == 3
    mar.refresh_from_db()
    assert mar.administration_status == MarAdministrationStatus.ADMINISTERED


@pytest.mark.django_db
def test_intake_output_balance_shift_handover_and_contracts():
    env = _setup_inpatient_nursing_env()
    n1 = env["nurse1_client"]
    n2 = env["nurse2_client"]
    doc1 = env["doc1_client"]

    # Create a pending nursing task for handover continuity snapshot
    n1.post(
        "/api/v1/nursing/care-plans/",
        data={
            "admission_id": str(env["admission"].id),
            "care_setting": CareSetting.WARD,
            "problem_statement": "Fluid deficit",
            "nursing_diagnosis": "Risk for electrolyte imbalance",
            "goal_description": "Maintain positive balance",
            "interventions": "Monitor strict I/O",
            "tasks": [{"title": "Measure evening urine output"}],
        },
        format="json",
    )

    # Record intake & output entries
    for payload in (
        {
            "admission_id": str(env["admission"].id),
            "entry_type": IoEntryType.INTAKE,
            "category": IoCategory.IV_FLUID,
            "volume_ml": "1000.00",
        },
        {
            "admission_id": str(env["admission"].id),
            "entry_type": IoEntryType.INTAKE,
            "category": IoCategory.ORAL,
            "volume_ml": "250.00",
        },
        {
            "admission_id": str(env["admission"].id),
            "entry_type": IoEntryType.OUTPUT,
            "category": IoCategory.URINE,
            "volume_ml": "650.00",
        },
    ):
        assert n1.post("/api/v1/nursing/intake-output/", data=payload, format="json").status_code == 201

    io_bal = n1.get(f"/api/v1/nursing/intake-output/?admission_id={env['admission'].id}")
    assert io_bal.status_code == 200
    assert io_bal.json()["data"]["total_intake_ml"] == "1250.00"
    assert io_bal.json()["data"]["total_output_ml"] == "650.00"
    assert io_bal.json()["data"]["net_balance_ml"] == "600.00"

    # Submit shift handover requesting senior signoff
    sh_res = n1.post(
        "/api/v1/nursing/handovers/",
        data={
            "admission_id": str(env["admission"].id),
            "care_setting": CareSetting.WARD,
            "shift_code": ShiftCode.MORNING,
            "shift_date": timezone.localdate().isoformat(),
            "hr_shift_reference": "HR-SHIFT-20261211-M",
            "summary_notes": "Net fluid balance +600 mL; pending evening urine check",
            "require_senior_signoff": True,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"sh-{uuid.uuid4().hex}",
    )
    assert sh_res.status_code == 201
    sh_data = sh_res.json()["data"]
    assert len(sh_data["pending_tasks_snapshot"]) >= 1

    # Outgoing nurse cannot acknowledge own handover
    assert (
        n1.post(
            f"/api/v1/nursing/handovers/{sh_data['id']}/acknowledge/",
            data={},
            format="json",
        ).status_code
        == 409
    )

    # Incoming nurse_2 acknowledges handover
    ack = n2.post(
        f"/api/v1/nursing/handovers/{sh_data['id']}/acknowledge/",
        data={"acknowledgement_note": "Assumed care for evening shift"},
        format="json",
    )
    assert ack.status_code == 200
    assert ack.json()["data"]["status"] == ShiftHandoverStatus.ACKNOWLEDGED

    # Senior clinician approves handover via SeniorNursingApproval
    sa_sh = SeniorNursingApproval.objects.get(
        target_resource_type="shift_handover",
        target_resource_id=sh_data["id"],
    )
    dec = doc1.post(
        f"/api/v1/nursing/senior-approvals/{sa_sh.id}/decide/",
        data={"decision": "approve", "review_decision_note": "Continuity verified"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"sh-sa-{uuid.uuid4().hex}",
    )
    assert dec.status_code == 200
    sh_obj = ShiftHandover.objects.get(id=sh_data["id"])
    assert sh_obj.status == ShiftHandoverStatus.SENIOR_APPROVED

    # Re-deciding closed approval fails 409
    assert (
        doc1.post(
            f"/api/v1/nursing/senior-approvals/{sa_sh.id}/decide/",
            data={"decision": "reject", "review_decision_note": "Replay reject"},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"sh-sa2-{uuid.uuid4().hex}",
        ).status_code
        == 409
    )

    # Typed IPD/ICU contract summary reflects live balance & pending tasks
    summary = get_admission_nursing_summary(admission_id=env["admission"].id)
    assert summary["fluid_balance"]["net_balance_ml"] == "600.00"
    assert summary["pending_nursing_tasks"] >= 1


@pytest.mark.django_db
def test_seed_demo_provisions_inpatient_nursing_idempotently(settings):
    settings.DEBUG = True
    call_command("seed_demo")
    assert Permission.objects.filter(module_code="FR-NUR").count() == 17
    for seq_type in (
        "NURSING_CARE_PLAN",
        "NURSING_MAR",
        "NURSING_IO",
        "NURSING_SHIFT_HANDOVER",
        "NURSING_SENIOR_APPROVAL",
    ):
        assert DocumentNumberSequence.objects.filter(document_type=seq_type).exists()
    call_command("seed_demo")
    assert Permission.objects.filter(module_code="FR-NUR").count() == 17
