import time
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from typing import Any
from zoneinfo import ZoneInfo

from django.apps import apps as django_apps
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.administration.models import Department, ServiceCatalog
from apps.administration.services import allocate_sequence_number
from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import (
    acquire_idempotency_lease,
    complete_idempotency_lease,
    compute_request_sha256,
    release_failed_idempotency_lease,
    validate_idempotency_key,
)
from apps.common.queries import parse_bool_param, parse_ordering_param
from apps.iam.models import AccountState, PermissionAction
from apps.integration.models import IntegrationOutbox
from apps.patients.models import IdentityStatus, Patient

from .models import (
    ACTIVE_APPOINTMENT_STATUSES,
    CANCELLABLE_APPOINTMENT_STATUSES,
    RESCHEDULABLE_APPOINTMENT_STATUSES,
    Appointment,
    AppointmentStatus,
    BookingSource,
    DoctorProfile,
    DoctorSchedule,
)
from .serializers import AppointmentDetailSerializer

IST_ZONE = ZoneInfo("Asia/Kolkata")
TRANSIENT_PG_SQLSTATES = frozenset({"40001", "40P01"})
CONSULTATION_SERVICE_CATEGORY = "CONSULTATION"
EXCLUSION_PG_SQLSTATE = "23P01"
MAX_PG_SERIALIZATION_RETRIES = 3

DOCTOR_ALLOWED_ORDERINGS = (
    "user__first_name",
    "-user__first_name",
    "registration_number",
    "-registration_number",
)

APPOINTMENT_ALLOWED_ORDERINGS = (
    "start_at",
    "-start_at",
    "-created_at",
    "created_at",
)


@dataclass(frozen=True)
class AppointmentMutationResult:
    status_code: int
    payload: dict[str, Any]


def _pgcode_from_exc(exc: BaseException) -> str | None:
    cause = getattr(exc, "__cause__", None) or exc
    return getattr(cause, "sqlstate", None) or getattr(cause, "pgcode", None)


def _is_transient_pg_error(exc: BaseException) -> bool:
    return _pgcode_from_exc(exc) in TRANSIENT_PG_SQLSTATES


def _is_exclusion_overlap_error(exc: IntegrityError) -> bool:
    pgcode = _pgcode_from_exc(exc)
    if pgcode == EXCLUSION_PG_SQLSTATE:
        return True
    return "excl_appointment_active_doctor_slot" in str(exc)


def _run_with_pg_retry(fn):
    for attempt in range(1, MAX_PG_SERIALIZATION_RETRIES + 1):
        try:
            return fn()
        except OperationalError as exc:
            if _is_transient_pg_error(exc) and attempt < MAX_PG_SERIALIZATION_RETRIES:
                time.sleep(0.02 * attempt)
                continue
            raise


def _parse_uuid_or_404(raw_id: str, label: str = "Resource") -> uuid.UUID:
    try:
        return uuid.UUID(str(raw_id))
    except (ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message=f"{label} was not found.",
            status_code=404,
        ) from exc


def _caller_role_and_dept(request) -> tuple[str, uuid.UUID | None]:
    grant = getattr(request, "active_grant", None)
    if grant is None:
        return "", None
    return grant.user_role.role.code, grant.user_role.department_id


def _enforce_r03_department_scope(
    request, *, target_department_id: uuid.UUID, resource_type: str = "Appointment"
) -> None:
    role_code, grant_dept_id = _caller_role_and_dept(request)
    if role_code != "R-03":
        return
    if grant_dept_id is None or grant_dept_id != target_department_id:
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code=role_code,
            action="auth.permission_denied",
            module_code="FR-APT",
            resource_type=resource_type,
            outcome=AuditOutcome.DENIED,
            reason=f"cross_department_access:{target_department_id}",
        )
        raise PermissionDenied("Cross-department appointment access is not permitted.")


def _validate_consultation_service_candidate(
    *,
    service: ServiceCatalog | None,
    code_label: str,
    department: Department,
    allow_inactive: bool = False,
) -> tuple[ServiceCatalog, str]:
    """Validate that a ServiceCatalog row is a consultation service compatible with department."""
    if service is None:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=f"Service code '{code_label}' is not configured for department '{department.code}'.",
            status_code=400,
            field_errors={"service_code": [f"Unknown consultation service_code '{code_label}'."]},
        )
    if (service.service_category or "").strip().upper() != CONSULTATION_SERVICE_CATEGORY:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=(
                f"Service code '{service.service_code}' is not a consultation service "
                f"(service_category='{service.service_category}')."
            ),
            status_code=400,
            field_errors={"service_code": ["Selected service must have service_category='CONSULTATION'."]},
        )
    if service.department_id is not None and service.department_id != department.id:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=(
                f"Service code '{service.service_code}' is incompatible with "
                f"department '{department.code}'."
            ),
            status_code=400,
            field_errors={
                "service_code": [
                    f"Service '{service.service_code}' is not valid for department '{department.code}'."
                ]
            },
        )
    if not allow_inactive and not service.is_active:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=f"Service code '{service.service_code}' is inactive.",
            status_code=400,
            field_errors={"service_code": [f"Inactive service_code '{service.service_code}'."]},
        )
    return service, service.service_code


def _validate_configured_service(
    *,
    raw_service_code: str,
    department: Department,
    doctor: DoctorProfile,
) -> tuple[ServiceCatalog, str]:
    explicit_code = (raw_service_code or "").strip()
    if explicit_code:
        service = ServiceCatalog.objects.filter(service_code=explicit_code).first()
        return _validate_consultation_service_candidate(
            service=service,
            code_label=explicit_code,
            department=department,
            allow_inactive=False,
        )

    if not doctor.default_service_id:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="A configured consultation service_code is required.",
            status_code=400,
            field_errors={"service_code": ["Configured service_code is required."]},
        )

    return _validate_consultation_service_candidate(
        service=doctor.default_service,
        code_label=doctor.default_service.service_code,
        department=department,
        allow_inactive=False,
    )


def _validate_reschedule_service(
    *,
    appt: Appointment,
    explicit_service_code: str,
    target_department: Department,
) -> tuple[ServiceCatalog, str]:
    explicit_code = (explicit_service_code or "").strip()
    if explicit_code:
        svc = ServiceCatalog.objects.filter(service_code=explicit_code).first()
        return _validate_consultation_service_candidate(
            service=svc,
            code_label=explicit_code,
            department=target_department,
            allow_inactive=False,
        )

    existing_svc = appt.service
    if existing_svc is None and (appt.service_code or "").strip():
        existing_svc = ServiceCatalog.objects.filter(
            service_code=appt.service_code.strip()
        ).first()
    if existing_svc is None:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Appointment has no valid consultation service; specify an explicit service_code.",
            status_code=400,
            field_errors={
                "service_code": [
                    "Specify a valid consultation service_code for the rescheduled appointment."
                ]
            },
        )
    return _validate_consultation_service_candidate(
        service=existing_svc,
        code_label=existing_svc.service_code,
        department=target_department,
        allow_inactive=False,
    )


def _active_schedules_for_doctor_on_date(
    *,
    doctor: DoctorProfile,
    department: Department,
    ist_date: date,
) -> list[DoctorSchedule]:
    return list(
        DoctorSchedule.objects.filter(
            doctor=doctor,
            department=department,
            weekday=ist_date.isoweekday(),
            is_active=True,
            effective_from__lte=ist_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=ist_date))
        .order_by("start_time")
    )


def _resolve_schedule_and_slot_window(
    *,
    doctor: DoctorProfile,
    department: Department,
    start_at: datetime,
    end_at: datetime | None,
    booking_source: str,
) -> tuple[DoctorSchedule, datetime, datetime, date]:
    if timezone.is_naive(start_at):
        start_at = timezone.make_aware(start_at, IST_ZONE)
    start_ist = start_at.astimezone(IST_ZONE)
    ist_date = start_ist.date()

    schedules = _active_schedules_for_doctor_on_date(
        doctor=doctor, department=department, ist_date=ist_date
    )
    if not schedules:
        raise NextCareApiError(
            code="OUTSIDE_DOCTOR_SCHEDULE",
            message="Doctor has no active OPD schedule on the requested date.",
            status_code=400,
            field_errors={"start_at": ["No active doctor schedule on this date."]},
        )

    if end_at is None:
        # Derive duration from the covering active schedule window or doctor's consultation duration
        matching_start_sched = next(
            (s for s in schedules if s.start_time <= start_ist.time() < s.end_time),
            None,
        )
        if matching_start_sched is None:
            raise NextCareApiError(
                code="OUTSIDE_DOCTOR_SCHEDULE",
                message="Requested start time falls outside configured doctor working hours.",
                status_code=400,
                field_errors={"start_at": ["Start time is outside doctor schedule."]},
            )
        end_at = start_at + timedelta(minutes=matching_start_sched.slot_duration_minutes)

    if timezone.is_naive(end_at):
        end_at = timezone.make_aware(end_at, IST_ZONE)

    if end_at <= start_at:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Appointment end_at must be strictly after start_at.",
            status_code=400,
            field_errors={"end_at": ["end_at must be strictly after start_at."]},
        )

    end_ist = end_at.astimezone(IST_ZONE)
    if end_ist.date() != ist_date:
        raise NextCareApiError(
            code="OUTSIDE_DOCTOR_SCHEDULE",
            message="Appointment start and end must fall on the same IST date.",
            status_code=400,
            field_errors={"end_at": ["Appointment cannot span midnight IST."]},
        )

    covering: DoctorSchedule | None = None
    for sched in schedules:
        if sched.start_time <= start_ist.time() and end_ist.time() <= sched.end_time:
            covering = sched
            break

    if covering is None:
        raise NextCareApiError(
            code="OUTSIDE_DOCTOR_SCHEDULE",
            message="Requested time range falls outside configured doctor schedule window.",
            status_code=400,
            field_errors={"start_at": ["Time range is outside doctor working hours."]},
        )

    duration_seconds = int((end_at - start_at).total_seconds())
    slot_seconds = covering.slot_duration_minutes * 60
    if booking_source != BookingSource.WALK_IN:
        sched_start_ist = datetime.combine(ist_date, covering.start_time, tzinfo=IST_ZONE)
        offset_seconds = int((start_ist - sched_start_ist).total_seconds())
        if offset_seconds % slot_seconds != 0 or duration_seconds != slot_seconds:
            raise NextCareApiError(
                code="INVALID_APPOINTMENT_SLOT",
                message=(
                    f"Scheduled slot must match {covering.slot_duration_minutes}-minute "
                    "schedule grid alignment."
                ),
                status_code=400,
                field_errors={
                    "start_at": [
                        f"Slot must align to {covering.slot_duration_minutes}-minute intervals."
                    ]
                },
            )

    return covering, start_at, end_at, ist_date


def _assert_bookable_patient_and_department(
    *,
    patient_id: uuid.UUID,
    doctor: DoctorProfile,
    department_id: uuid.UUID,
) -> tuple[Patient, Department]:
    patient = Patient.objects.filter(id=patient_id).first()
    if patient is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Patient was not found.",
            status_code=404,
        )
    if patient.identity_status == IdentityStatus.MERGED:
        raise NextCareApiError(
            code="PATIENT_IDENTITY_MERGED",
            message="Merged patient identity cannot be used directly for new appointments.",
            status_code=409,
            details={"canonical_patient_id": str(patient.merged_into_patient_id or "")},
        )

    department = Department.objects.filter(id=department_id, is_active=True).first()
    if department is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Department was not found or is inactive.",
            status_code=404,
        )
    if not department.is_clinical or not department.allows_appointments:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Selected department does not allow appointment bookings.",
            status_code=400,
            field_errors={"department_id": ["Department does not allow appointments."]},
        )
    if doctor.department_id != department.id:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Selected doctor is not assigned to the specified department.",
            status_code=400,
            field_errors={"doctor_id": ["Doctor does not belong to this department."]},
        )
    if not doctor.is_available_for_booking:
        raise NextCareApiError(
            code="DOCTOR_UNAVAILABLE",
            message="Selected doctor is currently unavailable for booking.",
            status_code=409,
        )
    if not doctor.user.is_active or doctor.user.account_state != AccountState.ACTIVE:
        raise NextCareApiError(
            code="DOCTOR_UNAVAILABLE",
            message="Selected doctor account is inactive.",
            status_code=409,
        )

    return patient, department


def _emit_appointment_notification_outbox(
    *,
    appointment: Appointment,
    template_code: str,
    correlation_id: uuid.UUID | None,
    occurred_at: datetime,
) -> None:
    """Emit zero-PHI INT-10A notification request inside the caller's DB transaction."""
    event_uuid = uuid.uuid4()
    corr_uuid = correlation_id or uuid.uuid4()
    start_ist = appointment.start_at.astimezone(IST_ZONE)
    payload = {
        "event_id": str(event_uuid),
        "event_type": "communications.notification_requested.v1",
        "schema_version": 1,
        "template_code": template_code,
        "recipient_user_id": str(appointment.doctor.user_id),
        "patient_id": str(appointment.patient_id),
        "preferred_channel": "in_app",
        "language": appointment.patient.preferred_language or "en",
        "safe_variables": {
            "appointment_number": appointment.appointment_number,
            "scheduled_date_ist": start_ist.date().isoformat(),
            "scheduled_time_ist": start_ist.strftime("%H:%M"),
            "department_name": appointment.department.name,
            "doctor_display_name": appointment.doctor.display_name,
            "token_number": None,
        },
        "occurred_at": occurred_at.isoformat(),
        "idempotency_key": (
            f"apt-notif-{appointment.id}-{template_code}-{appointment.version}"
        ),
        "correlation_id": str(corr_uuid),
    }
    IntegrationOutbox.objects.create(
        event_id=event_uuid,
        event_type="communications.notification_requested.v1",
        schema_version=1,
        aggregate_type="Appointment",
        aggregate_id=appointment.id,
        payload=payload,
        occurred_at=occurred_at,
        available_at=occurred_at,
        correlation_id=corr_uuid,
    )
    if django_apps.is_installed("apps.notifications") and template_code in (
        "apt_confirmed",
        "apt_cancelled",
    ):
        from apps.notifications.services import (
            try_notify_scoped_recipients,
            try_notify_users,
        )

        is_cancelled = template_code == "apt_cancelled"
        event_type = "apt.cancelled" if is_cancelled else "apt.confirmed"
        title = (
            f"Appointment {appointment.appointment_number} cancelled"
            if is_cancelled
            else f"Appointment {appointment.appointment_number} confirmed"
        )
        message = (
            "Scheduled appointment was cancelled."
            if is_cancelled
            else (
                f"Confirmed for {start_ist.date().isoformat()} "
                f"{start_ist.strftime('%H:%M')} IST ({appointment.department.name})."
            )
        )
        priority = "high" if is_cancelled else "normal"
        actor = appointment.cancelled_by if is_cancelled else appointment.booked_by
        if appointment.doctor_id and getattr(appointment.doctor, "user", None) is not None:
            try_notify_users(
                recipient_users=[appointment.doctor.user],
                event_type=event_type,
                event_key=f"apt-{template_code}-doc-{appointment.id}-v{appointment.version}",
                title=title,
                message=message,
                resource_type="appointment",
                resource_id=appointment.id,
                module_code="FR-APT",
                workspace_slug="doctor",
                department_id=appointment.department_id,
                priority=priority,
                action_path="/portal/doctor",
                correlation_id=corr_uuid,
                created_by=actor,
            )
        try_notify_scoped_recipients(
            workspace_slug="reception",
            required_permission=("FR-APT", "appointment", PermissionAction.VIEW),
            event_type=event_type,
            event_key=f"apt-{template_code}-rec-{appointment.id}-v{appointment.version}",
            title=title,
            message=message,
            resource_type="appointment",
            resource_id=appointment.id,
            module_code="FR-APT",
            priority=priority,
            action_path="/portal/reception",
            correlation_id=corr_uuid,
            created_by=actor,
        )


def _appointment_detail_queryset():
    return Appointment.objects.select_related(
        "patient",
        "doctor",
        "doctor__user",
        "department",
        "doctor__specialization",
        "service",
        "schedule",
    )


def list_bookable_doctors(request):
    queryset = (
        DoctorProfile.objects.select_related(
            "user", "department", "specialization", "default_service"
        )
        .prefetch_related(
            Prefetch(
                "schedules",
                queryset=DoctorSchedule.objects.filter(is_active=True).order_by(
                    "weekday", "start_time"
                ),
            )
        )
        .filter(
            user__is_active=True,
            user__account_state=AccountState.ACTIVE,
            department__is_active=True,
        )
    )

    role_code, grant_dept_id = _caller_role_and_dept(request)
    if role_code == "R-03":
        queryset = queryset.filter(department_id=grant_dept_id)

    dept_id_raw = (request.query_params.get("department_id") or "").strip()
    if dept_id_raw:
        dept_uuid = _parse_uuid_or_404(dept_id_raw, "Department")
        _enforce_r03_department_scope(
            request, target_department_id=dept_uuid, resource_type="DoctorProfile"
        )
        queryset = queryset.filter(department_id=dept_uuid)

    spec_id_raw = (request.query_params.get("specialization_id") or "").strip()
    if spec_id_raw:
        spec_uuid = _parse_uuid_or_404(spec_id_raw, "Specialization")
        queryset = queryset.filter(specialization_id=spec_uuid)

    available_only = parse_bool_param(request, "available_only")
    if available_only is not None:
        queryset = queryset.filter(is_available_for_booking=available_only)

    search = (request.query_params.get("search") or "").strip()
    if search:
        queryset = queryset.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(registration_number__icontains=search)
        )

    ordering = parse_ordering_param(
        request, allowed=DOCTOR_ALLOWED_ORDERINGS, default="user__first_name"
    )
    return queryset.order_by(ordering, "id")


def get_doctor_availability(request) -> dict[str, Any]:
    doctor_id_raw = (request.query_params.get("doctor_id") or "").strip()
    date_raw = (request.query_params.get("date") or "").strip()
    dept_raw = (request.query_params.get("department_id") or "").strip()

    field_errors: dict[str, list[str]] = {}
    if not doctor_id_raw:
        field_errors["doctor_id"] = ["doctor_id query parameter is required."]
    if not date_raw:
        field_errors["date"] = ["date (YYYY-MM-DD) query parameter is required."]
    if field_errors:
        raise ValidationError(field_errors)

    parsed_date = parse_date(date_raw)
    if parsed_date is None:
        raise ValidationError({"date": ["date must be YYYY-MM-DD format."]})

    doctor_uuid = _parse_uuid_or_404(doctor_id_raw, "Doctor")
    doctor = (
        DoctorProfile.objects.select_related("user", "department")
        .filter(id=doctor_uuid)
        .first()
    )
    if doctor is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Doctor profile was not found.",
            status_code=404,
        )

    _enforce_r03_department_scope(
        request, target_department_id=doctor.department_id, resource_type="DoctorProfile"
    )

    if dept_raw:
        dept_uuid = _parse_uuid_or_404(dept_raw, "Department")
        if dept_uuid != doctor.department_id:
            raise ValidationError(
                {"department_id": ["Doctor does not belong to specified department."]}
            )

    schedules = _active_schedules_for_doctor_on_date(
        doctor=doctor, department=doctor.department, ist_date=parsed_date
    )

    day_start = datetime.combine(parsed_date, dt_time.min, tzinfo=IST_ZONE)
    day_end = day_start + timedelta(days=1)
    active_appointments = list(
        Appointment.objects.filter(
            doctor=doctor,
            status__in=ACTIVE_APPOINTMENT_STATUSES,
            start_at__lt=day_end,
            end_at__gt=day_start,
        ).only("id", "start_at", "end_at")
    )

    slots: list[dict[str, Any]] = []
    for sched in schedules:
        cursor = datetime.combine(parsed_date, sched.start_time, tzinfo=IST_ZONE)
        window_end = datetime.combine(parsed_date, sched.end_time, tzinfo=IST_ZONE)
        delta = timedelta(minutes=sched.slot_duration_minutes)
        while cursor + delta <= window_end:
            slot_end = cursor + delta
            is_booked = any(
                appt.start_at < slot_end and cursor < appt.end_at
                for appt in active_appointments
            )
            if not doctor.is_available_for_booking:
                slot_status = "blocked"
                remaining = 0
            elif is_booked:
                slot_status = "booked"
                remaining = 0
            else:
                slot_status = "available"
                remaining = 1

            slots.append(
                {
                    "schedule_id": str(sched.id),
                    "start_at": cursor.astimezone(UTC).isoformat(),
                    "end_at": slot_end.astimezone(UTC).isoformat(),
                    "start_ist": cursor.strftime("%H:%M"),
                    "end_ist": slot_end.strftime("%H:%M"),
                    "status": slot_status,
                    "remaining_capacity": remaining,
                }
            )
            cursor = slot_end

    return {
        "doctor_id": str(doctor.id),
        "doctor_name": doctor.display_name,
        "department_id": str(doctor.department_id),
        "department_name": doctor.department.name,
        "date_ist": parsed_date.isoformat(),
        "timezone": "Asia/Kolkata",
        "slots": slots,
    }


def list_appointments_queryset(request):
    queryset = _appointment_detail_queryset()
    role_code, grant_dept_id = _caller_role_and_dept(request)
    if role_code == "R-03":
        queryset = queryset.filter(department_id=grant_dept_id)

    date_raw = (request.query_params.get("date") or "").strip()
    if date_raw:
        parsed_date = parse_date(date_raw)
        if parsed_date is None:
            raise ValidationError({"date": ["date must be YYYY-MM-DD format."]})
        queryset = queryset.filter(appointment_date=parsed_date)

    doctor_raw = (request.query_params.get("doctor_id") or "").strip()
    if doctor_raw:
        queryset = queryset.filter(doctor_id=_parse_uuid_or_404(doctor_raw, "Doctor"))

    dept_raw = (request.query_params.get("department_id") or "").strip()
    if dept_raw:
        dept_uuid = _parse_uuid_or_404(dept_raw, "Department")
        _enforce_r03_department_scope(request, target_department_id=dept_uuid)
        queryset = queryset.filter(department_id=dept_uuid)

    pat_raw = (request.query_params.get("patient_id") or "").strip()
    if pat_raw:
        queryset = queryset.filter(patient_id=_parse_uuid_or_404(pat_raw, "Patient"))

    status_raw = (request.query_params.get("status") or "").strip()
    if status_raw:
        if status_raw not in AppointmentStatus.values:
            raise ValidationError({"status": [f"Unsupported status '{status_raw}'."]})
        queryset = queryset.filter(status=status_raw)

    search = (request.query_params.get("search") or "").strip()
    if search:
        queryset = queryset.filter(
            Q(appointment_number__icontains=search)
            | Q(patient__uhid__icontains=search)
            | Q(patient__first_name__icontains=search)
            | Q(patient__last_name__icontains=search)
            | Q(doctor__user__first_name__icontains=search)
            | Q(doctor__user__last_name__icontains=search)
        )

    ordering = parse_ordering_param(
        request, allowed=APPOINTMENT_ALLOWED_ORDERINGS, default="start_at"
    )
    return queryset.order_by(ordering, "id")


def get_appointment_detail_or_404(request, appointment_id_raw: str) -> Appointment:
    appt_uuid = _parse_uuid_or_404(appointment_id_raw, "Appointment")
    appt = _appointment_detail_queryset().filter(id=appt_uuid).first()
    if appt is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Appointment was not found.",
            status_code=404,
        )
    _enforce_r03_department_scope(request, target_department_id=appt.department_id)
    return appt


def book_appointment(
    request, validated_data: dict[str, Any], *, raw_idempotency_key: str | None
) -> AppointmentMutationResult:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    actor_user = request.user
    role_code, _ = _caller_role_and_dept(request)

    request_sha256 = compute_request_sha256(
        {
            "patient_id": str(validated_data["patient_id"]),
            "doctor_id": str(validated_data["doctor_id"]),
            "department_id": str(validated_data["department_id"]),
            "start_at": validated_data["start_at"].isoformat(),
            "end_at": (
                validated_data["end_at"].isoformat()
                if validated_data.get("end_at") is not None
                else None
            ),
            "visit_type": validated_data["visit_type"],
            "booking_source": validated_data["booking_source"],
            "remarks": validated_data["remarks"],
            "service_code": validated_data["service_code"],
        }
    )

    lease = acquire_idempotency_lease(
        scope="FR-APT:book",
        actor_user=actor_user,
        idempotency_key=idempotency_key,
        request_sha256=request_sha256,
    )
    if lease.outcome == "replay":
        return AppointmentMutationResult(status_code=200, payload=lease.cached_body or {})

    now = timezone.now()

    def _attempt_book() -> dict[str, Any]:
        with transaction.atomic():
            doctor = (
                DoctorProfile.objects.select_for_update(of=("self",))
                .select_related("user", "department", "default_service")
                .filter(id=validated_data["doctor_id"])
                .first()
            )
            if doctor is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Doctor profile was not found.",
                    status_code=404,
                )

            patient, department = _assert_bookable_patient_and_department(
                patient_id=validated_data["patient_id"],
                doctor=doctor,
                department_id=validated_data["department_id"],
            )
            service, resolved_service_code = _validate_configured_service(
                raw_service_code=validated_data["service_code"],
                department=department,
                doctor=doctor,
            )
            schedule, start_at, end_at, ist_date = _resolve_schedule_and_slot_window(
                doctor=doctor,
                department=department,
                start_at=validated_data["start_at"],
                end_at=validated_data.get("end_at"),
                booking_source=validated_data["booking_source"],
            )

            overlap_exists = Appointment.objects.filter(
                doctor=doctor,
                status__in=ACTIVE_APPOINTMENT_STATUSES,
                start_at__lt=end_at,
                end_at__gt=start_at,
            ).exists()
            if overlap_exists:
                raise NextCareApiError(
                    code="APPOINTMENT_SLOT_UNAVAILABLE",
                    message="Selected doctor slot overlaps an existing active booking.",
                    status_code=409,
                    details={
                        "doctor_id": str(doctor.id),
                        "start_at": start_at.isoformat(),
                    },
                )

            appt_number, _, _ = allocate_sequence_number(
                "APPOINTMENT", default_prefix="APT", default_padding=6
            )
            appointment = Appointment(
                appointment_number=appt_number,
                patient=patient,
                doctor=doctor,
                department=department,
                schedule=schedule,
                service=service,
                service_code=resolved_service_code,
                appointment_date=ist_date,
                start_at=start_at,
                end_at=end_at,
                visit_type=validated_data["visit_type"],
                booking_source=validated_data["booking_source"],
                status=AppointmentStatus.CONFIRMED,
                remarks=validated_data["remarks"],
                booked_by=actor_user,
            )
            appointment.full_clean()
            try:
                with transaction.atomic():
                    appointment.save()
            except IntegrityError as exc:
                if _is_exclusion_overlap_error(exc):
                    raise NextCareApiError(
                        code="APPOINTMENT_SLOT_UNAVAILABLE",
                        message="Selected doctor slot overlaps an existing active booking.",
                        status_code=409,
                        details={
                            "doctor_id": str(doctor.id),
                            "start_at": start_at.isoformat(),
                        },
                    ) from exc
                raise

            appointment = _appointment_detail_queryset().get(id=appointment.id)
            detail = AppointmentDetailSerializer(appointment).data

            record_audit_event(
                request=request,
                actor_user=actor_user,
                actor_role_code=role_code,
                action="appointment.booked",
                module_code="FR-APT",
                resource_type="Appointment",
                resource_id=appointment.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "appointment_number": appointment.appointment_number,
                    "patient_id": str(patient.id),
                    "doctor_id": str(doctor.id),
                    "department_id": str(department.id),
                    "start_at": start_at.isoformat(),
                    "end_at": end_at.isoformat(),
                    "booking_source": appointment.booking_source,
                    "visit_type": appointment.visit_type,
                    "service_code": appointment.service_code,
                    "status": appointment.status,
                },
            )
            _emit_appointment_notification_outbox(
                appointment=appointment,
                template_code="apt_confirmed",
                correlation_id=getattr(request, "request_id", None),
                occurred_at=now,
            )
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=201,
                response_body=detail,
            )
            return detail

    try:
        detail = _run_with_pg_retry(_attempt_book)
    except Exception as exc:
        err_code = getattr(exc, "code", None) or exc.__class__.__name__
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(err_code),
        )
        raise

    return AppointmentMutationResult(status_code=201, payload=detail)


def reschedule_appointment(
    request,
    appointment_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> AppointmentMutationResult:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    appt_uuid = _parse_uuid_or_404(appointment_id_raw, "Appointment")
    actor_user = request.user
    role_code, _ = _caller_role_and_dept(request)

    request_sha256 = compute_request_sha256(
        {
            "appointment_id": str(appt_uuid),
            "new_doctor_id": (
                str(validated_data["new_doctor_id"])
                if validated_data.get("new_doctor_id")
                else None
            ),
            "new_department_id": (
                str(validated_data["new_department_id"])
                if validated_data.get("new_department_id")
                else None
            ),
            "new_start_at": validated_data["new_start_at"].isoformat(),
            "new_end_at": (
                validated_data["new_end_at"].isoformat()
                if validated_data.get("new_end_at") is not None
                else None
            ),
            "reason": validated_data.get("reason", ""),
            "service_code": validated_data.get("service_code", ""),
        }
    )

    lease = acquire_idempotency_lease(
        scope=f"FR-APT:reschedule:{appt_uuid}",
        actor_user=actor_user,
        idempotency_key=idempotency_key,
        request_sha256=request_sha256,
    )
    if lease.outcome == "replay":
        return AppointmentMutationResult(status_code=200, payload=lease.cached_body or {})

    now = timezone.now()

    def _attempt_reschedule() -> dict[str, Any]:
        with transaction.atomic():
            appt = (
                Appointment.objects.select_for_update(of=("self",))
                .select_related("patient", "doctor", "department", "service")
                .filter(id=appt_uuid)
                .first()
            )
            if appt is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Appointment was not found.",
                    status_code=404,
                )

            target_doctor_id = validated_data.get("new_doctor_id") or appt.doctor_id
            doctor_ids_to_lock = sorted(
                {appt.doctor_id, target_doctor_id}, key=lambda x: str(x)
            )
            locked_doctors = {
                d.id: d
                for d in DoctorProfile.objects.select_for_update(of=("self",))
                .select_related("user", "department", "default_service")
                .filter(id__in=doctor_ids_to_lock)
                .order_by("id")
            }
            new_doctor = locked_doctors.get(target_doctor_id)
            if new_doctor is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Target doctor profile was not found.",
                    status_code=404,
                )

            if appt.status not in RESCHEDULABLE_APPOINTMENT_STATUSES:
                raise NextCareApiError(
                    code="APPOINTMENT_INVALID_TRANSITION",
                    message=(
                        f"Appointment with status '{appt.status}' cannot be rescheduled."
                    ),
                    status_code=409,
                )

            target_department_id = (
                validated_data.get("new_department_id") or new_doctor.department_id
            )
            _, target_department = _assert_bookable_patient_and_department(
                patient_id=appt.patient_id,
                doctor=new_doctor,
                department_id=target_department_id,
            )
            resched_service, resched_service_code = _validate_reschedule_service(
                appt=appt,
                explicit_service_code=validated_data.get("service_code", ""),
                target_department=target_department,
            )

            new_end_input = validated_data.get("new_end_at")
            if new_end_input is None:
                preserved_duration = appt.end_at - appt.start_at
                new_end_input = validated_data["new_start_at"] + preserved_duration

            schedule, start_at, end_at, ist_date = _resolve_schedule_and_slot_window(
                doctor=new_doctor,
                department=target_department,
                start_at=validated_data["new_start_at"],
                end_at=new_end_input,
                booking_source=appt.booking_source,
            )

            overlap_exists = (
                Appointment.objects.filter(
                    doctor=new_doctor,
                    status__in=ACTIVE_APPOINTMENT_STATUSES,
                    start_at__lt=end_at,
                    end_at__gt=start_at,
                )
                .exclude(id=appt.id)
                .exists()
            )
            if overlap_exists:
                raise NextCareApiError(
                    code="APPOINTMENT_SLOT_UNAVAILABLE",
                    message="Selected reschedule slot overlaps an existing active booking.",
                    status_code=409,
                    details={
                        "doctor_id": str(new_doctor.id),
                        "start_at": start_at.isoformat(),
                    },
                )

            before_snapshot = {
                "doctor_id": str(appt.doctor_id),
                "department_id": str(appt.department_id),
                "start_at": appt.start_at.isoformat(),
                "end_at": appt.end_at.isoformat(),
                "service_code": appt.service_code,
                "status": appt.status,
                "version": appt.version,
            }

            appt.doctor = new_doctor
            appt.department = target_department
            appt.schedule = schedule
            appt.service = resched_service
            appt.service_code = resched_service_code
            appt.appointment_date = ist_date
            appt.start_at = start_at
            appt.end_at = end_at
            if appt.status == AppointmentStatus.REQUESTED:
                appt.status = AppointmentStatus.CONFIRMED
            if validated_data.get("reason"):
                appt.remarks = validated_data["reason"]
            appt.version += 1
            appt.full_clean()
            try:
                with transaction.atomic():
                    appt.save()
            except IntegrityError as exc:
                if _is_exclusion_overlap_error(exc):
                    raise NextCareApiError(
                        code="APPOINTMENT_SLOT_UNAVAILABLE",
                        message="Selected reschedule slot overlaps an existing active booking.",
                        status_code=409,
                        details={
                            "doctor_id": str(new_doctor.id),
                            "start_at": start_at.isoformat(),
                        },
                    ) from exc
                raise

            appt = _appointment_detail_queryset().get(id=appt.id)
            detail = AppointmentDetailSerializer(appt).data

            record_audit_event(
                request=request,
                actor_user=actor_user,
                actor_role_code=role_code,
                action="appointment.rescheduled",
                module_code="FR-APT",
                resource_type="Appointment",
                resource_id=appt.id,
                outcome=AuditOutcome.SUCCESS,
                before_snapshot=before_snapshot,
                after_snapshot={
                    "patient_id": str(appt.patient_id),
                    "doctor_id": str(appt.doctor_id),
                    "department_id": str(appt.department_id),
                    "start_at": appt.start_at.isoformat(),
                    "end_at": appt.end_at.isoformat(),
                    "service_code": appt.service_code,
                    "status": appt.status,
                    "version": appt.version,
                },
                reason=validated_data.get("reason", ""),
            )
            _emit_appointment_notification_outbox(
                appointment=appt,
                template_code="apt_rescheduled",
                correlation_id=getattr(request, "request_id", None),
                occurred_at=now,
            )
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=200,
                response_body=detail,
            )
            return detail

    try:
        detail = _run_with_pg_retry(_attempt_reschedule)
    except Exception as exc:
        err_code = getattr(exc, "code", None) or exc.__class__.__name__
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(err_code),
        )
        raise

    return AppointmentMutationResult(status_code=200, payload=detail)


def cancel_appointment(
    request,
    appointment_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> AppointmentMutationResult:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    appt_uuid = _parse_uuid_or_404(appointment_id_raw, "Appointment")
    actor_user = request.user
    role_code, _ = _caller_role_and_dept(request)

    reason_clean = (validated_data.get("reason") or "").strip()
    if not reason_clean:
        raise ValidationError({"reason": ["Cancellation reason cannot be blank."]})

    request_sha256 = compute_request_sha256(
        {"appointment_id": str(appt_uuid), "reason": reason_clean}
    )
    lease = acquire_idempotency_lease(
        scope=f"FR-APT:cancel:{appt_uuid}",
        actor_user=actor_user,
        idempotency_key=idempotency_key,
        request_sha256=request_sha256,
    )
    if lease.outcome == "replay":
        return AppointmentMutationResult(status_code=200, payload=lease.cached_body or {})

    now = timezone.now()

    def _attempt_cancel() -> dict[str, Any]:
        with transaction.atomic():
            appt = (
                Appointment.objects.select_for_update(of=("self",))
                .select_related("patient", "doctor", "doctor__user", "department")
                .filter(id=appt_uuid)
                .first()
            )
            if appt is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Appointment was not found.",
                    status_code=404,
                )

            if appt.status not in CANCELLABLE_APPOINTMENT_STATUSES:
                raise NextCareApiError(
                    code="APPOINTMENT_INVALID_TRANSITION",
                    message=(
                        f"Appointment with status '{appt.status}' cannot be cancelled."
                    ),
                    status_code=409,
                )

            before_snapshot = {"status": appt.status, "version": appt.version}

            appt.status = AppointmentStatus.CANCELLED
            appt.cancel_reason = reason_clean
            appt.cancelled_by = actor_user
            appt.cancelled_at = now
            appt.version += 1
            appt.save(
                update_fields=[
                    "status",
                    "cancel_reason",
                    "cancelled_by",
                    "cancelled_at",
                    "version",
                    "updated_at",
                ]
            )

            appt = _appointment_detail_queryset().get(id=appt.id)
            detail = AppointmentDetailSerializer(appt).data

            record_audit_event(
                request=request,
                actor_user=actor_user,
                actor_role_code=role_code,
                action="appointment.cancelled",
                module_code="FR-APT",
                resource_type="Appointment",
                resource_id=appt.id,
                outcome=AuditOutcome.SUCCESS,
                before_snapshot=before_snapshot,
                after_snapshot={
                    "patient_id": str(appt.patient_id),
                    "status": appt.status,
                    "cancel_reason": appt.cancel_reason,
                    "cancelled_at": appt.cancelled_at.isoformat() if appt.cancelled_at else None,
                    "version": appt.version,
                },
                reason=reason_clean,
            )
            _emit_appointment_notification_outbox(
                appointment=appt,
                template_code="apt_cancelled",
                correlation_id=getattr(request, "request_id", None),
                occurred_at=now,
            )
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=200,
                response_body=detail,
            )
            return detail

    try:
        detail = _run_with_pg_retry(_attempt_cancel)
    except Exception as exc:
        err_code = getattr(exc, "code", None) or exc.__class__.__name__
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(err_code),
        )
        raise

    return AppointmentMutationResult(status_code=200, payload=detail)
