import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Avg, Count, F, Q, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.administration.services import allocate_sequence_number
from apps.assets.models import AssetStatus, WorkOrderStatus
from apps.attendance.models import ShiftAssignment, ShiftAssignmentStatus
from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.hr.models import Employee, EmploymentStatus
from apps.iam.models import PermissionAction
from apps.iam.services import has_scoped_permission
from apps.notifications.models import NotificationPriority
from apps.notifications.services import try_notify_scoped_recipients

from .models import (
    AmbulanceComplianceDocument,
    AmbulanceDispatch,
    AmbulanceDriverProfile,
    AmbulanceLocationUpdate,
    AmbulanceMaintenanceLog,
    AmbulanceMaintenanceStatus,
    AmbulanceStatus,
    AmbulanceTrip,
    AmbulanceVehicle,
    ComplianceDocumentStatus,
    DispatchStatus,
    DriverDutyStatus,
    EmergencyRequestStatus,
    EmergencyTransportRequest,
    FuelExpenseRecord,
    PatientTransportRecord,
    RequestPriority,
    TripStatus,
)

ACTIVE_TRIP_STATUSES = {
    TripStatus.SCHEDULED,
    TripStatus.EN_ROUTE_PICKUP,
    TripStatus.AT_PICKUP,
    TripStatus.IN_TRANSIT,
    TripStatus.ARRIVED_DESTINATION,
}

BLOCKING_ASSET_STATUSES = {
    AssetStatus.UNDER_MAINTENANCE,
    AssetStatus.UNDER_REPAIR,
    AssetStatus.OUT_OF_SERVICE,
    AssetStatus.TEMPORARILY_UNAVAILABLE,
    AssetStatus.QUARANTINED,
    AssetStatus.RETIRED,
    AssetStatus.DISPOSED,
}

OPEN_MAINTENANCE_STATUSES = {
    AmbulanceMaintenanceStatus.SCHEDULED,
    AmbulanceMaintenanceStatus.IN_PROGRESS,
    AmbulanceMaintenanceStatus.PENDING_INSPECTION,
    AmbulanceMaintenanceStatus.UNAVAILABLE,
}

OPEN_WORK_ORDER_STATUSES = {
    WorkOrderStatus.OPEN,
    WorkOrderStatus.IN_PROGRESS,
    WorkOrderStatus.AWAITING_PARTS,
}

ALLOWED_TRIP_TRANSITIONS: dict[str, set[str]] = {
    TripStatus.SCHEDULED: {
        TripStatus.EN_ROUTE_PICKUP,
        TripStatus.AT_PICKUP,
        TripStatus.IN_TRANSIT,
        TripStatus.INTERRUPTED,
        TripStatus.CANCELLED,
    },
    TripStatus.EN_ROUTE_PICKUP: {
        TripStatus.AT_PICKUP,
        TripStatus.IN_TRANSIT,
        TripStatus.INTERRUPTED,
        TripStatus.CANCELLED,
    },
    TripStatus.AT_PICKUP: {
        TripStatus.IN_TRANSIT,
        TripStatus.INTERRUPTED,
        TripStatus.CANCELLED,
    },
    TripStatus.IN_TRANSIT: {
        TripStatus.ARRIVED_DESTINATION,
        TripStatus.COMPLETED,
        TripStatus.INTERRUPTED,
        TripStatus.CANCELLED,
    },
    TripStatus.ARRIVED_DESTINATION: {
        TripStatus.COMPLETED,
        TripStatus.INTERRUPTED,
    },
    TripStatus.INTERRUPTED: {
        TripStatus.EN_ROUTE_PICKUP,
        TripStatus.IN_TRANSIT,
        TripStatus.COMPLETED,
        TripStatus.CANCELLED,
    },
    TripStatus.COMPLETED: set(),
    TripStatus.CANCELLED: set(),
}


def full_clean_drf(instance):
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(
            exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
        ) from exc


def _audit(
    *,
    request,
    user,
    action: str,
    resource_type: str,
    resource_id: str,
    outcome: str = AuditOutcome.SUCCESS,
    metadata: dict | None = None,
) -> None:
    record_audit_event(
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        outcome=outcome,
        actor_user=user,
        request=request,
        module_code="FR-AMB",
        after_snapshot=metadata or {},
    )


def _notify_facilities(
    *,
    event_type: str,
    event_key: str,
    title: str,
    message: str,
    resource_type: str,
    resource_id,
    priority: str = NotificationPriority.NORMAL,
    user=None,
) -> None:
    try_notify_scoped_recipients(
        workspace_slug="facilities",
        event_type=event_type,
        event_key=event_key,
        title=title,
        message=message,
        resource_type=resource_type,
        resource_id=resource_id,
        module_code="FR-AMB",
        priority=priority,
        action_path="/portal/facilities",
        created_by=user,
    )


@transaction.atomic
def register_ambulance(*, data: dict, user, request=None) -> AmbulanceVehicle:
    reg_no = (data.get("registration_number") or "").strip()
    if not reg_no:
        raise ValidationError({"registration_number": "Registration number is required."})
    if AmbulanceVehicle.objects.filter(registration_number__iexact=reg_no).exists():
        raise ValidationError(
            {"registration_number": f"Ambulance with registration '{reg_no}' already exists."}
        )

    asset = data.get("asset")
    if asset is not None and asset.operational_status in {AssetStatus.RETIRED, AssetStatus.DISPOSED}:
        raise ValidationError({"asset": "Retired or disposed assets cannot be registered as ambulances."})

    code = (data.get("ambulance_code") or "").strip() or allocate_sequence_number("AMB")[0]
    vehicle = AmbulanceVehicle(
        ambulance_code=code,
        registration_number=reg_no.upper(),
        asset=asset,
        category=data["category"],
        make=data.get("make", ""),
        model_name=data.get("model_name", ""),
        vehicle_type=data.get("vehicle_type", ""),
        manufacturing_year=data.get("manufacturing_year"),
        registration_date=data.get("registration_date"),
        capacity=data.get("capacity", 1),
        status=data.get("status", AmbulanceStatus.AVAILABLE),
        last_known_location=data.get("last_known_location", ""),
        current_odometer=data.get("current_odometer", 0),
        is_active=data.get("is_active", True),
        remarks=data.get("remarks", ""),
        created_by_id=getattr(user, "id", None),
        updated_by_id=getattr(user, "id", None),
    )
    full_clean_drf(vehicle)
    vehicle.save()
    _audit(
        request=request,
        user=user,
        action="AMBULANCE_REGISTERED",
        resource_type="ambulance_vehicle",
        resource_id=str(vehicle.id),
        metadata={"ambulance_code": vehicle.ambulance_code, "registration_number": vehicle.registration_number},
    )
    return vehicle


def validate_driver_eligibility(driver: AmbulanceDriverProfile, check_date=None) -> None:
    today = check_date or timezone.localdate()
    if not driver.is_active:
        raise ValidationError({"driver_id": "Selected driver profile is inactive."})
    if driver.employee.employment_status != EmploymentStatus.ACTIVE:
        raise ValidationError({"driver_id": "Driver employee record is not active in HR."})
    if driver.licence_expiry_date < today:
        raise ValidationError(
            {"driver_id": f"Driver licence expired on {driver.licence_expiry_date.isoformat()}."}
        )
    if driver.duty_status != DriverDutyStatus.AVAILABLE:
        raise ValidationError(
            {"driver_id": f"Driver is currently '{driver.duty_status}' and unavailable for dispatch."}
        )
    # Check active shift assignment if attendance shifts are configured for this driver
    has_any_shift = ShiftAssignment.objects.filter(
        employee=driver.employee, status=ShiftAssignmentStatus.ACTIVE
    ).exists()
    if has_any_shift:
        on_shift_today = (
            ShiftAssignment.objects.filter(
                employee=driver.employee,
                status=ShiftAssignmentStatus.ACTIVE,
                effective_from__lte=today,
            )
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today))
            .exists()
        )
        if not on_shift_today:
            raise ValidationError(
                {"driver_id": "Driver does not have an active shift assignment for today."}
            )


def validate_ambulance_dispatch_eligibility(ambulance: AmbulanceVehicle, check_date=None) -> None:
    today = check_date or timezone.localdate()
    if not ambulance.is_active:
        raise ValidationError({"ambulance_id": "Ambulance is inactive."})
    if ambulance.status != AmbulanceStatus.AVAILABLE:
        raise ValidationError(
            {"ambulance_id": f"Ambulance is currently '{ambulance.status}' and cannot be dispatched."}
        )
    if ambulance.asset and ambulance.asset.operational_status in BLOCKING_ASSET_STATUSES:
        raise ValidationError(
            {"ambulance_id": f"Linked asset status '{ambulance.asset.operational_status}' blocks dispatch."}
        )
    if AmbulanceMaintenanceLog.objects.filter(
        ambulance=ambulance, status__in=OPEN_MAINTENANCE_STATUSES
    ).exists():
        raise ValidationError({"ambulance_id": "Ambulance has open maintenance or pending inspection."})
    if ambulance.maintenance_logs.filter(work_order__status__in=OPEN_WORK_ORDER_STATUSES).exists():
        raise ValidationError({"ambulance_id": "Ambulance has an open Asset Management work order."})
    if AmbulanceTrip.objects.filter(ambulance=ambulance, status__in=ACTIVE_TRIP_STATUSES).exists():
        raise ValidationError({"ambulance_id": "Ambulance already has an active overlapping trip."})

    expired_docs = ambulance.compliance_documents.filter(
        is_mandatory=True, expiry_date__lt=today
    ).exclude(status=ComplianceDocumentStatus.RENEWED)
    if expired_docs.exists():
        doc_types = ", ".join(expired_docs.values_list("document_type", flat=True))
        raise ValidationError(
            {"ambulance_id": f"Mandatory vehicle documents expired: {doc_types}."}
        )


@transaction.atomic
def create_emergency_request(*, data: dict, user, request=None) -> EmergencyTransportRequest:
    er_visit = None
    if data.get("source_emergency_visit_id"):
        from apps.emergency.models import ACTIVE_ER_VISIT_STATUSES, EmergencyVisit
        from apps.patients.models import IdentityStatus

        grant = getattr(request, "active_grant", None)
        if not (
            has_scoped_permission(user=user, grant=grant, module_code="FR-ER", resource_code="visit", action=PermissionAction.UPDATE)
            and has_scoped_permission(user=user, grant=grant, module_code="FR-AMB", resource_code="request", action=PermissionAction.CREATE)
        ):
            raise ValidationError("Authorized FR-ER and FR-AMB grants are required to request linked transport.")
        er_visit = (
            EmergencyVisit.objects.select_for_update()
            .select_related("patient", "hospital")
            .filter(id=data["source_emergency_visit_id"])
            .first()
        )
        if (
            er_visit is None
            or er_visit.status not in ACTIVE_ER_VISIT_STATUSES
            or er_visit.patient.identity_status != IdentityStatus.VERIFIED
            or er_visit.patient.merged_into_patient_id is not None
        ):
            raise ValidationError("A current ER visit with verified canonical patient identity is required.")
        existing = EmergencyTransportRequest.objects.select_for_update().filter(source_emergency_visit=er_visit).first()
        if existing is not None:
            replay_matches = (
                existing.destination == data["destination"]
                and existing.pickup_location == data["pickup_location"]
                and existing.contact_person == data["contact_person"]
                and existing.contact_number == data["contact_number"]
                and existing.emergency_description == data.get("emergency_description", "")
                and existing.priority == data.get("priority", RequestPriority.HIGH)
                and existing.required_category_id == getattr(data.get("required_category"), "id", None)
                and existing.required_medical_support == data.get("required_medical_support", "")
                and existing.patient_id == er_visit.patient_id
            )
            if not replay_matches:
                raise ValidationError("ER transport replay conflicts with the existing request.")
            return existing

    req = EmergencyTransportRequest(
        request_number=allocate_sequence_number("AMB-REQ")[0],
        source=data.get("source", "emergency_dept"),
        patient=er_visit.patient if er_visit else data.get("patient"),
        source_emergency_visit=er_visit,
        patient_name=data.get("patient_name", ""),
        contact_person=data["contact_person"],
        contact_number=data["contact_number"],
        pickup_location=data["pickup_location"],
        destination=data["destination"],
        emergency_description=data.get("emergency_description", ""),
        priority=data.get("priority", RequestPriority.HIGH),
        required_category=data.get("required_category"),
        required_medical_support=data.get("required_medical_support", ""),
        requested_by_id=getattr(user, "id", None),
        status=EmergencyRequestStatus.NEW,
        created_by_id=getattr(user, "id", None),
        updated_by_id=getattr(user, "id", None),
    )
    full_clean_drf(req)
    req.save()
    _audit(
        request=request,
        user=user,
        action="EMERGENCY_REQUEST_CREATED",
        resource_type="emergency_request",
        resource_id=str(req.id),
        metadata={"request_number": req.request_number, "priority": req.priority},
    )
    _notify_facilities(
        event_type="amb.request_created",
        event_key=f"amb-req-{req.id}",
        title=f"Emergency Request {req.request_number}",
        message=f"Priority {req.priority.upper()} ambulance request created for {req.pickup_location}.",
        resource_type="emergency_request",
        resource_id=req.id,
        priority=(
            NotificationPriority.URGENT
            if req.priority == RequestPriority.CRITICAL
            else NotificationPriority.HIGH
        ),
        user=user,
    )
    return req


@transaction.atomic
def confirm_patient_handover(*, transport_id, user, request=None) -> PatientTransportRecord:
    record = (
        PatientTransportRecord.objects.select_for_update()
        .select_related("patient", "emergency_request__source_emergency_visit", "trip")
        .filter(pk=transport_id)
        .first()
    )
    if record is None or record.emergency_request_id is None:
        raise ValidationError("A linked ambulance transport record is required.")
    if record.emergency_request.source_emergency_visit_id is None:
        raise ValidationError("Transport is not linked to an ER visit.")
    er_visit = record.emergency_request.source_emergency_visit
    if (
        er_visit is None
        or record.patient_id != er_visit.patient_id
        or record.trip_id is None
        or record.trip.dispatch.emergency_request_id != record.emergency_request_id
        or record.trip.status != TripStatus.COMPLETED
    ):
        raise ValidationError("Completed transport and matching ER patient identity are required for handover.")
    grant = getattr(request, "active_grant", None)
    if not has_scoped_permission(
        user=user,
        grant=grant,
        module_code="FR-ER",
        resource_code="visit",
        action=PermissionAction.UPDATE,
    ):
        raise ValidationError("An authorized FR-ER handover grant is required.")
    trip = AmbulanceTrip.objects.select_for_update().get(pk=record.trip_id)
    if PatientTransportRecord.objects.filter(trip=trip, handover_confirmed=True).exclude(pk=record.pk).exists():
        raise ValidationError("Another transport record has already confirmed this trip handover.")
    if record.handover_confirmed:
        return record
    record.handover_confirmed = True
    record.handover_confirmed_by_id = user.id
    record.handover_confirmed_at = timezone.now()
    record.updated_by_id = user.id
    record.save(update_fields=["handover_confirmed", "handover_confirmed_by_id", "handover_confirmed_at", "updated_by_id", "updated_at"])
    _audit(request=request, user=user, action="AMBULANCE_PATIENT_HANDOVER_CONFIRMED", resource_type="patient_transport", resource_id=str(record.id), metadata={"emergency_visit_id": str(er_visit.id), "trip_id": str(trip.id)})
    return record


@transaction.atomic
def cancel_emergency_request(
    *, req: EmergencyTransportRequest, reason: str, user, request=None
) -> EmergencyTransportRequest:
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"cancellation_reason": "Cancellation reason is required."})
    if req.status in {EmergencyRequestStatus.COMPLETED, EmergencyRequestStatus.CANCELLED}:
        raise ValidationError({"status": f"Cannot cancel request in '{req.status}' status."})

    req.status = EmergencyRequestStatus.CANCELLED
    req.cancellation_reason = clean_reason
    req.cancelled_at = timezone.now()
    req.updated_by_id = getattr(user, "id", None)
    req.save(update_fields=["status", "cancellation_reason", "cancelled_at", "updated_by_id", "updated_at"])
    _audit(
        request=request,
        user=user,
        action="EMERGENCY_REQUEST_CANCELLED",
        resource_type="emergency_request",
        resource_id=str(req.id),
        metadata={"request_number": req.request_number, "reason": clean_reason},
    )
    return req


@transaction.atomic
def dispatch_ambulance(
    *,
    emergency_request_id,
    ambulance_id,
    driver_id,
    supporting_staff_ids: list | None = None,
    notes: str = "",
    start_odometer: int | None = None,
    user,
    request=None,
) -> AmbulanceDispatch:
    # Lock request, ambulance, and driver rows to prevent concurrent double-dispatch
    req = (
        EmergencyTransportRequest.objects.select_for_update()
        .filter(pk=emergency_request_id)
        .first()
    )
    if req is None:
        raise ValidationError({"emergency_request_id": "Emergency request not found."})
    if req.status in {
        EmergencyRequestStatus.DISPATCHED,
        EmergencyRequestStatus.IN_PROGRESS,
        EmergencyRequestStatus.COMPLETED,
        EmergencyRequestStatus.CANCELLED,
    }:
        raise ValidationError({"emergency_request_id": f"Request is already '{req.status}'."})
    if hasattr(req, "dispatch"):
        raise ValidationError({"emergency_request_id": "Emergency request already has a dispatch."})

    ambulance = AmbulanceVehicle.objects.select_for_update().filter(pk=ambulance_id).first()
    if ambulance is None:
        raise ValidationError({"ambulance_id": "Ambulance not found."})

    driver = (
        AmbulanceDriverProfile.objects.select_for_update()
        .select_related("employee")
        .filter(pk=driver_id)
        .first()
    )
    if driver is None:
        raise ValidationError({"driver_id": "Driver profile not found."})

    if req.required_category_id and ambulance.category_id != req.required_category_id:
        raise ValidationError(
            {"ambulance_id": "Selected ambulance does not match the required ambulance category."}
        )

    validate_ambulance_dispatch_eligibility(ambulance)
    validate_driver_eligibility(driver)

    if AmbulanceTrip.objects.filter(driver=driver, status__in=ACTIVE_TRIP_STATUSES).exists():
        raise ValidationError({"driver_id": "Driver already has an active overlapping trip."})

    staff_ids = supporting_staff_ids or []
    staff_qs = list(Employee.objects.filter(id__in=staff_ids))
    if len(staff_qs) != len(set(staff_ids)):
        raise ValidationError({"supporting_staff_ids": "One or more supporting staff employees not found."})
    for emp in staff_qs:
        if emp.employment_status != EmploymentStatus.ACTIVE:
            raise ValidationError(
                {"supporting_staff_ids": f"Supporting staff {emp.employee_code} is not active."}
            )
    if len(staff_qs) < ambulance.category.min_staff_count:
        raise ValidationError(
            {
                "supporting_staff_ids": (
                    f"Category '{ambulance.category.name}' requires at least "
                    f"{ambulance.category.min_staff_count} supporting staff member(s)."
                )
            }
        )

    now = timezone.now()
    dispatch = AmbulanceDispatch.objects.create(
        dispatch_number=allocate_sequence_number("AMB-DSP")[0],
        emergency_request=req,
        ambulance=ambulance,
        driver=driver,
        dispatcher_id=getattr(user, "id", None),
        dispatched_at=now,
        priority=req.priority,
        notes=notes,
        status=DispatchStatus.DISPATCHED,
        created_by_id=getattr(user, "id", None),
        updated_by_id=getattr(user, "id", None),
    )
    if staff_qs:
        dispatch.supporting_staff.set(staff_qs)

    trip_odo = start_odometer if start_odometer is not None else ambulance.current_odometer
    trip = AmbulanceTrip.objects.create(
        trip_number=allocate_sequence_number("AMB-TRP")[0],
        dispatch=dispatch,
        ambulance=ambulance,
        driver=driver,
        patient=req.patient,
        pickup_location=req.pickup_location,
        destination=req.destination,
        status=TripStatus.SCHEDULED,
        dispatched_at=now,
        start_odometer=trip_odo,
        created_by_id=getattr(user, "id", None),
        updated_by_id=getattr(user, "id", None),
    )

    ambulance.status = AmbulanceStatus.DISPATCHED
    ambulance.updated_by_id = getattr(user, "id", None)
    ambulance.save(update_fields=["status", "updated_by_id", "updated_at"])

    driver.duty_status = DriverDutyStatus.ASSIGNED
    driver.assigned_ambulance = ambulance
    driver.updated_by_id = getattr(user, "id", None)
    driver.save(update_fields=["duty_status", "assigned_ambulance", "updated_by_id", "updated_at"])

    req.status = EmergencyRequestStatus.DISPATCHED
    req.assigned_dispatcher_id = getattr(user, "id", None)
    req.updated_by_id = getattr(user, "id", None)
    req.save(update_fields=["status", "assigned_dispatcher_id", "updated_by_id", "updated_at"])

    _audit(
        request=request,
        user=user,
        action="AMBULANCE_DISPATCHED",
        resource_type="ambulance_dispatch",
        resource_id=str(dispatch.id),
        metadata={
            "dispatch_number": dispatch.dispatch_number,
            "trip_number": trip.trip_number,
            "ambulance_code": ambulance.ambulance_code,
            "driver_employee_code": driver.employee.employee_code,
        },
    )
    _notify_facilities(
        event_type="amb.dispatched",
        event_key=f"amb-dsp-{dispatch.id}",
        title=f"Ambulance {ambulance.ambulance_code} Dispatched",
        message=f"Dispatch {dispatch.dispatch_number} assigned to {req.request_number}.",
        resource_type="ambulance_dispatch",
        resource_id=dispatch.id,
        priority=NotificationPriority.HIGH,
        user=user,
    )
    return dispatch


@transaction.atomic
def transition_trip_status(
    *,
    trip: AmbulanceTrip,
    new_status: str,
    end_odometer: int | None = None,
    start_odometer: int | None = None,
    reason: str = "",
    remarks: str = "",
    user,
    request=None,
) -> AmbulanceTrip:
    trip = (
        AmbulanceTrip.objects.select_for_update()
        .select_related("ambulance", "driver", "dispatch__emergency_request")
        .get(pk=trip.pk)
    )
    allowed = ALLOWED_TRIP_TRANSITIONS.get(trip.status, set())
    if new_status not in allowed:
        raise ValidationError(
            {"status": f"Invalid trip transition from '{trip.status}' to '{new_status}'."}
        )

    if start_odometer is not None:
        trip.start_odometer = start_odometer

    now = timezone.now()
    if new_status == TripStatus.AT_PICKUP and trip.pickup_at is None or new_status == TripStatus.IN_TRANSIT and trip.pickup_at is None:
        trip.pickup_at = now
    elif new_status == TripStatus.ARRIVED_DESTINATION and trip.arrived_at is None:
        trip.arrived_at = now
    elif new_status == TripStatus.COMPLETED:
        if end_odometer is not None:
            if trip.start_odometer is not None and end_odometer < trip.start_odometer:
                raise ValidationError(
                    {"end_odometer": "Ending odometer cannot be less than starting odometer."}
                )
            trip.end_odometer = end_odometer
            if trip.start_odometer is not None:
                trip.distance_km = end_odometer - trip.start_odometer
            trip.ambulance.current_odometer = max(trip.ambulance.current_odometer, end_odometer)
        trip.completed_at = now
        if trip.arrived_at is None:
            trip.arrived_at = now
    elif new_status == TripStatus.CANCELLED:
        if not (reason or "").strip():
            raise ValidationError({"reason": "Cancellation reason is required."})
        trip.cancellation_reason = reason.strip()
        trip.cancelled_at = now
    elif new_status == TripStatus.INTERRUPTED:
        if not (reason or "").strip():
            raise ValidationError({"reason": "Interruption reason is required."})
        trip.interruption_reason = reason.strip()

    if remarks:
        trip.remarks = remarks
    trip.status = new_status
    trip.updated_by_id = getattr(user, "id", None)
    full_clean_drf(trip)
    trip.save()

    dispatch = trip.dispatch
    req = dispatch.emergency_request
    ambulance = trip.ambulance
    driver = trip.driver

    if new_status in {TripStatus.EN_ROUTE_PICKUP, TripStatus.AT_PICKUP, TripStatus.IN_TRANSIT, TripStatus.ARRIVED_DESTINATION}:
        ambulance.status = AmbulanceStatus.ON_TRIP
        driver.duty_status = DriverDutyStatus.ON_TRIP
        dispatch.status = DispatchStatus.ACTIVE
        req.status = EmergencyRequestStatus.IN_PROGRESS
    elif new_status == TripStatus.COMPLETED:
        ambulance.status = AmbulanceStatus.AVAILABLE
        driver.duty_status = DriverDutyStatus.AVAILABLE
        dispatch.status = DispatchStatus.COMPLETED
        req.status = EmergencyRequestStatus.COMPLETED
        _notify_facilities(
            event_type="amb.trip_completed",
            event_key=f"amb-trp-done-{trip.id}",
            title=f"Trip {trip.trip_number} Completed",
            message=f"Ambulance {ambulance.ambulance_code} completed trip and is now available.",
            resource_type="ambulance_trip",
            resource_id=trip.id,
            user=user,
        )
    elif new_status == TripStatus.CANCELLED:
        ambulance.status = AmbulanceStatus.AVAILABLE
        driver.duty_status = DriverDutyStatus.AVAILABLE
        dispatch.status = DispatchStatus.CANCELLED
        req.status = EmergencyRequestStatus.CANCELLED
        req.cancellation_reason = trip.cancellation_reason
        req.cancelled_at = now
        _notify_facilities(
            event_type="amb.trip_cancelled",
            event_key=f"amb-trp-cancel-{trip.id}",
            title=f"Trip {trip.trip_number} Cancelled",
            message=f"Ambulance {ambulance.ambulance_code} trip cancelled; vehicle released.",
            resource_type="ambulance_trip",
            resource_id=trip.id,
            user=user,
        )

    ambulance.save(update_fields=["status", "current_odometer", "updated_at"])
    driver.save(update_fields=["duty_status", "updated_at"])
    dispatch.save(update_fields=["status", "updated_at"])
    req.save(update_fields=["status", "cancellation_reason", "cancelled_at", "updated_at"])

    _audit(
        request=request,
        user=user,
        action=f"AMBULANCE_TRIP_{new_status.upper()}",
        resource_type="ambulance_trip",
        resource_id=str(trip.id),
        metadata={"trip_number": trip.trip_number, "status": new_status, "distance_km": trip.distance_km},
    )
    return trip


@transaction.atomic
def record_location_update(
    *, ambulance: AmbulanceVehicle, trip=None, location_label: str, latitude=None, longitude=None, notes: str = "", user, request=None
) -> AmbulanceLocationUpdate:
    clean_label = (location_label or "").strip()
    if not clean_label:
        raise ValidationError({"location_label": "Location label is required."})
    now = timezone.now()
    upd = AmbulanceLocationUpdate.objects.create(
        ambulance=ambulance,
        trip=trip,
        location_label=clean_label,
        latitude=latitude,
        longitude=longitude,
        recorded_at=now,
        recorded_by_id=getattr(user, "id", None),
        notes=notes,
    )
    ambulance.last_known_location = clean_label
    ambulance.last_location_at = now
    ambulance.save(update_fields=["last_known_location", "last_location_at", "updated_at"])
    _audit(
        request=request,
        user=user,
        action="AMBULANCE_LOCATION_UPDATED",
        resource_type="ambulance_location",
        resource_id=str(upd.id),
        metadata={"ambulance_code": ambulance.ambulance_code, "location_label": clean_label},
    )
    return upd


@transaction.atomic
def create_maintenance_log(*, data: dict, user, request=None) -> AmbulanceMaintenanceLog:
    ambulance = AmbulanceVehicle.objects.select_for_update().get(pk=data["ambulance"].pk)
    log = AmbulanceMaintenanceLog(
        ambulance=ambulance,
        work_order=data.get("work_order"),
        maintenance_type=data.get("maintenance_type", "preventive"),
        status=data.get("status", AmbulanceMaintenanceStatus.SCHEDULED),
        service_date=data.get("service_date", timezone.localdate()),
        next_service_date=data.get("next_service_date"),
        provider_name=data.get("provider_name", ""),
        cost=data.get("cost", Decimal("0.00")),
        downtime_hours=data.get("downtime_hours", Decimal("0.00")),
        description=data.get("description", ""),
        created_by_id=getattr(user, "id", None),
        updated_by_id=getattr(user, "id", None),
    )
    full_clean_drf(log)
    log.save()
    if log.status in OPEN_MAINTENANCE_STATUSES and ambulance.status == AmbulanceStatus.AVAILABLE:
        ambulance.status = AmbulanceStatus.UNDER_MAINTENANCE
        ambulance.save(update_fields=["status", "updated_at"])
        if ambulance.asset:
            ambulance.asset.operational_status = AssetStatus.UNDER_MAINTENANCE
            ambulance.asset.save(update_fields=["operational_status", "updated_at"])
    _audit(
        request=request,
        user=user,
        action="AMBULANCE_MAINTENANCE_LOGGED",
        resource_type="ambulance_maintenance",
        resource_id=str(log.id),
        metadata={"ambulance_code": ambulance.ambulance_code, "status": log.status},
    )
    return log


@transaction.atomic
def complete_maintenance_and_return_to_service(
    *, log: AmbulanceMaintenanceLog, user, request=None
) -> AmbulanceMaintenanceLog:
    log = AmbulanceMaintenanceLog.objects.select_for_update().select_related("ambulance").get(pk=log.pk)
    log.status = AmbulanceMaintenanceStatus.COMPLETED
    log.return_to_service_approved = True
    log.approved_by_id = getattr(user, "id", None)
    log.approved_at = timezone.now()
    log.updated_by_id = getattr(user, "id", None)
    log.save()

    ambulance = log.ambulance
    other_open = AmbulanceMaintenanceLog.objects.filter(
        ambulance=ambulance, status__in=OPEN_MAINTENANCE_STATUSES
    ).exclude(pk=log.pk).exists()
    if not other_open and ambulance.status == AmbulanceStatus.UNDER_MAINTENANCE:
        ambulance.status = AmbulanceStatus.AVAILABLE
        ambulance.save(update_fields=["status", "updated_at"])
        if ambulance.asset and ambulance.asset.operational_status == AssetStatus.UNDER_MAINTENANCE:
            ambulance.asset.operational_status = AssetStatus.AVAILABLE
            ambulance.asset.save(update_fields=["operational_status", "updated_at"])

    _audit(
        request=request,
        user=user,
        action="AMBULANCE_RETURN_TO_SERVICE_APPROVED",
        resource_type="ambulance_maintenance",
        resource_id=str(log.id),
        metadata={"ambulance_code": ambulance.ambulance_code},
    )
    return log


def build_ambulance_dashboard_summary(*, date_from=None, date_to=None) -> dict:
    today = timezone.localdate()
    soon_cutoff = today + timedelta(days=30)

    fleet_qs = AmbulanceVehicle.objects.all()
    req_qs = EmergencyTransportRequest.objects.all()
    trip_qs = AmbulanceTrip.objects.all()
    exp_qs = FuelExpenseRecord.objects.all()
    maint_qs = AmbulanceMaintenanceLog.objects.all()

    if date_from:
        req_qs = req_qs.filter(requested_at__date__gte=date_from)
        trip_qs = trip_qs.filter(dispatched_at__date__gte=date_from)
        exp_qs = exp_qs.filter(expense_date__gte=date_from)
        maint_qs = maint_qs.filter(service_date__gte=date_from)
    if date_to:
        req_qs = req_qs.filter(requested_at__date__lte=date_to)
        trip_qs = trip_qs.filter(dispatched_at__date__lte=date_to)
        exp_qs = exp_qs.filter(expense_date__lte=date_to)
        maint_qs = maint_qs.filter(service_date__lte=date_to)

    status_counts = dict(fleet_qs.values_list("status").annotate(c=Count("id")))
    req_counts = dict(req_qs.values_list("status").annotate(c=Count("id")))
    trip_counts = dict(trip_qs.values_list("status").annotate(c=Count("id")))

    completed_with_times = trip_qs.filter(
        status=TripStatus.COMPLETED, pickup_at__isnull=False
    ).annotate(resp_delta=F("pickup_at") - F("dispatched_at"))
    avg_delta = completed_with_times.aggregate(avg_resp=Avg("resp_delta"))["avg_resp"]
    avg_response_minutes = (
        round(avg_delta.total_seconds() / 60.0, 2) if avg_delta is not None else None
    )

    expiring_docs = AmbulanceComplianceDocument.objects.filter(
        expiry_date__lte=soon_cutoff
    ).exclude(status=ComplianceDocumentStatus.RENEWED).count()
    expiring_licences = AmbulanceDriverProfile.objects.filter(
        is_active=True, licence_expiry_date__lte=soon_cutoff
    ).count()

    return {
        "total_ambulances": fleet_qs.count(),
        "available_ambulances": status_counts.get(AmbulanceStatus.AVAILABLE, 0),
        "on_duty_ambulances": status_counts.get(AmbulanceStatus.ON_DUTY, 0),
        "dispatched_ambulances": status_counts.get(AmbulanceStatus.DISPATCHED, 0),
        "on_trip_ambulances": status_counts.get(AmbulanceStatus.ON_TRIP, 0),
        "under_maintenance_ambulances": status_counts.get(AmbulanceStatus.UNDER_MAINTENANCE, 0),
        "unavailable_ambulances": status_counts.get(AmbulanceStatus.UNAVAILABLE, 0),
        "pending_requests": req_counts.get(EmergencyRequestStatus.NEW, 0)
        + req_counts.get(EmergencyRequestStatus.PENDING, 0),
        "active_requests": req_counts.get(EmergencyRequestStatus.ACCEPTED, 0)
        + req_counts.get(EmergencyRequestStatus.DISPATCHED, 0)
        + req_counts.get(EmergencyRequestStatus.IN_PROGRESS, 0),
        "completed_trips": trip_counts.get(TripStatus.COMPLETED, 0),
        "cancelled_trips": trip_counts.get(TripStatus.CANCELLED, 0),
        "available_drivers": AmbulanceDriverProfile.objects.filter(
            is_active=True, duty_status=DriverDutyStatus.AVAILABLE
        ).count(),
        "total_distance_km": trip_qs.aggregate(total=Sum("distance_km"))["total"] or 0,
        "total_fuel_liters": str(exp_qs.aggregate(total=Sum("fuel_liters"))["total"] or Decimal("0.00")),
        "total_operational_expense": str(exp_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")),
        "total_maintenance_cost": str(maint_qs.aggregate(total=Sum("cost"))["total"] or Decimal("0.00")),
        "avg_response_minutes": avg_response_minutes,
        "expiring_documents_count": expiring_docs,
        "expiring_licences_count": expiring_licences,
    }


def export_trips_csv() -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Trip Number",
            "Ambulance",
            "Driver",
            "Status",
            "Pickup",
            "Destination",
            "Dispatched At",
            "Completed At",
            "Distance (km)",
        ]
    )
    for t in AmbulanceTrip.objects.select_related("ambulance", "driver__employee").order_by(
        "-dispatched_at"
    ):
        writer.writerow(
            [
                t.trip_number,
                t.ambulance.ambulance_code,
                t.driver.employee.employee_code,
                t.status,
                t.pickup_location,
                t.destination,
                t.dispatched_at.isoformat() if t.dispatched_at else "",
                t.completed_at.isoformat() if t.completed_at else "",
                t.distance_km if t.distance_km is not None else "",
            ]
        )
    return buf.getvalue()
