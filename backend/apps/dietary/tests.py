from datetime import date, timedelta
from decimal import Decimal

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
from apps.patients.models import Patient

from .models import (
    DietCategory,
    DietOrder,
    DietOrderStatus,
    KitchenBatch,
    KitchenBatchStatus,
    MealAllocation,
    MealAllocationStatus,
    MealSlot,
    QualityInspectionResult,
)


def _create_die_context():
    hospital = HospitalProfile.objects.create(
        hospital_code="LKSH-DIE-TEST",
        hospital_name="Lakshmi Kishore Super Speciality Hospital",
        currency_code="INR",
        timezone_name="Asia/Kolkata",
    )
    dept = Department.objects.create(
        hospital=hospital, code="DIE-TEST", name="Dietary & Nutrition", is_clinical=False
    )
    desig = Designation.objects.create(
        code="DIET-01",
        name="Clinical Dietitian",
        department=dept,
        category=DesignationCategory.ALLIED_HEALTH,
    )
    emp_type = EmploymentType.objects.create(code="FT-DIE", name="Full-Time")

    fac_ws = Workspace.objects.create(
        slug="facilities",
        portal_index=19,
        name="Facilities",
        audience="staff",
        accent_hex="#526879",
        requires_grant=True,
    )

    die_perms = {}
    for res, act in [
        ("master_data", PermissionAction.VIEW),
        ("master_data", PermissionAction.CONFIGURE),
        ("dietary_profile", PermissionAction.VIEW),
        ("dietary_profile", PermissionAction.CREATE),
        ("diet_order", PermissionAction.VIEW),
        ("diet_order", PermissionAction.CREATE),
        ("diet_order", PermissionAction.UPDATE),
        ("meal_schedule", PermissionAction.VIEW),
        ("meal_schedule", PermissionAction.CREATE),
        ("menu", PermissionAction.VIEW),
        ("menu", PermissionAction.CONFIGURE),
        ("kitchen", PermissionAction.VIEW),
        ("kitchen", PermissionAction.CREATE),
        ("kitchen", PermissionAction.UPDATE),
        ("quality", PermissionAction.VIEW),
        ("quality", PermissionAction.CREATE),
        ("delivery", PermissionAction.VIEW),
        ("delivery", PermissionAction.CREATE),
        ("delivery", PermissionAction.UPDATE),
        ("wastage", PermissionAction.VIEW),
        ("wastage", PermissionAction.CREATE),
        ("report", PermissionAction.VIEW),
    ]:
        die_perms[(res, act)] = Permission.objects.create(
            module_code="FR-DIE", resource_code=res, action=act
        )

    mgr_role = Role.objects.create(code="DIE-MGR", name="Dietary Manager")
    for key in die_perms:
        RolePermission.objects.create(
            role=mgr_role, permission=die_perms[key], scope_type=ScopeType.HOSPITAL
        )

    user = User.objects.create_user(
        username="die_mgr",
        email="die_mgr@lksh.test",
        password="StrongPass123!",
        identity_type=IdentityType.STAFF,
        account_state=AccountState.ACTIVE,
        is_staff=True,
        is_active=True,
    )
    now = timezone.now()
    ur = UserRole.objects.create(user=user, role=mgr_role, valid_from=now, assigned_by=user)
    WorkspaceGrant.objects.create(user_role=ur, workspace=fac_ws, valid_from=now, approved_by=user)

    emp = Employee.objects.create(
        employee_code="EMP-DIE-001",
        user=user,
        first_name="Meera",
        last_name="Krishnan",
        phone="9876543299",
        department=dept,
        designation=desig,
        employment_type=emp_type,
        joining_date=date(2025, 1, 1),
    )
    patient = Patient.objects.create(
        hospital=hospital,
        uhid="NC-2026-990001",
        first_name="Ramesh",
        last_name="Babu",
        date_of_birth=date(1980, 5, 14),
    )
    return {"hospital": hospital, "dept": dept, "emp": emp, "patient": patient}


def _login_client(username: str = "die_mgr") -> APIClient:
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
def test_die_clinical_allergy_npo_kitchen_quality_and_delivery_workflow():
    ctx = _create_die_context()
    client = _login_client()
    now = timezone.now()
    today = timezone.localdate()

    # 1. Diet Categories
    diabetic = DietCategory.objects.create(
        code="DIAB", name="Diabetic Diet", is_therapeutic=True, is_npo=False
    )
    npo = DietCategory.objects.create(code="NPO", name="Nil by Mouth", is_npo=True)

    # 2. Patient Dietary Profile with Peanut allergy
    prof_resp = client.post(
        "/api/v1/dietary/profiles/",
        {
            "patient": str(ctx["patient"].id),
            "ward_label": "Ward A",
            "bed_label": "Bed 12",
            "preferred_diet_category": str(diabetic.id),
            "food_allergies": ["peanut"],
        },
        format="json",
    )
    assert prof_resp.status_code == 201, prof_resp.data

    # 3. Diet Order
    ord_resp = client.post(
        "/api/v1/dietary/orders/",
        {
            "patient": str(ctx["patient"].id),
            "ward_label": "Ward A",
            "bed_label": "Bed 12",
            "diet_category": str(diabetic.id),
            "ordering_doctor": str(ctx["emp"].id),
            "effective_date": str(today),
            "start_at": now.isoformat(),
        },
        format="json",
    )
    assert ord_resp.status_code == 201, ord_resp.data
    order_id = ord_resp.data["data"]["id"]

    # 4. Schedule & Menu Items (one unsafe with peanut allergen, one safe)
    sched_resp = client.post(
        "/api/v1/dietary/schedules/",
        {
            "service_date": str(today),
            "meal_slot": MealSlot.LUNCH,
            "preparation_deadline": (now + timedelta(hours=2)).isoformat(),
        },
        format="json",
    )
    assert sched_resp.status_code == 201, sched_resp.data
    sched_id = sched_resp.data["data"]["id"]

    unsafe_item = client.post(
        "/api/v1/dietary/menu-items/",
        {
            "code": "MENU-PNUT",
            "name": "Peanut Chutney Meal",
            "meal_slot": MealSlot.LUNCH,
            "diet_categories": [str(diabetic.id)],
            "allergen_tags": ["peanut"],
            "calories_kcal": 450,
            "protein_grams": "18.00",
        },
        format="json",
    )
    assert unsafe_item.status_code == 201

    safe_item = client.post(
        "/api/v1/dietary/menu-items/",
        {
            "code": "MENU-DIAB-L",
            "name": "Low GI Millet Meal",
            "meal_slot": MealSlot.LUNCH,
            "diet_categories": [str(diabetic.id)],
            "allergen_tags": [],
            "calories_kcal": 420,
            "protein_grams": "20.00",
        },
        format="json",
    )
    assert safe_item.status_code == 201
    safe_item_id = safe_item.data["data"]["id"]

    # 5. Kitchen batch & Quality Inspection gate
    batch_resp = client.post(
        "/api/v1/dietary/batches/",
        {
            "meal_schedule": sched_id,
            "menu_item": safe_item_id,
            "diet_category": str(diabetic.id),
            "quantity_required": 10,
        },
        format="json",
    )
    assert batch_resp.status_code == 201
    batch_id = batch_resp.data["data"]["id"]

    # Prepare -> Quality Check
    assert (
        client.post(
            f"/api/v1/dietary/batches/{batch_id}/transition/",
            {"new_status": KitchenBatchStatus.PLANNED},
            format="json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/dietary/batches/{batch_id}/transition/",
            {"new_status": KitchenBatchStatus.PREPARING},
            format="json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/dietary/batches/{batch_id}/transition/",
            {"new_status": KitchenBatchStatus.QUALITY_CHECK, "quantity_prepared": 10},
            format="json",
        ).status_code
        == 200
    )

    # Cannot mark READY without passing quality inspection
    assert (
        client.post(
            f"/api/v1/dietary/batches/{batch_id}/transition/",
            {"new_status": KitchenBatchStatus.READY},
            format="json",
        ).status_code
        == 400
    )

    # Failed inspection moves batch to REJECTED
    fail_qc = client.post(
        "/api/v1/dietary/inspections/",
        {
            "batch": batch_id,
            "temperature_celsius": "52.00",
            "hygiene_ok": False,
            "result": QualityInspectionResult.FAIL,
            "rejection_reason": "Below minimum holding temperature",
        },
        format="json",
    )
    assert fail_qc.status_code == 201
    assert KitchenBatch.objects.get(pk=batch_id).status == KitchenBatchStatus.REJECTED

    # Re-prepare -> QC -> Pass inspection -> READY
    assert (
        client.post(
            f"/api/v1/dietary/batches/{batch_id}/transition/",
            {"new_status": KitchenBatchStatus.PREPARING},
            format="json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/dietary/batches/{batch_id}/transition/",
            {"new_status": KitchenBatchStatus.QUALITY_CHECK},
            format="json",
        ).status_code
        == 200
    )
    pass_qc = client.post(
        "/api/v1/dietary/inspections/",
        {
            "batch": batch_id,
            "temperature_celsius": "68.50",
            "hygiene_ok": True,
            "result": QualityInspectionResult.PASS,
        },
        format="json",
    )
    assert pass_qc.status_code == 201
    assert KitchenBatch.objects.get(pk=batch_id).status == KitchenBatchStatus.READY

    # 6. Allergy conflict blocked (400 + audit)
    allergy_block = client.post(
        "/api/v1/dietary/allocations/",
        {
            "diet_order": order_id,
            "meal_schedule": sched_id,
            "menu_item": unsafe_item.data["data"]["id"],
            "batch": batch_id,
        },
        format="json",
    )
    assert allergy_block.status_code == 400
    assert AuditEvent.objects.filter(
        module_code="FR-DIE", action="MEAL_ALLOCATION_BLOCKED_ALLERGY"
    ).exists()

    # 7. Valid allocation + duplicate allocation blocked (409)
    alloc_resp = client.post(
        "/api/v1/dietary/allocations/",
        {
            "diet_order": order_id,
            "meal_schedule": sched_id,
            "menu_item": safe_item_id,
            "batch": batch_id,
        },
        format="json",
    )
    assert alloc_resp.status_code == 201
    alloc_id = alloc_resp.data["data"]["id"]

    dup_alloc = client.post(
        "/api/v1/dietary/allocations/",
        {
            "diet_order": order_id,
            "meal_schedule": sched_id,
            "menu_item": safe_item_id,
            "batch": batch_id,
        },
        format="json",
    )
    assert dup_alloc.status_code == 409

    # 8. Dispatch & Delivery Confirmation (requires confirmation name)
    disp = client.post(f"/api/v1/dietary/allocations/{alloc_id}/dispatch/", {}, format="json")
    assert disp.status_code == 200

    bad_deliv = client.post(
        f"/api/v1/dietary/allocations/{alloc_id}/deliver/",
        {"outcome_status": MealAllocationStatus.DELIVERED, "confirmed_by_name": ""},
        format="json",
    )
    assert bad_deliv.status_code == 400

    ok_deliv = client.post(
        f"/api/v1/dietary/allocations/{alloc_id}/deliver/",
        {
            "outcome_status": MealAllocationStatus.DELIVERED,
            "confirmed_by_name": "Nurse Priya",
        },
        format="json",
    )
    assert ok_deliv.status_code == 200
    assert ok_deliv.data["data"]["status"] == MealAllocationStatus.DELIVERED

    # 9. Wastage & CSV Report
    wst = client.post(
        "/api/v1/dietary/wastage/",
        {
            "batch": batch_id,
            "menu_item": safe_item_id,
            "ward_label": "Ward A",
            "quantity_wasted": str(Decimal("1.00")),
            "reason": "overproduction",
        },
        format="json",
    )
    assert wst.status_code == 201

    csv_resp = client.get("/api/v1/dietary/reports/export.csv")
    assert csv_resp.status_code == 200
    assert "NC-2026-990001" in csv_resp.content.decode("utf-8")

    # 10. New NPO diet order supersedes old order and blocks meal allocation
    npo_resp = client.post(
        "/api/v1/dietary/orders/",
        {
            "patient": str(ctx["patient"].id),
            "diet_category": str(npo.id),
            "effective_date": str(today),
            "start_at": (now + timedelta(minutes=5)).isoformat(),
        },
        format="json",
    )
    assert npo_resp.status_code == 201
    assert DietOrder.objects.get(pk=order_id).status == DietOrderStatus.SUPERSEDED

    sched2 = client.post(
        "/api/v1/dietary/schedules/",
        {
            "service_date": str(today),
            "meal_slot": MealSlot.DINNER,
            "preparation_deadline": (now + timedelta(hours=6)).isoformat(),
        },
        format="json",
    ).data["data"]["id"]

    npo_block = client.post(
        "/api/v1/dietary/allocations/",
        {
            "diet_order": npo_resp.data["data"]["id"],
            "meal_schedule": sched2,
            "menu_item": safe_item_id,
        },
        format="json",
    )
    assert npo_block.status_code == 400

    # 11. Hard delete protection
    with pytest.raises(PermissionError):
        KitchenBatch.objects.get(pk=batch_id).delete()
    with pytest.raises(PermissionError):
        MealAllocation.objects.get(pk=alloc_id).delete()
