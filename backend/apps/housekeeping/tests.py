import uuid
from datetime import date

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import Department, HospitalProfile
from apps.audit.models import AuditEvent
from apps.beds.models import Bed, BedStatus, Room, RoomType, Ward, WardGenderPolicy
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
    AreaType,
    BedCleaningStatus,
    CleaningTask,
    LaundryBatchStatus,
    LinenCategory,
    LinenClassification,
    LinenItem,
    LinenLossType,
    ScheduleFrequency,
    TaskPriority,
    TaskSource,
    TaskStatus,
)


def _create_hsk_context():
    hospital = HospitalProfile.objects.create(
        hospital_code="LKSH-HSK-TEST",
        hospital_name="Test Hospital",
        currency_code="INR",
        timezone_name="Asia/Kolkata",
    )
    dept_ward = Department.objects.create(
        hospital=hospital, code="WARD-A", name="General Ward A", is_clinical=True
    )
    desig = Designation.objects.create(
        code="HSK-SUP", name="Housekeeping Supervisor", category=DesignationCategory.SUPPORT
    )
    emp_type = EmploymentType.objects.create(code="FT-HSK", name="Full-Time")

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

    hsk_role = Role.objects.create(code="R-90-HSK", name="Housekeeping Supervisor")
    rec_role = Role.objects.create(code="R-05", name="Receptionist", is_system_role=True)

    hsk_perms = [
        ("FR-HSK", "master_data", PermissionAction.VIEW),
        ("FR-HSK", "master_data", PermissionAction.CONFIGURE),
        ("FR-HSK", "schedule", PermissionAction.VIEW),
        ("FR-HSK", "schedule", PermissionAction.CREATE),
        ("FR-HSK", "task", PermissionAction.VIEW),
        ("FR-HSK", "task", PermissionAction.CREATE),
        ("FR-HSK", "task", PermissionAction.ALLOCATE),
        ("FR-HSK", "task", PermissionAction.UPDATE),
        ("FR-HSK", "task", PermissionAction.APPROVE),
        ("FR-HSK", "incident", PermissionAction.VIEW),
        ("FR-HSK", "incident", PermissionAction.CREATE),
        ("FR-HSK", "incident", PermissionAction.UPDATE),
        ("FR-HSK", "linen", PermissionAction.VIEW),
        ("FR-HSK", "linen", PermissionAction.CREATE),
        ("FR-HSK", "linen", PermissionAction.APPROVE),
        ("FR-HSK", "laundry", PermissionAction.VIEW),
        ("FR-HSK", "laundry", PermissionAction.UPDATE),
        ("FR-HSK", "report", PermissionAction.VIEW),
    ]
    for mod, res, act in hsk_perms:
        p, _ = Permission.objects.get_or_create(
            module_code=mod, resource_code=res, action=act
        )
        RolePermission.objects.get_or_create(
            role=hsk_role, permission=p, scope_type=ScopeType.HOSPITAL
        )

    now = timezone.now()
    hsk_user = User.objects.create_user(
        username="hsk.sup.test",
        password="NextCareDev!2026",
        first_name="Suresh",
        last_name="Babu",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    hsk_ur = UserRole.objects.create(
        user=hsk_user,
        role=hsk_role,
        department=dept_ward,
        valid_from=now,
        assigned_by=hsk_user,
        is_active=True,
    )
    WorkspaceGrant.objects.create(
        user_role=hsk_ur, workspace=fac_ws, valid_from=now, approved_by=hsk_user
    )

    rec_user = User.objects.create_user(
        username="hsk.rec.test",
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
        department=dept_ward,
        valid_from=now,
        assigned_by=hsk_user,
        is_active=True,
    )
    WorkspaceGrant.objects.create(
        user_role=rec_ur, workspace=rec_ws, valid_from=now, approved_by=hsk_user
    )

    staff_emp = Employee.objects.create(
        employee_code="EMP-HSK-001",
        first_name="Raju",
        last_name="K",
        phone="9876511111",
        department=dept_ward,
        designation=desig,
        employment_type=emp_type,
        joining_date=date(2026, 1, 1),
    )

    return {
        "hospital": hospital,
        "dept_ward": dept_ward,
        "staff_emp": staff_emp,
        "hsk_user": hsk_user,
    }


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
def test_hsk_masters_schedules_tasks_checklist_bed_coordination_and_incidents():
    ctx = _create_hsk_context()
    hsk_client = _login_client("hsk.sup.test", "facilities")
    rec_client = _login_client("hsk.rec.test", "reception")

    # Auth & workspace isolation
    assert APIClient().get("/api/v1/housekeeping/tasks/").status_code in (401, 403)
    assert rec_client.get("/api/v1/housekeeping/tasks/").status_code == 403

    # Category + Checklist
    cat_resp = hsk_client.post(
        "/api/v1/housekeeping/categories/",
        {"code": "DISCH", "name": "Discharge Cleaning", "requires_verification": True},
        format="json",
    )
    assert cat_resp.status_code == 201
    cat_id = cat_resp.json()["data"]["id"]

    chk_resp = hsk_client.post(
        "/api/v1/housekeeping/checklists/",
        {
            "code": "CHK-BED",
            "name": "Bed Discharge Checklist",
            "category": cat_id,
            "area_type": AreaType.BED,
            "items": [
                {"sequence": 1, "description": "Disinfect bed rails", "is_mandatory": True},
                {"sequence": 2, "description": "Replace bed linen", "is_mandatory": True},
            ],
        },
        format="json",
    )
    assert chk_resp.status_code == 201
    chk_id = chk_resp.json()["data"]["id"]

    # Schedule + due run
    sched_resp = hsk_client.post(
        "/api/v1/housekeeping/schedules/",
        {
            "title": "Daily Ward A Sanitization",
            "category": cat_id,
            "department": str(ctx["dept_ward"].id),
            "area_type": AreaType.WARD,
            "location_label": "Ward A Corridor",
            "frequency": ScheduleFrequency.DAILY,
            "scheduled_time": "07:00:00",
            "next_run_date": timezone.localdate().isoformat(),
            "default_assignee": str(ctx["staff_emp"].id),
        },
        format="json",
    )
    assert sched_resp.status_code == 201
    run_resp = hsk_client.post("/api/v1/housekeeping/schedules/run-due/", {}, format="json")
    assert run_resp.status_code == 200
    assert run_resp.json()["data"]["created_count"] == 1

    # Idempotent discharge bed cleaning task creation
    ward = Ward.objects.create(
        hospital=ctx["hospital"],
        department=ctx["dept_ward"],
        code="HSK-BED-WARD",
        name="Housekeeping Test Ward",
        gender_policy=WardGenderPolicy.ANY,
        created_by=ctx["hsk_user"],
    )
    room = Room.objects.create(
        hospital=ctx["hospital"],
        ward=ward,
        room_number="HSK-12",
        room_type=RoomType.GENERAL_BAY,
        bed_capacity=1,
        created_by=ctx["hsk_user"],
    )
    bed = Bed.objects.create(
        hospital=ctx["hospital"],
        ward=ward,
        room=room,
        bed_code="HSK-BED-12",
        bed_label="Bed 12",
        status=BedStatus.CLEANING_REQUIRED,
        is_clean=False,
        created_by=ctx["hsk_user"],
    )
    from apps.beds.services import _emit_bed_outbox_cleaning_requested

    _emit_bed_outbox_cleaning_requested(
        bed=bed,
        trigger_reason="release",
        reason_notes="Discharge cleaning",
        actor_user_id=ctx["hsk_user"].id,
        correlation_id=uuid.uuid4(),
        occurred_at=timezone.now(),
    )
    bed.refresh_from_db()
    cleaning_request_id = str(bed.cleaning_request_event_id)
    task_payload = {
        "category": cat_id,
        "checklist": chk_id,
        "department": str(ctx["dept_ward"].id),
        "area_type": AreaType.BED,
        "location_label": "Ward A - Bed 12",
        "external_bed_id": str(bed.id),
        "source": TaskSource.DISCHARGE,
        "source_event_id": cleaning_request_id,
        "priority": TaskPriority.HIGH,
        "scheduled_at": timezone.now().isoformat(),
    }
    t1 = hsk_client.post("/api/v1/housekeeping/tasks/", task_payload, format="json")
    assert t1.status_code == 201
    task_id = t1.json()["data"]["id"]
    assert t1.json()["data"]["bed_readiness_status"] == BedCleaningStatus.CLEANING_REQUESTED

    # Duplicate event returns 200 and same task without duplicating
    t2 = hsk_client.post("/api/v1/housekeeping/tasks/", task_payload, format="json")
    assert t2.status_code == 200
    assert t2.json()["data"]["id"] == task_id

    # Assign -> In Progress -> Verification blocked until mandatory items done -> Verified
    assign_resp = hsk_client.post(
        f"/api/v1/housekeeping/tasks/{task_id}/assign/",
        {"assigned_employee": str(ctx["staff_emp"].id), "remarks": "Urgent discharge turn"},
        format="json",
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["data"]["status"] == TaskStatus.ASSIGNED

    start_resp = hsk_client.post(
        f"/api/v1/housekeeping/tasks/{task_id}/transition/",
        {"status": TaskStatus.IN_PROGRESS},
        format="json",
    )
    assert start_resp.status_code == 200
    assert (
        start_resp.json()["data"]["bed_readiness_status"]
        == BedCleaningStatus.CLEANING_IN_PROGRESS
    )

    # Attempting completion with incomplete mandatory checklist fails
    bad_comp = hsk_client.post(
        f"/api/v1/housekeeping/tasks/{task_id}/transition/",
        {"status": TaskStatus.VERIFICATION_PENDING},
        format="json",
    )
    assert bad_comp.status_code == 400

    # Complete with all checklist items marked completed
    snap = start_resp.json()["data"]["checklist_snapshot"]
    updates = [{"item_id": item["item_id"], "completed": True} for item in snap]
    comp_resp = hsk_client.post(
        f"/api/v1/housekeeping/tasks/{task_id}/transition/",
        {
            "status": TaskStatus.VERIFICATION_PENDING,
            "checklist_updates": updates,
            "remarks": "Bed sanitized",
        },
        format="json",
    )
    assert comp_resp.status_code == 200

    verify_resp = hsk_client.post(
        f"/api/v1/housekeeping/tasks/{task_id}/transition/",
        {"status": TaskStatus.VERIFIED, "remarks": "Supervisor inspected"},
        format="json",
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["data"]["bed_readiness_status"] == BedCleaningStatus.CLEANING_VERIFIED
    bed.refresh_from_db()
    assert bed.cleaning_request_event_id == uuid.UUID(cleaning_request_id)
    assert bed.status == BedStatus.AVAILABLE and bed.is_clean is True

    # Hard delete blocked
    with pytest.raises(PermissionError):
        CleaningTask.objects.get(id=task_id).delete()

    # Incident creation & resolution
    inc_resp = hsk_client.post(
        "/api/v1/housekeeping/incidents/",
        {
            "incident_category": "supply_shortage",
            "department": str(ctx["dept_ward"].id),
            "location_label": "Ward A Store",
            "related_task": task_id,
            "priority": "high",
            "description": "Disinfectant running low",
        },
        format="json",
    )
    assert inc_resp.status_code == 201
    inc_id = inc_resp.json()["data"]["id"]
    inc_patch = hsk_client.patch(
        f"/api/v1/housekeeping/incidents/{inc_id}/",
        {"status": "resolved", "resolution_notes": "Replenished from central store"},
        format="json",
    )
    assert inc_patch.status_code == 200
    assert inc_patch.json()["data"]["resolved_at"] is not None

    # CSV export
    csv_resp = hsk_client.get("/api/v1/housekeeping/reports/export/")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp["Content-Type"]


@pytest.mark.django_db
def test_hsk_laundry_collection_batch_reconciliation_distribution_and_loss():
    ctx = _create_hsk_context()
    hsk_client = _login_client("hsk.sup.test", "facilities")

    # Linen item master
    item_resp = hsk_client.post(
        "/api/v1/housekeeping/linen/items/",
        {
            "code": "LIN-BS-01",
            "name": "Standard Bed Sheet",
            "category": LinenCategory.BED_SHEET,
            "total_stock": 100,
            "clean_stock": 20,
        },
        format="json",
    )
    assert item_resp.status_code == 201
    item_id = item_resp.json()["data"]["id"]

    # Collection (auto-creates batch)
    col_resp = hsk_client.post(
        "/api/v1/housekeeping/linen/collections/",
        {
            "department": str(ctx["dept_ward"].id),
            "location_label": "Ward A",
            "linen_item": item_id,
            "quantity": 30,
            "classification": LinenClassification.SOILED,
            "collected_by": str(ctx["staff_emp"].id),
            "collected_at": timezone.now().isoformat(),
        },
        format="json",
    )
    assert col_resp.status_code == 201
    assert LinenItem.objects.get(id=item_id).in_laundry_stock == 30

    batches_resp = hsk_client.get("/api/v1/housekeeping/laundry/batches/")
    assert batches_resp.status_code == 200
    batch_id = batches_resp.json()["data"][0]["id"]

    # Advance through lifecycle
    for st in [
        LaundryBatchStatus.SORTING,
        LaundryBatchStatus.WASHING,
        LaundryBatchStatus.DRYING,
        LaundryBatchStatus.INSPECTION,
    ]:
        adv = hsk_client.post(
            f"/api/v1/housekeeping/laundry/batches/{batch_id}/advance/",
            {"status": st},
            format="json",
        )
        assert adv.status_code == 200

    # Quantity reconciliation mismatch rejected
    bad_ready = hsk_client.post(
        f"/api/v1/housekeeping/laundry/batches/{batch_id}/advance/",
        {
            "status": LaundryBatchStatus.READY_FOR_DISTRIBUTION,
            "clean_quantity": 20,
            "rejected_quantity": 2,
            "damaged_quantity": 1,
        },
        format="json",
    )
    assert bad_ready.status_code == 400

    # Valid reconciliation (27 clean + 2 rejected + 1 damaged = 30 received)
    ok_ready = hsk_client.post(
        f"/api/v1/housekeeping/laundry/batches/{batch_id}/advance/",
        {
            "status": LaundryBatchStatus.READY_FOR_DISTRIBUTION,
            "clean_quantity": 27,
            "rejected_quantity": 2,
            "damaged_quantity": 1,
        },
        format="json",
    )
    assert ok_ready.status_code == 200
    item_obj = LinenItem.objects.get(id=item_id)
    assert item_obj.clean_stock == 47  # 20 initial + 27 clean
    assert item_obj.damaged_stock == 1
    assert item_obj.in_laundry_stock == 0

    # Distribute clean linen (over-stock rejected, valid succeeds)
    bad_dist = hsk_client.post(
        "/api/v1/housekeeping/linen/distributions/",
        {
            "department": str(ctx["dept_ward"].id),
            "linen_item": item_id,
            "quantity": 999,
            "issued_at": timezone.now().isoformat(),
        },
        format="json",
    )
    assert bad_dist.status_code == 400

    ok_dist = hsk_client.post(
        "/api/v1/housekeeping/linen/distributions/",
        {
            "department": str(ctx["dept_ward"].id),
            "linen_item": item_id,
            "batch": batch_id,
            "quantity": 27,
            "issued_at": timezone.now().isoformat(),
        },
        format="json",
    )
    assert ok_dist.status_code == 201
    assert LinenItem.objects.get(id=item_id).clean_stock == 20

    # Record missing linen loss
    loss_resp = hsk_client.post(
        "/api/v1/housekeeping/linen/damage-loss/",
        {
            "linen_item": item_id,
            "record_type": LinenLossType.MISSING,
            "quantity": 2,
            "reason": "Lost during ward transfer",
            "recorded_at": timezone.now().isoformat(),
        },
        format="json",
    )
    assert loss_resp.status_code == 201
    assert LinenItem.objects.get(id=item_id).total_stock == 98

    # Overview & Audit
    ov_resp = hsk_client.get("/api/v1/housekeeping/overview/")
    assert ov_resp.status_code == 200
    assert AuditEvent.objects.filter(module_code="FR-HSK").exists()
