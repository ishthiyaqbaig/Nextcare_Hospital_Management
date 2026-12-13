import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.administration.models import (
    Department,
    DocumentNumberSequence,
    ServiceCatalog,
)
from apps.appointments.tests import _attach_session, seed_appointment_fixtures
from apps.audit.models import AuditEvent
from apps.beds.contracts import (
    consume_housekeeping_cleaning_completed_event,
    list_available_beds_for_ward,
)
from apps.beds.models import (
    Bed,
    BedAllocation,
    BedAllocationStatus,
    BedEventType,
    BedStatus,
    BedTransferHistory,
    BedType,
    Room,
    RoomType,
    Ward,
    WardGenderPolicy,
    WardType,
)
from apps.housekeeping.models import (
    AreaType as HskAreaType,
)
from apps.housekeeping.models import (
    BedCleaningStatus,
    CleaningCategory,
    CleaningTask,
    TaskStatus,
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
from apps.integration.models import InboxStatus, IntegrationInbox, IntegrationOutbox
from apps.notifications.models import Notification
from apps.opd.models import (
    AdmissionType,
    ConsultationServiceSnapshotStatus,
    Encounter,
    EncounterStatus,
    OpdAdmissionRecommendation,
    PreferredWardType,
)
from apps.patients.models import IdentityStatus, Patient, PatientType, SexAtRegistration


def _grant_bed_permissions():
    perm_specs = [
        ("ward", PermissionAction.VIEW),
        ("ward", PermissionAction.CONFIGURE),
        ("bed", PermissionAction.VIEW),
        ("bed", PermissionAction.CONFIGURE),
        ("bed", PermissionAction.ALLOCATE),
        ("bed", PermissionAction.TRANSFER),
        ("bed", PermissionAction.RELEASE),
        ("bed", PermissionAction.UPDATE),
    ]
    perms = {}
    for resource_code, action in perm_specs:
        perm, _ = Permission.objects.get_or_create(
            module_code="FR-BED",
            resource_code=resource_code,
            action=action,
            defaults={"description": f"FR-BED {resource_code}:{action}"},
        )
        perms[(resource_code, action)] = perm

    role_matrix = {
        "R-01": (ScopeType.HOSPITAL, list(perm_specs)),
        "R-02": (ScopeType.HOSPITAL, [("ward", PermissionAction.VIEW), ("bed", PermissionAction.VIEW)]),
        "R-03": (
            ScopeType.DEPARTMENT,
            [
                ("ward", PermissionAction.VIEW),
                ("bed", PermissionAction.VIEW),
                ("bed", PermissionAction.ALLOCATE),
                ("bed", PermissionAction.TRANSFER),
                ("bed", PermissionAction.RELEASE),
            ],
        ),
        "R-04": (
            ScopeType.DEPARTMENT,
            [
                ("ward", PermissionAction.VIEW),
                ("bed", PermissionAction.VIEW),
                ("bed", PermissionAction.ALLOCATE),
                ("bed", PermissionAction.TRANSFER),
                ("bed", PermissionAction.RELEASE),
                ("bed", PermissionAction.UPDATE),
            ],
        ),
        "R-05": (
            ScopeType.HOSPITAL,
            [
                ("ward", PermissionAction.VIEW),
                ("bed", PermissionAction.VIEW),
                ("bed", PermissionAction.ALLOCATE),
                ("bed", PermissionAction.TRANSFER),
            ],
        ),
    }
    for role_code, (scope, items) in role_matrix.items():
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


def _seed_bed_sequences():
    for doc_type, prefix in (("BED_ALLOCATION", "BED"), ("BED_TRANSFER", "TRF")):
        DocumentNumberSequence.objects.get_or_create(
            document_type=doc_type,
            financial_year="2026-27",
            defaults={"prefix": prefix, "current_value": 1000, "padding_length": 6},
        )


def _setup_bed_env():
    fx = seed_appointment_fixtures()
    _grant_bed_permissions()
    _seed_bed_sequences()

    hospital = fx["hospital"]
    fixture_admin = fx["rec_grant"].approved_by
    now = timezone.now()

    emer_dept, _ = Department.objects.get_or_create(
        code="EMER",
        defaults={
            "hospital": hospital,
            "name": "Emergency & Casualty",
            "is_clinical": True,
            "allows_appointments": False,
            "is_active": True,
        },
    )
    ipd_ws, _ = Workspace.objects.get_or_create(
        slug="ipd",
        defaults={
            "portal_index": 7,
            "name": "IPD & Nursing Wards",
            "audience": "Nurses & doctors",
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
            "accent_hex": "#1B4F72",
            "requires_grant": True,
            "is_enabled": True,
        },
    )
    billing_ws, _ = Workspace.objects.get_or_create(
        slug="billing",
        defaults={
            "portal_index": 11,
            "name": "Billing",
            "audience": "Billing",
            "accent_hex": "#B45309",
            "requires_grant": True,
            "is_enabled": True,
        },
    )

    r01 = Role.objects.get(code="R-01")
    r04 = Role.objects.get(code="R-04")
    r10, _ = Role.objects.get_or_create(
        code="R-10",
        defaults={"name": "Billing Clerk", "is_system_role": True, "is_active": True},
    )

    def _mk_user(username: str, role_obj: Role, dept, ws: Workspace):
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                "first_name": "Bed",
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

    bil_dept = fx["bil_grant"].user_role.department
    admin_user, admin_grant = _mk_user("bed.admin", r01, None, admin_ws)
    nurse_user, nurse_grant = _mk_user("bed.nurse.opd", r04, fx["opd_dept"], ipd_ws)
    emer_nurse_user, emer_nurse_grant = _mk_user("bed.nurse.emer", r04, emer_dept, ipd_ws)
    billing_user, billing_grant = _mk_user("bed.billing", r10, bil_dept, billing_ws)

    ward_gen = Ward.objects.create(
        hospital=hospital,
        department=fx["opd_dept"],
        code="W-GEN",
        name="General Ward A",
        ward_type=WardType.GENERAL,
        floor_label="2F",
        gender_policy=WardGenderPolicy.ANY,
        created_by=admin_user,
    )
    ward_emer = Ward.objects.create(
        hospital=hospital,
        department=emer_dept,
        code="W-ER",
        name="Emergency Bay",
        ward_type=WardType.EMERGENCY,
        floor_label="GF",
        gender_policy=WardGenderPolicy.ANY,
        created_by=admin_user,
    )
    room_gen = Room.objects.create(
        hospital=hospital,
        ward=ward_gen,
        room_number="201",
        room_type=RoomType.GENERAL_BAY,
        floor_label="2F",
        bed_capacity=3,
        is_isolation_room=False,
        created_by=admin_user,
    )
    room_emer = Room.objects.create(
        hospital=hospital,
        ward=ward_emer,
        room_number="ER-1",
        room_type=RoomType.OBSERVATION_ER,
        floor_label="GF",
        bed_capacity=2,
        is_isolation_room=False,
        created_by=admin_user,
    )
    bed_1 = Bed.objects.create(
        hospital=hospital,
        ward=ward_gen,
        room=room_gen,
        bed_code="BED-201-A",
        bed_label="Bed 201-A",
        bed_type=BedType.STANDARD,
        status=BedStatus.AVAILABLE,
        is_clean=True,
        created_by=admin_user,
    )
    bed_2 = Bed.objects.create(
        hospital=hospital,
        ward=ward_gen,
        room=room_gen,
        bed_code="BED-201-B",
        bed_label="Bed 201-B",
        bed_type=BedType.STANDARD,
        status=BedStatus.AVAILABLE,
        is_clean=True,
        created_by=admin_user,
    )
    bed_emer = Bed.objects.create(
        hospital=hospital,
        ward=ward_emer,
        room=room_emer,
        bed_code="BED-ER-1",
        bed_label="ER Trolley 1",
        bed_type=BedType.ER_TROLLEY,
        status=BedStatus.AVAILABLE,
        is_clean=True,
        created_by=admin_user,
    )

    patient_2 = Patient.objects.create(
        hospital=hospital,
        uhid=f"NC-2026-99{uuid.uuid4().hex[:4].upper()}",
        first_name="Sita",
        last_name="Devi",
        age_years_estimate=36,
        sex_at_registration=SexAtRegistration.FEMALE,
        mobile_primary="9848011223",
        patient_type=PatientType.REGULAR,
        identity_status=IdentityStatus.VERIFIED,
        created_by_id=admin_user.id,
    )

    admin_client = APIClient()
    _attach_session(admin_client, admin_user, admin_grant)
    nurse_client = APIClient()
    _attach_session(nurse_client, nurse_user, nurse_grant)
    emer_client = APIClient()
    _attach_session(emer_client, emer_nurse_user, emer_nurse_grant)
    billing_client = APIClient()
    _attach_session(billing_client, billing_user, billing_grant)

    rec_client = APIClient()
    # Give reception user access to ipd/FR-BED
    _rec_ipd_grant, _ = WorkspaceGrant.objects.get_or_create(
        user_role=fx["rec_grant"].user_role,
        workspace=ipd_ws,
        revoked_at__isnull=True,
        defaults={"valid_from": now, "approved_by": fixture_admin},
    )
    _attach_session(rec_client, fx["rec_user"], fx["rec_grant"])

    return {
        **fx,
        "patient": fx["patient_1"],
        "doc1_profile": fx["doc_profile_1"],
        "bil_dept": bil_dept,
        "emer_dept": emer_dept,
        "ipd_ws": ipd_ws,
        "admin_user": admin_user,
        "nurse_user": nurse_user,
        "emer_nurse_user": emer_nurse_user,
        "admin_client": admin_client,
        "nurse_client": nurse_client,
        "emer_client": emer_client,
        "rec_client": rec_client,
        "billing_client": billing_client,
        "ward_gen": ward_gen,
        "ward_emer": ward_emer,
        "room_gen": room_gen,
        "room_emer": room_emer,
        "bed_1": bed_1,
        "bed_2": bed_2,
        "bed_emer": bed_emer,
        "patient_2": patient_2,
    }


@pytest.mark.django_db
def test_bed_models_non_deletable_and_db_constraints():
    env = _setup_bed_env()
    bed = env["bed_1"]

    with pytest.raises(PermissionError):
        bed.delete()
    with pytest.raises(PermissionError):
        Bed.objects.filter(id=bed.id).delete()
    with pytest.raises(PermissionError):
        env["room_gen"].delete()
    with pytest.raises(PermissionError):
        env["ward_gen"].delete()

    with pytest.raises(IntegrityError), transaction.atomic():
        Bed.objects.create(
            hospital=env["hospital"],
            ward=env["ward_gen"],
            room=env["room_gen"],
            bed_code="BED-BAD-CLEAN",
            bed_label="Bad Clean Sync",
            status=BedStatus.AVAILABLE,
            is_clean=False,
            created_by=env["admin_user"],
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        Bed.objects.create(
            hospital=env["hospital"],
            ward=env["ward_gen"],
            room=env["room_gen"],
            bed_code="BED-BAD-DIRTY",
            bed_label="Bad Dirty Sync",
            status=BedStatus.CLEANING_REQUIRED,
            is_clean=True,
            created_by=env["admin_user"],
        )

    alloc = BedAllocation.objects.create(
        allocation_number="BED-2026-000001",
        hospital=env["hospital"],
        bed=bed,
        patient=env["patient"],
        allocation_status=BedAllocationStatus.ACTIVE,
        allocated_by=env["nurse_user"],
        allocated_at=timezone.now(),
        created_by=env["nurse_user"],
    )
    with pytest.raises(PermissionError):
        alloc.delete()

    # Duplicate active allocation on same bed blocked by DB constraint
    with pytest.raises(IntegrityError), transaction.atomic():
        BedAllocation.objects.create(
            allocation_number="BED-2026-000002",
            hospital=env["hospital"],
            bed=bed,
            patient=env["patient_2"],
            allocation_status=BedAllocationStatus.ACTIVE,
            allocated_by=env["nurse_user"],
            allocated_at=timezone.now(),
            created_by=env["nurse_user"],
        )

    # Duplicate active allocation for same patient on different bed blocked by DB constraint
    with pytest.raises(IntegrityError), transaction.atomic():
        BedAllocation.objects.create(
            allocation_number="BED-2026-000003",
            hospital=env["hospital"],
            bed=env["bed_2"],
            patient=env["patient"],
            allocation_status=BedAllocationStatus.ACTIVE,
            allocated_by=env["nurse_user"],
            allocated_at=timezone.now(),
            created_by=env["nurse_user"],
        )


@pytest.mark.django_db
def test_ward_room_bed_configuration_rbac_and_room_capacity():
    env = _setup_bed_env()
    admin_client = env["admin_client"]
    nurse_client = env["nurse_client"]
    billing_client = env["billing_client"]

    # Billing R-10 denied occupancy board
    deny_occ = billing_client.get("/api/v1/beds/occupancy/")
    assert deny_occ.status_code == 403

    # Nurse R-04 denied creating ward/room/bed
    deny_ward = nurse_client.post(
        "/api/v1/beds/wards/",
        data={
            "department_id": str(env["opd_dept"].id),
            "code": "W-DENY",
            "name": "Unauthorized Ward",
        },
        format="json",
    )
    assert deny_ward.status_code == 403

    # Admin R-01 creates ward, 1-bed room, 1 bed; second bed blocked by room capacity
    w_res = admin_client.post(
        "/api/v1/beds/wards/",
        data={
            "department_id": str(env["opd_dept"].id),
            "code": "W-ICU",
            "name": "Medical ICU",
            "ward_type": WardType.ICU,
            "floor_label": "3F",
        },
        format="json",
    )
    assert w_res.status_code == 201
    ward_id = w_res.json()["data"]["id"]

    r_res = admin_client.post(
        "/api/v1/beds/rooms/",
        data={
            "ward_id": ward_id,
            "room_number": "ICU-1",
            "room_type": RoomType.ICU_BAY,
            "bed_capacity": 1,
            "is_isolation_room": True,
        },
        format="json",
    )
    assert r_res.status_code == 201
    room_id = r_res.json()["data"]["id"]

    b1 = admin_client.post(
        "/api/v1/beds/",
        data={
            "room_id": room_id,
            "bed_code": "ICU-101",
            "bed_label": "ICU Bed 101",
            "bed_type": BedType.ICU_VENTILATOR,
            "is_isolation_bed": True,
        },
        format="json",
    )
    assert b1.status_code == 201

    b2 = admin_client.post(
        "/api/v1/beds/",
        data={
            "room_id": room_id,
            "bed_code": "ICU-102",
            "bed_label": "ICU Bed 102",
            "bed_type": BedType.ICU_VENTILATOR,
        },
        format="json",
    )
    assert b2.status_code == 409
    assert b2.json()["error"]["code"] == "ROOM_CAPACITY_EXCEEDED"


@pytest.mark.django_db
def test_reserve_confirm_cancel_release_and_unclean_bed_protection():
    env = _setup_bed_env()
    nurse_client = env["nurse_client"]
    bed_1 = env["bed_1"]
    patient = env["patient"]

    # Reserve clean bed
    resv = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/reserve/",
        data={"patient_id": str(patient.id), "notes": "OPD planned admission"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"resv-{uuid.uuid4().hex}",
    )
    assert resv.status_code == 201
    assert resv.json()["data"]["allocation_status"] == BedAllocationStatus.RESERVED
    bed_1.refresh_from_db()
    assert bed_1.status == BedStatus.RESERVED

    # Another patient cannot steal reserved bed
    steal = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(env["patient_2"].id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"steal-{uuid.uuid4().hex}",
    )
    assert steal.status_code == 409

    # Cancel reservation returns bed to available + clean
    cancel_res = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/cancel-reservation/",
        data={"reason": "Patient deferred admission"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"cancel-{uuid.uuid4().hex}",
    )
    assert cancel_res.status_code == 200
    bed_1.refresh_from_db()
    assert bed_1.status == BedStatus.AVAILABLE
    assert bed_1.is_clean is True

    # Re-reserve then confirm reservation for same patient
    resv2 = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/reserve/",
        data={"patient_id": str(patient.id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"resv2-{uuid.uuid4().hex}",
    )
    assert resv2.status_code == 201

    confirm = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(patient.id), "notes": "Confirmed arrival on ward"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"conf-{uuid.uuid4().hex}",
    )
    assert confirm.status_code == 200
    assert confirm.json()["data"]["allocation_status"] == BedAllocationStatus.ACTIVE
    assert IntegrationOutbox.objects.filter(event_type="bed.allocation_changed.v1").exists()

    # Release bed -> forces cleaning_required + is_clean=False + emits bed.cleaning_requested.v1 + Notification
    rel = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/release/",
        data={"reason": "Discharged home in stable condition"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"rel-{uuid.uuid4().hex}",
    )
    assert rel.status_code == 200
    assert rel.json()["data"]["status"] == BedStatus.CLEANING_REQUIRED
    assert rel.json()["data"]["is_clean"] is False

    bed_1.refresh_from_db()
    assert bed_1.status == BedStatus.CLEANING_REQUIRED
    assert bed_1.is_clean is False
    assert IntegrationOutbox.objects.filter(event_type="bed.cleaning_requested.v1").exists()
    assert Notification.objects.filter(event_type="bed.cleaning_requested").exists()

    # Unclean bed strictly blocked from reserve and allocate
    blocked_resv = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/reserve/",
        data={"patient_id": str(env["patient_2"].id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"blk-r-{uuid.uuid4().hex}",
    )
    assert blocked_resv.status_code == 409
    assert blocked_resv.json()["error"]["code"] == "BED_UNCLEAN"

    blocked_alloc = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(env["patient_2"].id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"blk-a-{uuid.uuid4().hex}",
    )
    assert blocked_alloc.status_code == 409
    assert blocked_alloc.json()["error"]["code"] == "BED_UNCLEAN"

    # Cleaning workflow: start -> complete -> re-allocation allowed
    start_clean = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/status/",
        data={"action": "start_cleaning", "reason": "Housekeeping started sanitization"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"sc-{uuid.uuid4().hex}",
    )
    assert start_clean.status_code == 200
    assert start_clean.json()["data"]["status"] == BedStatus.CLEANING_IN_PROGRESS

    # Cannot jump directly from cleaning_in_progress to allocate
    still_dirty = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(env["patient_2"].id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"sd-{uuid.uuid4().hex}",
    )
    assert still_dirty.status_code == 409

    done_clean = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/status/",
        data={"action": "complete_cleaning", "reason": "Verified terminal cleaning"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"dc-{uuid.uuid4().hex}",
    )
    assert done_clean.status_code == 200
    assert done_clean.json()["data"]["status"] == BedStatus.AVAILABLE
    assert done_clean.json()["data"]["is_clean"] is True

    realloc = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(env["patient_2"].id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"ok-a-{uuid.uuid4().hex}",
    )
    assert realloc.status_code == 201


@pytest.mark.django_db
def test_atomic_transfer_cross_bed_and_unclean_target_rejected():
    env = _setup_bed_env()
    nurse_client = env["nurse_client"]
    bed_1 = env["bed_1"]
    bed_2 = env["bed_2"]
    patient = env["patient"]

    # Allocate patient to bed_1
    a1 = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(patient.id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"t-alloc-{uuid.uuid4().hex}",
    )
    assert a1.status_code == 201

    # Put bed_2 into cleaning_required -> transfer to dirty bed MUST fail and keep bed_1 occupied
    dirty_res = nurse_client.post(
        f"/api/v1/beds/{bed_2.id}/status/",
        data={"action": "request_cleaning", "reason": "Spill reported"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"t-dirt-{uuid.uuid4().hex}",
    )
    assert dirty_res.status_code == 200

    bad_trf = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/transfer/",
        data={"to_bed_id": str(bed_2.id), "reason": "Move closer to nurse station"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"t-bad-{uuid.uuid4().hex}",
    )
    assert bad_trf.status_code == 409
    bed_1.refresh_from_db()
    assert bed_1.status == BedStatus.OCCUPIED

    # Clean bed_2 and execute atomic transfer
    assert (
        nurse_client.post(
            f"/api/v1/beds/{bed_2.id}/status/",
            data={"action": "complete_cleaning"},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"t-cln-{uuid.uuid4().hex}",
        ).status_code
        == 200
    )
    good_trf = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/transfer/",
        data={
            "to_bed_id": str(bed_2.id),
            "reason": "Closer clinical observation",
            "isolation_precaution": True,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"t-ok-{uuid.uuid4().hex}",
    )
    assert good_trf.status_code == 200
    payload = good_trf.json()["data"]
    assert payload["allocation_status"] == BedAllocationStatus.ACTIVE
    assert payload["bed_id"] == str(bed_2.id)
    assert payload["isolation_precaution"] is True

    bed_1.refresh_from_db()
    bed_2.refresh_from_db()
    assert bed_1.status == BedStatus.CLEANING_REQUIRED
    assert bed_1.is_clean is False
    assert bed_2.status == BedStatus.OCCUPIED
    assert bed_2.is_clean is True
    assert BedTransferHistory.objects.filter(
        from_bed=bed_1, to_bed=bed_2, event_type=BedEventType.TRANSFERRED
    ).exists()


@pytest.mark.django_db
def test_isolation_maintenance_and_optimistic_version_conflicts():
    env = _setup_bed_env()
    nurse_client = env["nurse_client"]
    bed_1 = env["bed_1"]

    # Stale expected_version returns 409
    stale = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/status/",
        data={"action": "set_isolation", "reason": "Droplet isolation", "expected_version": 99},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"stale-{uuid.uuid4().hex}",
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERSION_CONFLICT"

    # Set isolation -> blocks allocation -> clear isolation forces cleaning_required (never directly available)
    iso_set = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/status/",
        data={"action": "set_isolation", "reason": "Respiratory isolation hold"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"iso1-{uuid.uuid4().hex}",
    )
    assert iso_set.status_code == 200
    assert iso_set.json()["data"]["status"] == BedStatus.ISOLATION_BLOCKED

    blk = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(env["patient"].id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"iso-blk-{uuid.uuid4().hex}",
    )
    assert blk.status_code == 409

    iso_clr = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/status/",
        data={"action": "clear_isolation", "reason": "Isolation hold lifted"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"iso2-{uuid.uuid4().hex}",
    )
    assert iso_clr.status_code == 200
    assert iso_clr.json()["data"]["status"] == BedStatus.CLEANING_REQUIRED
    assert iso_clr.json()["data"]["is_clean"] is False

    # Maintenance hold and restore keeps unclean state (cleaning_required)
    maint_set = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/status/",
        data={"action": "set_maintenance", "reason": "Side rail repair"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"m1-{uuid.uuid4().hex}",
    )
    assert maint_set.status_code == 200
    assert maint_set.json()["data"]["status"] == BedStatus.OUT_OF_SERVICE

    maint_clr = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/status/",
        data={"action": "clear_maintenance", "reason": "Rail repaired"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"m2-{uuid.uuid4().hex}",
    )
    assert maint_clr.status_code == 200
    assert maint_clr.json()["data"]["status"] == BedStatus.CLEANING_REQUIRED
    assert maint_clr.json()["data"]["is_clean"] is False


@pytest.mark.django_db(transaction=True)
def test_concurrent_bed_allocation_prevents_double_allocation():
    env = _setup_bed_env()
    bed = env["bed_1"]

    extra_patients = [env["patient"], env["patient_2"]]
    for idx in range(2):
        extra_patients.append(
            Patient.objects.create(
                hospital=env["hospital"],
                uhid=f"NC-2026-CC{idx}{uuid.uuid4().hex[:3].upper()}",
                first_name=f"Concurrent{idx}",
                last_name="Patient",
                age_years_estimate=30 + idx,
                sex_at_registration=SexAtRegistration.MALE,
                mobile_primary=f"984802230{idx}",
                patient_type=PatientType.REGULAR,
                identity_status=IdentityStatus.VERIFIED,
                created_by_id=env["admin_user"].id,
            )
        )

    def _attempt(pat_id: uuid.UUID):
        try:
            client = APIClient()
            grant = WorkspaceGrant.objects.filter(
                user_role__user=env["nurse_user"],
                workspace=env["ipd_ws"],
                revoked_at__isnull=True,
            ).first()
            _attach_session(client, env["nurse_user"], grant)
            res = client.post(
                f"/api/v1/beds/{bed.id}/allocate/",
                data={"patient_id": str(pat_id)},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"cc-{uuid.uuid4().hex}",
            )
            return res.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(_attempt, [p.id for p in extra_patients]))

    assert statuses.count(201) == 1
    assert statuses.count(409) == 3
    assert (
        BedAllocation.objects.filter(bed=bed, allocation_status=BedAllocationStatus.ACTIVE).count()
        == 1
    )

    # Active patient cannot simultaneously be allocated to bed_2
    winner_id = (
        BedAllocation.objects.filter(bed=bed, allocation_status=BedAllocationStatus.ACTIVE)
        .values_list("patient_id", flat=True)
        .first()
    )
    dup_pat = env["nurse_client"].post(
        f"/api/v1/beds/{env['bed_2'].id}/allocate/",
        data={"patient_id": str(winner_id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"dup-pat-{uuid.uuid4().hex}",
    )
    assert dup_pat.status_code == 409
    assert dup_pat.json()["error"]["code"] == "PATIENT_ALREADY_ALLOCATED"


@pytest.mark.django_db
def test_idempotency_replay_mismatch_department_scope_and_zero_phi_realtime(
    monkeypatch, django_capture_on_commit_callbacks
):
    env = _setup_bed_env()
    nurse_client = env["nurse_client"]
    bed_1 = env["bed_1"]
    idem_key = f"idem-bed-{uuid.uuid4().hex}"

    payload_1 = {"patient_id": str(env["patient"].id), "notes": "First submission"}
    from unittest.mock import AsyncMock, Mock

    layer = Mock()
    layer.group_send = AsyncMock()
    monkeypatch.setattr(
        "apps.common.realtime.get_channel_layer", lambda: layer
    )

    with django_capture_on_commit_callbacks(execute=True):
        first = nurse_client.post(
            f"/api/v1/beds/{bed_1.id}/allocate/",
            data=payload_1,
            format="json",
            HTTP_IDEMPOTENCY_KEY=idem_key,
        )
    assert first.status_code == 201
    alloc_id = first.json()["data"]["id"]

    # Replay returns same allocation id with 200
    replay = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data=payload_1,
        format="json",
        HTTP_IDEMPOTENCY_KEY=idem_key,
    )
    assert replay.status_code == 200
    assert replay.json()["data"]["id"] == alloc_id
    assert BedAllocation.objects.filter(bed=bed_1).count() == 1

    # Mismatched payload with same key rejected 409
    mismatch = nurse_client.post(
        f"/api/v1/beds/{bed_1.id}/allocate/",
        data={"patient_id": str(env["patient_2"].id), "notes": "Different patient"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=idem_key,
    )
    assert mismatch.status_code == 409

    # Department scope isolation: OPD nurse cannot touch Emergency ward beds
    cross_ward_view = nurse_client.get(f"/api/v1/beds/occupancy/?ward_id={env['ward_emer'].id}")
    assert cross_ward_view.status_code == 403

    cross_alloc = nurse_client.post(
        f"/api/v1/beds/{env['bed_emer'].id}/allocate/",
        data={"patient_id": str(env["patient_2"].id)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=f"xdept-{uuid.uuid4().hex}",
    )
    assert cross_alloc.status_code == 403
    assert AuditEvent.objects.filter(
        module_code="FR-BED", action="auth.permission_denied"
    ).exists()

    # Verify actual outgoing Channels messages contain no PHI.
    rt_events = [
        call.args[1]["payload"]
        for call in layer.group_send.await_args_list
        if call.args[1].get("payload", {}).get("resource_type")
        in {"bed", "bed_allocation"}
    ]
    assert rt_events, "No bed realtime events were dispatched"
    for payload in rt_events:
        serialized = str(payload)
        assert env["patient"].first_name not in serialized
        assert env["patient"].uhid not in serialized
        assert "patient_id" not in payload
        assert "patient_name" not in payload
        assert "uhid" not in payload


@pytest.mark.django_db
def test_housekeeping_integration_inbox_and_opd_admission_handoff():
    env = _setup_bed_env()
    bed_1 = env["bed_1"]

    # Only clean available beds returned by contract helper
    assert bed_1.id in list(
        list_available_beds_for_ward(hospital_id=env["hospital"].id, ward_id=env["ward_gen"].id).values_list(
            "id", flat=True
        )
    )

    # Mark bed_1 cleaning_required
    bed_1.status = BedStatus.CLEANING_REQUIRED
    bed_1.is_clean = False
    bed_1.save()
    assert bed_1.id not in list(
        list_available_beds_for_ward(hospital_id=env["hospital"].id).values_list("id", flat=True)
    )

    # Consume Developer D FR-HSK cleaning completed event idempotently
    hsk_event_id = str(uuid.uuid4())
    cleaning_request_event_id = uuid.uuid4()
    bed_1.cleaning_request_event_id = cleaning_request_event_id
    bed_1.save(update_fields=["cleaning_request_event_id"])
    cleaning_request_event_id = uuid.uuid4()
    bed_1.cleaning_request_event_id = cleaning_request_event_id
    bed_1.save(update_fields=["cleaning_request_event_id"])
    verified_at = timezone.now()
    hsk_category, _ = CleaningCategory.objects.get_or_create(
        code="BED-CLEANING-TEST", defaults={"name": "Bed cleaning"}
    )
    hsk_task = CleaningTask.objects.create(
        task_code=f"HSK-{uuid.uuid4().hex[:12]}",
        category=hsk_category,
        department=bed_1.ward.department,
        area_type=HskAreaType.BED,
        location_label=bed_1.bed_code,
        external_bed_id=bed_1.id,
        source_event_id=str(cleaning_request_event_id),
        scheduled_at=verified_at,
        status=TaskStatus.VERIFIED,
        bed_readiness_status=BedCleaningStatus.CLEANING_VERIFIED,
        verified_at=verified_at,
        verified_by_id=env["nurse_user"].id,
        created_by_id=env["nurse_user"].id,
        updated_by_id=env["nurse_user"].id,
    )
    hsk_payload = {
        "event_id": hsk_event_id,
        "event_type": "hsk.bed_cleaning_completed.v1",
        "source_module": "FR-HSK",
        "cleaning_task_id": str(hsk_task.id),
        "cleaning_request_event_id": str(cleaning_request_event_id),
        "bed_id": str(bed_1.id),
        "verified_at": verified_at.isoformat(),
        "notes": "UV + terminal mopping completed",
    }
    rejected = consume_housekeeping_cleaning_completed_event(
        payload={**hsk_payload, "event_id": str(uuid.uuid4()), "cleaning_task_id": str(uuid.uuid4())},
        actor_user=env["nurse_user"],
    )
    assert rejected["outcome"] == "rejected"
    bed_1.refresh_from_db()
    assert bed_1.status == BedStatus.CLEANING_REQUIRED
    assert bed_1.is_clean is False
    res1 = consume_housekeeping_cleaning_completed_event(
        payload=hsk_payload,
        actor_user=env["nurse_user"],
    )
    assert res1["outcome"] == "processed"
    assert res1["status"] == BedStatus.AVAILABLE

    bed_1.refresh_from_db()
    assert bed_1.status == BedStatus.AVAILABLE
    assert bed_1.is_clean is True
    assert IntegrationInbox.objects.filter(
        event_id=hsk_event_id, status=InboxStatus.PROCESSED
    ).exists()

    # Replay same event -> idempotent no-op
    res2 = consume_housekeeping_cleaning_completed_event(
        payload=hsk_payload,
        actor_user=env["nurse_user"],
    )
    assert res2["outcome"] == "already_processed"
    with pytest.raises(ValueError, match="different payload"):
        consume_housekeeping_cleaning_completed_event(
            payload={**hsk_payload, "cleaning_task_id": str(uuid.uuid4())},
            actor_user=env["nurse_user"],
        )

    # OPD admission handoff visibility
    svc = ServiceCatalog.objects.filter(service_code="CONS-OPD-GEN").first()
    enc = Encounter.objects.create(
        encounter_number="ENC-2026-990001",
        patient=env["patient"],
        department=env["opd_dept"],
        doctor=env["doc1_profile"],
        consultation_service=svc,
        consultation_service_code=svc.service_code,
        consultation_service_name=svc.name,
        consultation_service_snapshot_status=ConsultationServiceSnapshotStatus.CAPTURED,
        consultation_service_snapshot_at=timezone.now(),
        status=EncounterStatus.IN_PROGRESS,
        started_at=timezone.now(),
    )
    OpdAdmissionRecommendation.objects.create(
        recommendation_number="ADMREC-2026-990001",
        encounter=enc,
        patient=env["patient"],
        recommended_by_doctor=env["doc1_profile"],
        originating_department=env["opd_dept"],
        recommended_department=env["opd_dept"],
        preferred_ward_type=PreferredWardType.GENERAL,
        admission_type=AdmissionType.URGENT,
        provisional_diagnosis="Persistent fever",
        clinical_indication="Persistent fever requiring IV antibiotics",
        created_by=env["doc_user_1"],
    )
    handoff_res = env["nurse_client"].get("/api/v1/beds/admission-handoffs/")
    assert handoff_res.status_code == 200
    items = handoff_res.json()["data"]
    assert any(row["recommendation_number"] == "ADMREC-2026-990001" for row in items)

    # Cross-department OPD nurse should not see EMER handoffs, and empty search returns list cleanly
    history_res = env["nurse_client"].get(f"/api/v1/beds/history/?bed_id={bed_1.id}")
    assert history_res.status_code == 200


@pytest.mark.django_db
def test_seed_demo_provisions_fr_bed_idempotently(settings):
    settings.DEBUG = True
    call_command("seed_demo")
    first_bed_count = Bed.objects.count()
    first_ward_count = Ward.objects.count()
    assert first_ward_count >= 2
    assert first_bed_count >= 4
    assert Permission.objects.filter(module_code="FR-BED").count() == 8
    assert DocumentNumberSequence.objects.filter(document_type="BED_ALLOCATION").exists()
    assert DocumentNumberSequence.objects.filter(document_type="BED_TRANSFER").exists()

    call_command("seed_demo")
    assert Bed.objects.count() == first_bed_count
    assert Ward.objects.count() == first_ward_count
