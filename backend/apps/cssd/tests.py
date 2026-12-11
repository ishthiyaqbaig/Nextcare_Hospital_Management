from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import Department, HospitalProfile
from apps.audit.models import AuditEvent
from apps.hr.models import Designation, DesignationCategory, Employee, EmploymentType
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

from .models import (
    AssemblyStatus,
    CycleStatus,
    DecontaminationStatus,
    EquipmentStatus,
    IndicatorResult,
    PackagingType,
    SterilizationBatch,
    SterilizationMethod,
)


def _create_cssd_context():
    hospital = HospitalProfile.objects.create(
        hospital_code="LKSH-CSSD-TEST",
        hospital_name="Test Hospital",
        currency_code="INR",
        timezone_name="Asia/Kolkata",
    )
    dept_ot = Department.objects.create(
        hospital=hospital, code="OT-1", name="Operation Theatre", is_clinical=True
    )
    desig = Designation.objects.create(
        code="CSSD-TECH", name="CSSD Technician", category=DesignationCategory.ALLIED_HEALTH
    )
    emp_type = EmploymentType.objects.create(code="FT-CSSD", name="Full-Time")

    fac_ws = Workspace.objects.create(
        slug="facilities",
        portal_index=19,
        name="Facilities",
        audience="staff",
        accent_hex="#526879",
        requires_grant=True,
    )
    rec_ws = Workspace.objects.create(
        slug="reception",
        portal_index=2,
        name="Reception",
        audience="staff",
        accent_hex="#087f80",
        requires_grant=True,
    )

    cssd_role = Role.objects.create(code="R-91-CSSD", name="CSSD Supervisor")
    tech_role = Role.objects.create(code="R-92-CSSD-OP", name="CSSD Operator")
    rec_role = Role.objects.create(code="R-05", name="Receptionist", is_system_role=True)

    full_perms = [
        ("FR-CSSD", "dashboard", PermissionAction.VIEW),
        ("FR-CSSD", "master_data", PermissionAction.VIEW),
        ("FR-CSSD", "master_data", PermissionAction.CONFIGURE),
        ("FR-CSSD", "receipt", PermissionAction.VIEW),
        ("FR-CSSD", "receipt", PermissionAction.CREATE),
        ("FR-CSSD", "decontamination", PermissionAction.VIEW),
        ("FR-CSSD", "decontamination", PermissionAction.UPDATE),
        ("FR-CSSD", "packaging", PermissionAction.VIEW),
        ("FR-CSSD", "packaging", PermissionAction.CREATE),
        ("FR-CSSD", "sterilization", PermissionAction.VIEW),
        ("FR-CSSD", "sterilization", PermissionAction.CREATE),
        ("FR-CSSD", "sterilization", PermissionAction.UPDATE),
        ("FR-CSSD", "sterilization", PermissionAction.RELEASE),
        ("FR-CSSD", "distribution", PermissionAction.VIEW),
        ("FR-CSSD", "distribution", PermissionAction.CREATE),
        ("FR-CSSD", "recall", PermissionAction.VIEW),
        ("FR-CSSD", "recall", PermissionAction.APPROVE),
        ("FR-CSSD", "traceability", PermissionAction.VIEW),
    ]
    for mod, res, act in full_perms:
        p, _ = Permission.objects.get_or_create(
            module_code=mod, resource_code=res, action=act
        )
        RolePermission.objects.get_or_create(
            role=cssd_role, permission=p, scope_type=ScopeType.HOSPITAL
        )

    # Operator role cannot release batches
    for mod, res, act in [
        ("FR-CSSD", "dashboard", PermissionAction.VIEW),
        ("FR-CSSD", "sterilization", PermissionAction.VIEW),
    ]:
        p, _ = Permission.objects.get_or_create(
            module_code=mod, resource_code=res, action=act
        )
        RolePermission.objects.get_or_create(
            role=tech_role, permission=p, scope_type=ScopeType.HOSPITAL
        )

    now = timezone.now()
    sup_user = User.objects.create_user(
        username="cssd.sup.test",
        password="NextCareDev!2026",
        first_name="Anil",
        last_name="CSSD",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    sup_ur = UserRole.objects.create(
        user=sup_user,
        role=cssd_role,
        department=dept_ot,
        valid_from=now,
        assigned_by=sup_user,
        is_active=True,
    )
    WorkspaceGrant.objects.create(
        user_role=sup_ur, workspace=fac_ws, valid_from=now, approved_by=sup_user
    )

    op_user = User.objects.create_user(
        username="cssd.op.test",
        password="NextCareDev!2026",
        first_name="Op",
        last_name="CSSD",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    op_ur = UserRole.objects.create(
        user=op_user,
        role=tech_role,
        department=dept_ot,
        valid_from=now,
        assigned_by=sup_user,
        is_active=True,
    )
    WorkspaceGrant.objects.create(
        user_role=op_ur, workspace=fac_ws, valid_from=now, approved_by=sup_user
    )

    rec_user = User.objects.create_user(
        username="cssd.rec.test",
        password="NextCareDev!2026",
        first_name="Rec",
        last_name="User",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    rec_ur = UserRole.objects.create(
        user=rec_user,
        role=rec_role,
        department=dept_ot,
        valid_from=now,
        assigned_by=sup_user,
        is_active=True,
    )
    WorkspaceGrant.objects.create(
        user_role=rec_ur, workspace=rec_ws, valid_from=now, approved_by=sup_user
    )

    emp = Employee.objects.create(
        employee_code="EMP-CSSD-001",
        first_name="Kiran",
        last_name="CSSD",
        phone="9876522222",
        department=dept_ot,
        designation=desig,
        employment_type=emp_type,
        joining_date=date(2026, 1, 1),
    )

    return {"dept_ot": dept_ot, "emp": emp}


def _login_client(username: str, workspace_slug: str) -> APIClient:
    client = APIClient()
    res = client.post(
        "/api/v1/auth/login/",
        {
            "username": username,
            "password": "NextCareDev!2026",
            "workspace_slug": workspace_slug,
        },
        format="json",
    )
    assert res.status_code == 200, res.content
    return client


@pytest.mark.django_db
def test_cssd_end_to_end_sterilization_release_distribution_and_recall():
    ctx = _create_cssd_context()
    sup_client = _login_client("cssd.sup.test", "facilities")
    op_client = _login_client("cssd.op.test", "facilities")
    rec_client = _login_client("cssd.rec.test", "reception")

    # Auth & workspace boundaries
    assert APIClient().get("/api/v1/cssd/overview/").status_code in (401, 403)
    assert rec_client.get("/api/v1/cssd/overview/").status_code == 403

    # Masters: Category, Instrument, Set, Equipment
    cat = sup_client.post(
        "/api/v1/cssd/categories/",
        {"code": "SURG", "name": "Surgical Instruments"},
        format="json",
    )
    assert cat.status_code == 201
    cat_id = cat.json()["data"]["id"]

    inst = sup_client.post(
        "/api/v1/cssd/instruments/",
        {"instrument_code": "INST-001", "name": "Mayo Scissors", "category": cat_id},
        format="json",
    )
    assert inst.status_code == 201
    inst_id = inst.json()["data"]["id"]

    iset = sup_client.post(
        "/api/v1/cssd/instrument-sets/",
        {
            "set_code": "SET-GEN-01",
            "name": "General Surgery Tray",
            "category": cat_id,
            "default_sterilization_method": SterilizationMethod.STEAM,
            "items": [{"instrument": inst_id, "required_quantity": 2, "is_mandatory": True}],
        },
        format="json",
    )
    assert iset.status_code == 201
    set_id = iset.json()["data"]["id"]

    eq = sup_client.post(
        "/api/v1/cssd/equipment/",
        {
            "equipment_code": "AUTOCLAVE-1",
            "name": "Steam Autoclave 1",
            "sterilization_method": SterilizationMethod.STEAM,
            "operational_status": EquipmentStatus.AVAILABLE,
        },
        format="json",
    )
    assert eq.status_code == 201
    eq_id = eq.json()["data"]["id"]

    # Dirty Receipt (idempotent on source_event_id)
    rec_payload = {
        "source_department": str(ctx["dept_ot"].id),
        "source_location": "OT-1",
        "source_event_id": "ot-case-7001",
        "received_at": timezone.now().isoformat(),
        "instrument_set": set_id,
        "expected_quantity": 1,
        "received_quantity": 1,
    }
    r1 = sup_client.post("/api/v1/cssd/receipts/", rec_payload, format="json")
    assert r1.status_code == 201
    r2 = sup_client.post("/api/v1/cssd/receipts/", rec_payload, format="json")
    assert r2.status_code == 200
    assert r2.json()["data"]["id"] == r1.json()["data"]["id"]

    decon_list = sup_client.get("/api/v1/cssd/decontamination/").json()["data"]
    decon_id = decon_list[0]["id"]

    # Attempting assembly before decon inspection passes fails
    bad_pkg = sup_client.post(
        "/api/v1/cssd/packages/",
        {
            "decontamination_order": decon_id,
            "instrument_set": set_id,
            "packaging_type": PackagingType.RIGID_CONTAINER,
            "packaged_at": timezone.now().isoformat(),
        },
        format="json",
    )
    assert bad_pkg.status_code == 400

    # Advance decontamination -> inspection passed
    for st in [
        DecontaminationStatus.IN_PROGRESS,
        DecontaminationStatus.COMPLETED,
        DecontaminationStatus.INSPECTION_PASSED,
    ]:
        adv = sup_client.post(
            f"/api/v1/cssd/decontamination/{decon_id}/advance/",
            {"status": st, "assigned_employee": str(ctx["emp"].id)},
            format="json",
        )
        assert adv.status_code == 200

    # Incomplete mandatory item without exception fails
    inc_pkg = sup_client.post(
        "/api/v1/cssd/packages/",
        {
            "decontamination_order": decon_id,
            "instrument_set": set_id,
            "packaging_type": PackagingType.RIGID_CONTAINER,
            "packaged_at": timezone.now().isoformat(),
            "verified_item_ids": [],
        },
        format="json",
    )
    assert inc_pkg.status_code == 400

    # Complete assembly & packaging
    ok_pkg = sup_client.post(
        "/api/v1/cssd/packages/",
        {
            "decontamination_order": decon_id,
            "instrument_set": set_id,
            "packaging_type": PackagingType.RIGID_CONTAINER,
            "packaged_at": timezone.now().isoformat(),
            "expiry_date": (timezone.localdate() + timedelta(days=30)).isoformat(),
            "verified_item_ids": [inst_id],
        },
        format="json",
    )
    assert ok_pkg.status_code == 201
    pkg_id = ok_pkg.json()["data"]["id"]

    # Create sterilization batch
    batch_resp = sup_client.post(
        "/api/v1/cssd/batches/",
        {
            "equipment": eq_id,
            "sterilization_method": SterilizationMethod.STEAM,
            "package_ids": [pkg_id],
            "operator": str(ctx["emp"].id),
        },
        format="json",
    )
    assert batch_resp.status_code == 201
    batch_id = batch_resp.json()["data"]["id"]

    # Distribution from unreleased batch blocked
    early_dist = sup_client.post(
        "/api/v1/cssd/distributions/",
        {
            "package": pkg_id,
            "batch": batch_id,
            "destination_department": str(ctx["dept_ot"].id),
            "issued_at": timezone.now().isoformat(),
        },
        format="json",
    )
    assert early_dist.status_code == 400

    # Run cycle & fail release without indicators
    sup_client.post(
        f"/api/v1/cssd/batches/{batch_id}/advance/",
        {"cycle_status": CycleStatus.RUNNING},
        format="json",
    )
    sup_client.post(
        f"/api/v1/cssd/batches/{batch_id}/advance/",
        {
            "cycle_status": CycleStatus.MONITORING_PENDING,
            "physical_params_ok": True,
            "chemical_indicator_result": IndicatorResult.PENDING,
        },
        format="json",
    )
    no_ind_rel = sup_client.post(
        f"/api/v1/cssd/batches/{batch_id}/release/",
        {"decision": CycleStatus.RELEASED},
        format="json",
    )
    assert no_ind_rel.status_code == 400

    # Record passing indicators
    sup_client.post(
        f"/api/v1/cssd/batches/{batch_id}/advance/",
        {
            "cycle_status": CycleStatus.PASSED,
            "physical_params_ok": True,
            "chemical_indicator_result": IndicatorResult.PASS,
            "biological_indicator_result": IndicatorResult.PASS,
        },
        format="json",
    )

    # Unauthorized operator cannot release batch
    unauth_rel = op_client.post(
        f"/api/v1/cssd/batches/{batch_id}/release/",
        {"decision": CycleStatus.RELEASED},
        format="json",
    )
    assert unauth_rel.status_code == 403

    # Supervisor releases batch -> package enters sterile storage
    ok_rel = sup_client.post(
        f"/api/v1/cssd/batches/{batch_id}/release/",
        {"decision": CycleStatus.RELEASED, "remarks": "All indicators passed"},
        format="json",
    )
    assert ok_rel.status_code == 200

    # Distribute sterile package
    dist_resp = sup_client.post(
        "/api/v1/cssd/distributions/",
        {
            "package": pkg_id,
            "batch": batch_id,
            "destination_department": str(ctx["dept_ot"].id),
            "destination_location": "OT-1 Suite",
            "issued_at": timezone.now().isoformat(),
        },
        format="json",
    )
    assert dist_resp.status_code == 201

    # Recall batch -> marks package RECALLED and identifies affected OT department
    recall_resp = sup_client.post(
        "/api/v1/cssd/recalls/",
        {"batch": batch_id, "reason": "Post-release biological indicator review"},
        format="json",
    )
    assert recall_resp.status_code == 201
    assert "Operation Theatre" in recall_resp.json()["data"]["affected_departments"]
    assert ok_pkg.json()["data"]["id"] == pkg_id
    from .models import SetAssemblyPackage
    assert SetAssemblyPackage.objects.get(id=pkg_id).assembly_status == AssemblyStatus.RECALLED

    # Hard delete batch blocked
    with pytest.raises(PermissionError):
        SterilizationBatch.objects.get(id=batch_id).delete()

    # Return + reprocessing, Traceability, CSV export, Overview, Audit
    ret_resp = sup_client.post(
        "/api/v1/cssd/returns/",
        {
            "package": pkg_id,
            "returning_department": str(ctx["dept_ot"].id),
            "reason": "Recalled package returned",
            "returned_at": timezone.now().isoformat(),
            "reprocessing_triggered": True,
        },
        format="json",
    )
    assert ret_resp.status_code == 201

    trace_resp = sup_client.get("/api/v1/cssd/traceability/?q=SET-GEN-01")
    assert trace_resp.status_code == 200
    assert len(trace_resp.json()["data"]) == 1

    csv_resp = sup_client.get("/api/v1/cssd/reports/export/")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp["Content-Type"]

    assert AuditEvent.objects.filter(module_code="FR-CSSD").exists()
