from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import Department, HospitalProfile
from apps.audit.models import AuditEvent
from apps.hr.models import (
    Designation,
    DesignationCategory,
    Employee,
    EmploymentType,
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

from .models import (
    Asset,
    AssetCategory,
    AssetDisposalRecord,
    AssetStatus,
    CalibrationResult,
    ContractType,
    DepreciationMethod,
    DisposalMethod,
    MaintenanceFrequency,
    MaintenanceWorkOrder,
    TransferStatus,
    WorkOrderStatus,
)


def _create_ast_context():
    hospital = HospitalProfile.objects.create(
        hospital_code="LKSH-AST-TEST",
        hospital_name="Lakshmi Kishore Super Speciality Hospital",
        currency_code="INR",
        timezone_name="Asia/Kolkata",
    )
    dept_icu = Department.objects.create(
        hospital=hospital, code="ICU-AST", name="ICU", is_clinical=True
    )
    dept_ot = Department.objects.create(
        hospital=hospital, code="OT-AST", name="Operation Theatre", is_clinical=True
    )
    desig = Designation.objects.create(
        code="ENG-AST", name="Biomedical Engineer", department=dept_icu, category=DesignationCategory.SUPPORT
    )
    emp_type = EmploymentType.objects.create(code="FT-AST", name="Full-Time")

    fac_ws = Workspace.objects.create(
        slug="facilities",
        portal_index=19,
        name="Facilities",
        audience="staff",
        accent_hex="#526879",
        requires_grant=True,
    )

    ast_perms = {}
    for res, act in [
        ("master_data", PermissionAction.VIEW),
        ("master_data", PermissionAction.CONFIGURE),
        ("asset", PermissionAction.VIEW),
        ("asset", PermissionAction.CREATE),
        ("asset", PermissionAction.UPDATE),
        ("transfer", PermissionAction.VIEW),
        ("transfer", PermissionAction.CREATE),
        ("transfer", PermissionAction.UPDATE),
        ("transfer", PermissionAction.APPROVE),
        ("maintenance", PermissionAction.VIEW),
        ("maintenance", PermissionAction.CREATE),
        ("maintenance", PermissionAction.UPDATE),
        ("calibration", PermissionAction.VIEW),
        ("calibration", PermissionAction.CREATE),
        ("contract", PermissionAction.VIEW),
        ("contract", PermissionAction.CREATE),
        ("verification", PermissionAction.VIEW),
        ("verification", PermissionAction.CREATE),
        ("disposal", PermissionAction.VIEW),
        ("disposal", PermissionAction.CREATE),
        ("disposal", PermissionAction.APPROVE),
        ("report", PermissionAction.VIEW),
    ]:
        ast_perms[(res, act)] = Permission.objects.create(
            module_code="FR-AST", resource_code=res, action=act
        )

    mgr_role = Role.objects.create(code="AST-MGR", name="Asset Manager")
    approver_role = Role.objects.create(code="AST-APP", name="Asset Approver")
    for res, act in ast_perms:
        RolePermission.objects.create(
            role=approver_role, permission=ast_perms[(res, act)], scope_type=ScopeType.HOSPITAL
        )
        if act != PermissionAction.APPROVE:
            RolePermission.objects.create(
                role=mgr_role, permission=ast_perms[(res, act)], scope_type=ScopeType.HOSPITAL
            )

    mgr = User.objects.create_user(
        username="ast_mgr",
        email="ast_mgr@lksh.test",
        password="StrongPass123!",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_staff=True,
        is_active=True,
    )

    approver = User.objects.create_user(
        username="ast_approver",
        email="ast_app@lksh.test",
        password="StrongPass123!",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_staff=True,
        is_active=True,
    )

    now = timezone.now()
    mgr_ur = UserRole.objects.create(
        user=mgr, role=mgr_role, valid_from=now, assigned_by=approver
    )
    app_ur = UserRole.objects.create(
        user=approver, role=approver_role, valid_from=now, assigned_by=approver
    )
    WorkspaceGrant.objects.create(
        user_role=mgr_ur, workspace=fac_ws, valid_from=now, approved_by=approver
    )
    WorkspaceGrant.objects.create(
        user_role=app_ur, workspace=fac_ws, valid_from=now, approved_by=approver
    )

    tech = Employee.objects.create(
        employee_code="EMP-AST-001",
        user=mgr,
        first_name="Kiran",
        last_name="Verma",
        phone="9876500001",
        department=dept_icu,
        designation=desig,
        employment_type=emp_type,
        joining_date=date(2025, 1, 1),
    )
    return {
        "dept_icu": dept_icu,
        "dept_ot": dept_ot,
        "tech": tech,
    }


def _login_client(username: str) -> APIClient:
    client = APIClient()
    resp = client.post(
        "/api/v1/auth/login/",
        {"username": username, "password": "StrongPass123!", "workspace_slug": "facilities"},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    client.credentials(HTTP_X_ACTIVE_WORKSPACE="facilities")
    return client


@pytest.mark.django_db
def test_ast_lifecycle_transfer_maintenance_calibration_and_disposal():
    ctx = _create_ast_context()
    mgr_client = _login_client("ast_mgr")
    app_client = _login_client("ast_approver")

    cat = AssetCategory.objects.create(
        code="CAT-VENT",
        name="ICU Ventilators",
        requires_calibration=True,
        default_useful_life_years=10,
        default_depreciation_method=DepreciationMethod.STRAIGHT_LINE,
    )

    # 1. Register asset & verify duplicate tag rejection
    reg_resp = mgr_client.post(
        "/api/v1/assets/assets/",
        {
            "name": "Drager Evita V600 Ventilator",
            "category": str(cat.id),
            "asset_tag_number": "TAG-VENT-001",
            "serial_number": "SN-DRG-9981",
            "acquisition_cost": "1200000.00",
            "residual_value": "200000.00",
            "useful_life_years": 10,
            "depreciation_method": DepreciationMethod.STRAIGHT_LINE,
            "supplier_name": "Drager Medical India",
        },
        format="json",
    )
    assert reg_resp.status_code == 201, reg_resp.data
    asset_id = reg_resp.data["data"]["id"]
    assert reg_resp.data["data"]["net_book_value"] == "1200000.00"

    dup_resp = mgr_client.post(
        "/api/v1/assets/assets/",
        {"name": "Duplicate", "category": str(cat.id), "asset_tag_number": "TAG-VENT-001"},
        format="json",
    )
    assert dup_resp.status_code == 400

    # 2. Allocate to ICU, then controlled transfer to OT
    alloc_resp = mgr_client.post(
        f"/api/v1/assets/assets/{asset_id}/allocate/",
        {
            "department_id": str(ctx["dept_icu"].id),
            "location_label": "Block A / Floor 2 / ICU Bay 3",
            "responsible_employee_id": str(ctx["tech"].id),
        },
        format="json",
    )
    assert alloc_resp.status_code == 201, alloc_resp.data

    xfer_resp = mgr_client.post(
        "/api/v1/assets/transfers/",
        {
            "asset": asset_id,
            "destination_department": str(ctx["dept_ot"].id),
            "destination_location": "Block B / Floor 3 / OT-1",
            "reason": "Urgent surgical backup",
        },
        format="json",
    )
    assert xfer_resp.status_code == 201, xfer_resp.data
    xfer_id = xfer_resp.data["data"]["id"]

    # Unauthorized approver check
    assert mgr_client.post(f"/api/v1/assets/transfers/{xfer_id}/approve/", {}, format="json").status_code == 403
    assert app_client.post(f"/api/v1/assets/transfers/{xfer_id}/approve/", {}, format="json").status_code == 200
    rec_resp = mgr_client.post(f"/api/v1/assets/transfers/{xfer_id}/receive/", {}, format="json")
    assert rec_resp.status_code == 200
    assert rec_resp.data["data"]["status"] == TransferStatus.RECEIVED

    asset = Asset.objects.get(pk=asset_id)
    assert asset.current_department_id == ctx["dept_ot"].id

    # 3. Preventive maintenance plan -> generate due work order
    today = timezone.localdate()
    mgr_client.post(
        "/api/v1/assets/maintenance-plans/",
        {
            "plan_code": "PM-VENT-01",
            "asset": asset_id,
            "title": "Quarterly Ventilator PM",
            "frequency": MaintenanceFrequency.QUARTERLY,
            "next_due_date": str(today),
        },
        format="json",
    )
    gen_resp = mgr_client.post("/api/v1/assets/maintenance-plans/generate-due/", {}, format="json")
    assert gen_resp.status_code == 201
    assert len(gen_resp.data["data"]) == 1

    # 4. Breakdown -> close work order -> closed WO cannot be modified
    bd_resp = mgr_client.post(
        "/api/v1/assets/breakdowns/",
        {"asset_id": asset_id, "problem_description": "O2 sensor fault", "severity": "high"},
        format="json",
    )
    assert bd_resp.status_code == 201
    asset.refresh_from_db()
    assert asset.operational_status == AssetStatus.UNDER_REPAIR

    wo_id = gen_resp.data["data"][0]["id"]
    close_resp = mgr_client.post(
        f"/api/v1/assets/work-orders/{wo_id}/close/",
        {
            "work_performed": "Replaced O2 cell and ran self-test",
            "labor_cost": "1500.00",
            "parts_cost": "4500.00",
            "service_cost": "500.00",
        },
        format="json",
    )
    assert close_resp.status_code == 200
    assert close_resp.data["data"]["status"] == WorkOrderStatus.CLOSED
    assert close_resp.data["data"]["total_cost"] == "6500.00"
    assert mgr_client.post(
        f"/api/v1/assets/work-orders/{wo_id}/close/",
        {"work_performed": "Retry"},
        format="json",
    ).status_code == 409

    # 5. Failed calibration -> automatic quarantine
    cal_resp = mgr_client.post(
        "/api/v1/assets/calibrations/",
        {
            "asset": asset_id,
            "calibration_type": "Flow & Pressure Calibration",
            "calibration_date": str(today),
            "due_date": str(today + timedelta(days=180)),
            "provider_name": "MedTest Labs",
            "result": CalibrationResult.FAILED,
        },
        format="json",
    )
    assert cal_resp.status_code == 201
    asset.refresh_from_db()
    assert asset.operational_status == AssetStatus.QUARANTINED

    # 6. Warranty/AMC contract, physical verification, & CSV register
    assert mgr_client.post(
        "/api/v1/assets/contracts/",
        {
            "contract_number": "AMC-2026-001",
            "asset": asset_id,
            "contract_type": ContractType.AMC,
            "provider_name": "Drager Care",
            "start_date": str(today),
            "end_date": str(today + timedelta(days=15)),
            "contract_value": "45000.00",
        },
        format="json",
    ).status_code == 201

    ver_resp = mgr_client.post(
        "/api/v1/assets/verifications/",
        {
            "verification_code": "AUDIT-2026-Q1",
            "audit_period": "2026 Q1",
            "verification_date": str(today),
        },
        format="json",
    )
    assert ver_resp.status_code == 201
    assert mgr_client.post(
        "/api/v1/assets/verification-results/",
        {
            "verification": ver_resp.data["data"]["id"],
            "asset": asset_id,
            "observed_location": "OT-1",
            "outcome": "verified",
        },
        format="json",
    ).status_code == 201

    csv_resp = mgr_client.get("/api/v1/assets/assets/register.csv")
    assert csv_resp.status_code == 200
    assert "TAG-VENT-001" in csv_resp.content.decode("utf-8")

    # 7. Maker-checker asset disposal
    disp_resp = mgr_client.post(
        "/api/v1/assets/disposals/",
        {
            "asset": asset_id,
            "disposal_method": DisposalMethod.SCRAP,
            "reason": "Obsolete beyond economical repair",
        },
        format="json",
    )
    assert disp_resp.status_code == 201
    disp_id = disp_resp.data["data"]["id"]

    app_disp = app_client.post(f"/api/v1/assets/disposals/{disp_id}/approve/", {}, format="json")
    assert app_disp.status_code == 200
    assert app_disp.data["data"]["finance_posting_reference"].startswith("ASTFIN")
    asset.refresh_from_db()
    assert asset.operational_status == AssetStatus.DISPOSED

    # 8. Hard delete protection & audit events
    with pytest.raises(PermissionError):
        asset.delete()
    with pytest.raises(PermissionError):
        MaintenanceWorkOrder.objects.get(pk=wo_id).delete()
    with pytest.raises(PermissionError):
        AssetDisposalRecord.objects.get(pk=disp_id).delete()
    assert AuditEvent.objects.filter(module_code="FR-AST", action="ASSET_REGISTERED").exists()
