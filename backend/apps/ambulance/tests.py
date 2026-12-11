from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import Department, HospitalProfile
from apps.ambulance.models import (
    AmbulanceCategory,
    AmbulanceComplianceDocument,
    AmbulanceDriverProfile,
    AmbulanceStatus,
    AmbulanceTrip,
    AmbulanceVehicle,
    ComplianceDocumentType,
    DriverDutyStatus,
    EmergencyRequestStatus,
    EmergencyTransportRequest,
    TripStatus,
)
from apps.assets.models import Asset, AssetCategory, AssetStatus
from apps.attendance.models import (
    ShiftAssignment,
    ShiftAssignmentStatus,
    ShiftDefinition,
)
from apps.audit.models import AuditEvent
from apps.hr.models import Designation, Employee, EmploymentStatus, EmploymentType
from apps.iam.models import (
    AccountState,
    Role,
    RolePermission,
    ScopeType,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)
from apps.patients.models import Patient, PatientType, SexAtRegistration


@pytest.fixture
def amb_env(db):
    with override_settings(DEBUG=True):
        call_command("seed_demo")
    hospital = HospitalProfile.objects.first()
    dept = Department.objects.filter(code="ADM").first() or Department.objects.first()
    facilities_ws = Workspace.objects.get(slug="facilities")

    role_admin = Role.objects.get(code="R-02")
    # Grant all FR-AMB permissions to R-02 for testing (seed_demo already creates FR-AMB perms)
    from apps.iam.models import Permission

    for perm in Permission.objects.filter(module_code="FR-AMB"):
        RolePermission.objects.get_or_create(
            role=role_admin,
            permission=perm,
            defaults={"scope_type": ScopeType.HOSPITAL},
        )

    admin_user = User.objects.create_user(
        username="amb_admin_test",
        email="amb_admin_test@nextcare.local",
        password="Password!123",
        first_name="Ambulance",
        last_name="Admin",
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur = UserRole.objects.create(
        user=admin_user,
        role=role_admin,
        department=dept,
        valid_from=timezone.now() - timedelta(days=1),
        assigned_by=admin_user,
        is_active=True,
    )
    grant = WorkspaceGrant.objects.create(
        user_role=ur,
        workspace=facilities_ws,
        valid_from=timezone.now() - timedelta(days=1),
        approved_by=admin_user,
    )

    # Read-only auditor (R-15)
    role_auditor = Role.objects.get(code="R-15")
    auditor_user = User.objects.create_user(
        username="amb_auditor_test",
        email="amb_auditor_test@nextcare.local",
        password="Password!123",
        first_name="Ambulance",
        last_name="Auditor",
        account_state=AccountState.ACTIVE,
        is_active=True,
    )
    ur_aud = UserRole.objects.create(
        user=auditor_user,
        role=role_auditor,
        department=dept,
        valid_from=timezone.now() - timedelta(days=1),
        assigned_by=admin_user,
        is_active=True,
    )
    grant_aud = WorkspaceGrant.objects.create(
        user_role=ur_aud,
        workspace=facilities_ws,
        valid_from=timezone.now() - timedelta(days=1),
        approved_by=admin_user,
    )

    desig = Designation.objects.create(code="AMB-DRV", name="Ambulance Driver")
    emp_type = EmploymentType.objects.create(code="FULL-TIME-AMB", name="Full Time")
    driver_emp = Employee.objects.create(
        employee_code="EMP-AMB-001",
        first_name="Ramesh",
        last_name="Driver",
        phone="9876543210",
        department=dept,
        designation=desig,
        employment_type=emp_type,
        employment_status=EmploymentStatus.ACTIVE,
        joining_date=date(2024, 1, 1),
    )
    paramedic_emp = Employee.objects.create(
        employee_code="EMP-AMB-002",
        first_name="Sita",
        last_name="Paramedic",
        phone="9876543211",
        department=dept,
        designation=desig,
        employment_type=emp_type,
        employment_status=EmploymentStatus.ACTIVE,
        joining_date=date(2024, 1, 1),
    )

    shift = ShiftDefinition.objects.create(
        code="AMB-DAY",
        name="Day Shift",
        start_time="08:00:00",
        end_time="20:00:00",
    )
    ShiftAssignment.objects.create(
        employee=driver_emp,
        shift=shift,
        department=dept,
        effective_from=timezone.localdate() - timedelta(days=1),
        status=ShiftAssignmentStatus.ACTIVE,
    )

    asset_cat = AssetCategory.objects.create(code="VEH-AMB", name="Ambulance Vehicles")
    vehicle_asset = Asset.objects.create(
        asset_code="AST-AMB-01",
        asset_tag_number="TAG-AMB-01",
        name="Force Traveller ALS",
        category=asset_cat,
        current_department=dept,
        operational_status=AssetStatus.AVAILABLE,
    )
    equip_asset = Asset.objects.create(
        asset_code="AST-EQ-01",
        asset_tag_number="TAG-EQ-01",
        name="Portable Oxygen Cylinder",
        category=asset_cat,
        current_department=dept,
        operational_status=AssetStatus.AVAILABLE,
    )

    patient = Patient.objects.create(
        hospital=hospital,
        uhid="UHID-AMB-001",
        patient_type=PatientType.REGULAR,
        first_name="Kiran",
        last_name="Kumar",
        sex_at_registration=SexAtRegistration.MALE,
        age_years_estimate=42,
        mobile_primary="9988776655",
    )

    admin_client = APIClient()
    login_admin = admin_client.post(
        "/api/v1/auth/login/",
        {"username": "amb_admin_test", "password": "Password!123", "workspace_slug": "facilities"},
        format="json",
    )
    assert login_admin.status_code == 200, login_admin.data
    admin_client.credentials(HTTP_X_ACTIVE_WORKSPACE="facilities")

    auditor_client = APIClient()
    login_aud = auditor_client.post(
        "/api/v1/auth/login/",
        {"username": "amb_auditor_test", "password": "Password!123", "workspace_slug": "facilities"},
        format="json",
    )
    assert login_aud.status_code == 200, login_aud.data
    auditor_client.credentials(HTTP_X_ACTIVE_WORKSPACE="facilities")

    return {
        "hospital": hospital,
        "dept": dept,
        "admin_client": admin_client,
        "auditor_client": auditor_client,
        "grant": grant,
        "grant_aud": grant_aud,
        "driver_emp": driver_emp,
        "paramedic_emp": paramedic_emp,
        "vehicle_asset": vehicle_asset,
        "equip_asset": equip_asset,
        "patient": patient,
    }


@pytest.mark.django_db
def test_amb_fleet_uniqueness_asset_link_permissions_and_non_deletable(amb_env):
    client = amb_env["admin_client"]
    auditor = amb_env["auditor_client"]

    # Create category
    res = client.post(
        "/api/v1/ambulance/categories/",
        {"code": "ALS", "name": "Advanced Life Support", "requires_paramedic": True, "min_staff_count": 1},
        format="json",
    )
    assert res.status_code == 201
    cat_id = res.json()["data"]["id"]

    # Auditor cannot create fleet
    deny = auditor.post(
        "/api/v1/ambulance/fleet/",
        {"registration_number": "TS09EM1001", "category": cat_id, "capacity": 2},
        format="json",
    )
    assert deny.status_code == 403

    # Register ambulance linked to Asset
    res = client.post(
        "/api/v1/ambulance/fleet/",
        {
            "registration_number": "TS09EM1001",
            "category": cat_id,
            "asset": str(amb_env["vehicle_asset"].id),
            "make": "Force",
            "model_name": "Traveller",
            "capacity": 2,
            "current_odometer": 1200,
        },
        format="json",
    )
    assert res.status_code == 201
    amb_id = res.json()["data"]["id"]

    # Duplicate registration number (case-insensitive) blocked
    dup = client.post(
        "/api/v1/ambulance/fleet/",
        {"registration_number": "ts09em1001", "category": cat_id, "capacity": 1},
        format="json",
    )
    assert dup.status_code == 400

    # Hard-delete blocked at model level
    amb_obj = AmbulanceVehicle.objects.get(pk=amb_id)
    with pytest.raises(DjangoValidationError):
        amb_obj.delete()


@pytest.mark.django_db
def test_amb_dispatch_eligibility_compliance_maintenance_and_trip_lifecycle(amb_env):
    client = amb_env["admin_client"]
    cat = AmbulanceCategory.objects.create(
        code="ALS", name="ALS", requires_paramedic=True, min_staff_count=1
    )

    # Register vehicle & driver
    res = client.post(
        "/api/v1/ambulance/fleet/",
        {
            "registration_number": "TS09EM2002",
            "category": str(cat.id),
            "asset": str(amb_env["vehicle_asset"].id),
            "capacity": 2,
            "current_odometer": 5000,
        },
        format="json",
    )
    assert res.status_code == 201
    amb_id = res.json()["data"]["id"]

    res_drv = client.post(
        "/api/v1/ambulance/drivers/",
        {
            "employee": str(amb_env["driver_emp"].id),
            "licence_number": "DL-TS-998877",
            "licence_category": "HMV",
            "licence_expiry_date": (timezone.localdate() + timedelta(days=180)).isoformat(),
        },
        format="json",
    )
    assert res_drv.status_code == 201
    drv_id = res_drv.json()["data"]["id"]

    # Create emergency request
    res_req = client.post(
        "/api/v1/ambulance/requests/",
        {
            "source": "emergency_dept",
            "patient": str(amb_env["patient"].id),
            "contact_person": "Duty Sister",
            "contact_number": "9848012345",
            "pickup_location": "Banjara Hills Road 12",
            "destination": "LKSH Emergency",
            "priority": "critical",
            "required_category": str(cat.id),
        },
        format="json",
    )
    assert res_req.status_code == 201
    req_id = res_req.json()["data"]["id"]

    # Add expired mandatory insurance -> dispatch must fail
    expired_doc = AmbulanceComplianceDocument.objects.create(
        ambulance_id=amb_id,
        document_type=ComplianceDocumentType.INSURANCE,
        document_number="INS-001",
        expiry_date=timezone.localdate() - timedelta(days=2),
        is_mandatory=True,
    )
    fail_doc = client.post(
        "/api/v1/ambulance/dispatches/",
        {
            "emergency_request_id": req_id,
            "ambulance_id": amb_id,
            "driver_id": drv_id,
            "supporting_staff_ids": [str(amb_env["paramedic_emp"].id)],
        },
        format="json",
    )
    assert fail_doc.status_code == 400

    # Renew compliance document
    expired_doc.expiry_date = timezone.localdate() + timedelta(days=365)
    expired_doc.save()

    # Log maintenance -> vehicle becomes under_maintenance -> dispatch must fail
    res_mnt = client.post(
        "/api/v1/ambulance/maintenance/",
        {
            "ambulance": amb_id,
            "maintenance_type": "preventive",
            "status": "in_progress",
            "cost": "1500.00",
            "description": "Brake check",
        },
        format="json",
    )
    assert res_mnt.status_code == 201
    mnt_id = res_mnt.json()["data"]["id"]
    assert AmbulanceVehicle.objects.get(pk=amb_id).status == AmbulanceStatus.UNDER_MAINTENANCE

    fail_mnt = client.post(
        "/api/v1/ambulance/dispatches/",
        {
            "emergency_request_id": req_id,
            "ambulance_id": amb_id,
            "driver_id": drv_id,
            "supporting_staff_ids": [str(amb_env["paramedic_emp"].id)],
        },
        format="json",
    )
    assert fail_mnt.status_code == 400

    # Approve return to service -> vehicle becomes available again
    res_rts = client.post(f"/api/v1/ambulance/maintenance/{mnt_id}/return-to-service/", {}, format="json")
    assert res_rts.status_code == 200
    assert AmbulanceVehicle.objects.get(pk=amb_id).status == AmbulanceStatus.AVAILABLE

    # Dispatch without required supporting paramedic -> must fail
    fail_staff = client.post(
        "/api/v1/ambulance/dispatches/",
        {
            "emergency_request_id": req_id,
            "ambulance_id": amb_id,
            "driver_id": drv_id,
            "supporting_staff_ids": [],
        },
        format="json",
    )
    assert fail_staff.status_code == 400

    # Valid dispatch
    res_dsp = client.post(
        "/api/v1/ambulance/dispatches/",
        {
            "emergency_request_id": req_id,
            "ambulance_id": amb_id,
            "driver_id": drv_id,
            "supporting_staff_ids": [str(amb_env["paramedic_emp"].id)],
            "notes": "Immediate ALS dispatch",
        },
        format="json",
    )
    assert res_dsp.status_code == 201
    assert AmbulanceVehicle.objects.get(pk=amb_id).status == AmbulanceStatus.DISPATCHED
    assert AmbulanceDriverProfile.objects.get(pk=drv_id).duty_status == DriverDutyStatus.ASSIGNED

    trip = AmbulanceTrip.objects.get(dispatch_id=res_dsp.json()["data"]["id"])

    # Transition trip through pickup -> in_transit -> completed with invalid odometer check
    assert (
        client.post(
            f"/api/v1/ambulance/trips/{trip.id}/transition/",
            {"status": TripStatus.EN_ROUTE_PICKUP},
            format="json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/ambulance/trips/{trip.id}/transition/",
            {"status": TripStatus.IN_TRANSIT},
            format="json",
        ).status_code
        == 200
    )
    # Invalid end_odometer < start_odometer (5000)
    bad_odo = client.post(
        f"/api/v1/ambulance/trips/{trip.id}/transition/",
        {"status": TripStatus.COMPLETED, "end_odometer": 4900},
        format="json",
    )
    assert bad_odo.status_code == 400

    # Complete with valid odometer -> distance = 18 km, ambulance & driver released
    done = client.post(
        f"/api/v1/ambulance/trips/{trip.id}/transition/",
        {"status": TripStatus.COMPLETED, "end_odometer": 5018},
        format="json",
    )
    assert done.status_code == 200
    assert done.json()["data"]["distance_km"] == 18
    assert AmbulanceVehicle.objects.get(pk=amb_id).status == AmbulanceStatus.AVAILABLE
    assert AmbulanceDriverProfile.objects.get(pk=drv_id).duty_status == DriverDutyStatus.AVAILABLE
    assert EmergencyTransportRequest.objects.get(pk=req_id).status == EmergencyRequestStatus.COMPLETED

    # Location update, patient transport, equipment, fuel expense, overview, CSV export
    assert (
        client.post(
            "/api/v1/ambulance/locations/",
            {"ambulance": amb_id, "trip": str(trip.id), "location_label": "LKSH Emergency Bay"},
            format="json",
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/ambulance/transports/",
            {
                "patient": str(amb_env["patient"].id),
                "emergency_request": req_id,
                "trip": str(trip.id),
                "transport_reason": "emergency_admission",
                "pickup_location": "Banjara Hills Road 12",
                "destination": "LKSH Emergency",
                "ambulance": amb_id,
                "handover_confirmed": True,
            },
            format="json",
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/ambulance/equipment/",
            {"ambulance": amb_id, "equipment_asset": str(amb_env["equip_asset"].id)},
            format="json",
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/ambulance/expenses/",
            {
                "ambulance": amb_id,
                "trip": str(trip.id),
                "expense_type": "fuel",
                "fuel_liters": "25.50",
                "amount": "2550.00",
                "odometer_reading": 5018,
            },
            format="json",
        ).status_code
        == 201
    )

    ov = client.get("/api/v1/ambulance/overview/")
    assert ov.status_code == 200
    assert ov.json()["data"]["completed_trips"] == 1
    assert ov.json()["data"]["total_distance_km"] == 18
    assert Decimal(ov.json()["data"]["total_operational_expense"]) == Decimal("2550.00")

    csv_res = client.get("/api/v1/ambulance/trips/export.csv")
    assert csv_res.status_code == 200
    assert "TS09EM2002" not in csv_res.content.decode()  # ambulance_code is in CSV
    assert "AMB-" in csv_res.content.decode()

    assert AuditEvent.objects.filter(module_code="FR-AMB").exists()


@pytest.mark.django_db
def test_amb_cancel_request_requires_reason_and_updates_status(amb_env):
    client = amb_env["admin_client"]
    res_req = client.post(
        "/api/v1/ambulance/requests/",
        {
            "source": "external",
            "contact_person": "Caller",
            "contact_number": "9000011111",
            "pickup_location": "Jubilee Hills",
            "destination": "LKSH",
            "priority": "high",
        },
        format="json",
    )
    req_id = res_req.json()["data"]["id"]

    # Missing reason -> 400
    bad = client.post(
        f"/api/v1/ambulance/requests/{req_id}/cancel/",
        {"cancellation_reason": "   "},
        format="json",
    )
    assert bad.status_code == 400

    ok = client.post(
        f"/api/v1/ambulance/requests/{req_id}/cancel/",
        {"cancellation_reason": "Patient arranged private transport"},
        format="json",
    )
    assert ok.status_code == 200
    assert ok.json()["data"]["status"] == EmergencyRequestStatus.CANCELLED
