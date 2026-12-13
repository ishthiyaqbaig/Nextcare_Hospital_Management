import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.apps import apps as django_apps
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from redis.exceptions import RedisError
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.administration.models import Department, ServiceCatalog
from apps.administration.services import allocate_sequence_number
from apps.appointments.models import (
    Appointment,
    AppointmentStatus,
    DoctorProfile,
    QueueToken,
    QueueTokenStatus,
    VisitType,
)
from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.queries import parse_ordering_param
from apps.common.realtime import (
    RealtimePayloadError,
    emit_workspace_event,
    get_approved_counters_for_department,
    is_valid_counter_label,
)
from apps.iam.models import AccountState, PermissionAction, WorkspaceGrant
from apps.iam.services import active_grants_for_user, has_scoped_permission
from apps.integration.models import IntegrationOutbox
from apps.integration.services import schedule_outbox_dispatch
from apps.patients.models import IdentityStatus

from .models import ConsultationServiceSnapshotStatus, Encounter, EncounterStatus

logger = logging.getLogger("nextcare.opd")

IST_ZONE = ZoneInfo("Asia/Kolkata")
OPD_WORKLIST_ALLOWED_ORDERINGS = (
    "created_at",
    "-created_at",
    "started_at",
    "-started_at",
    "encounter_number",
    "-encounter_number",
)

DEFAULT_OPD_TRANSITION_PERMISSIONS: tuple[tuple[str, str, str], ...] = (
    ("FR-OPD", "encounter", PermissionAction.UPDATE),
)

DEFAULT_OPD_READ_PERMISSIONS: tuple[tuple[str, str, str], ...] = (
    ("FR-OPD", "encounter", PermissionAction.VIEW),
)

QUEUE_CLINICAL_PERMISSIONS: tuple[tuple[str, str, str], ...] = (
    ("FR-QUE", "queue_token", PermissionAction.UPDATE),
)

UNCONFIGURED_CONSULT_DESCRIPTION = "OPD Consultation (default service unconfigured)"
LEGACY_UNKNOWN_CONSULT_DESCRIPTION = "OPD Consultation (historical pre-snapshot record)"
CONSULTATION_SERVICE_CATEGORY = "CONSULTATION"


@dataclass(frozen=True)
class AuthorizedDoctorContext:
    """Validated active R-03 clinician, DoctorProfile, and matching Doctor grant."""

    user: object
    doctor_profile: DoctorProfile
    grant: WorkspaceGrant
    department_id: uuid.UUID
    role_code: str


def _extract_actor_and_grant(
    *,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
):
    resolved_user = actor_user if actor_user is not None else getattr(request, "user", None)
    resolved_grant = actor_grant
    if resolved_grant is None and request is not None:
        resolved_grant = getattr(request, "active_grant", None)
        if resolved_grant is None:
            session = getattr(request, "auth", None)
            if session is not None:
                resolved_grant = getattr(session, "active_grant", None)
    return resolved_user, resolved_grant


def _record_denial_and_raise(
    *,
    request=None,
    actor_user=None,
    actor_role_code: str = "",
    module_code: str = "FR-OPD",
    resource_type: str = "Encounter",
    resource_id=None,
    reason: str,
    message: str,
    record_denial_audit: bool = True,
    denial_sink: dict | None = None,
) -> None:
    payload = {
        "request": request,
        "actor_user": (
            actor_user
            if actor_user is not None and getattr(actor_user, "is_authenticated", False)
            else None
        ),
        "actor_role_code": actor_role_code,
        "action": "auth.permission_denied",
        "module_code": module_code,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "outcome": AuditOutcome.DENIED,
        "reason": reason,
    }
    if denial_sink is not None:
        denial_sink.clear()
        denial_sink.update(payload)
    elif record_denial_audit:
        record_audit_event(**payload)
    raise PermissionDenied(message)


def resolve_active_r03_doctor_context(
    *,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
    required_permissions: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = DEFAULT_OPD_READ_PERMISSIONS,
    target_department_id: uuid.UUID | None = None,
    target_resource_id: uuid.UUID | None = None,
    audit_module_code: str = "FR-OPD",
    audit_resource_type: str = "Encounter",
    record_denial_audit: bool = True,
    denial_sink: dict | None = None,
) -> AuthorizedDoctorContext:
    """Verify active R-03 user, active DoctorProfile, unrevoked/unexpired Doctor grant, and IAM RBAC."""
    user, grant = _extract_actor_and_grant(
        request=request, actor_user=actor_user, actor_grant=actor_grant
    )
    fallback_role = ""
    if grant is not None and getattr(grant, "user_role", None) is not None:
        fallback_role = grant.user_role.role.code

    if (
        not user
        or not getattr(user, "is_authenticated", False)
        or not getattr(user, "is_active", False)
        or getattr(user, "account_state", None) != AccountState.ACTIVE
    ):
        _record_denial_and_raise(
            request=request,
            actor_user=user,
            actor_role_code=fallback_role,
            module_code=audit_module_code,
            resource_type=audit_resource_type,
            resource_id=target_resource_id,
            reason="inactive_or_unauthenticated_doctor",
            message="Authenticated active clinician account is required.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    doctor_profile = (
        DoctorProfile.objects.select_related("user", "department")
        .filter(user=user)
        .first()
    )
    if (
        doctor_profile is None
        or not doctor_profile.user.is_active
        or doctor_profile.user.account_state != AccountState.ACTIVE
        or not doctor_profile.department.is_active
        or not doctor_profile.department.is_clinical
    ):
        _record_denial_and_raise(
            request=request,
            actor_user=user,
            actor_role_code=fallback_role,
            module_code=audit_module_code,
            resource_type=audit_resource_type,
            resource_id=target_resource_id,
            reason="missing_or_inactive_doctor_profile",
            message="Active assigned doctor profile in a clinical department is required.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    grants_qs = active_grants_for_user(user).filter(
        workspace__slug="doctor",
        user_role__role__code="R-03",
        user_role__department_id=doctor_profile.department_id,
    )
    if grant is not None:
        grants_qs = grants_qs.filter(id=grant.id)

    active_grant = grants_qs.first()
    if active_grant is None:
        _record_denial_and_raise(
            request=request,
            actor_user=user,
            actor_role_code=fallback_role or "R-03",
            module_code=audit_module_code,
            resource_type=audit_resource_type,
            resource_id=target_resource_id,
            reason="inactive_revoked_expired_or_mismatched_doctor_grant",
            message="Active, unrevoked departmental Doctor workspace grant is required.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    if (
        target_department_id is not None
        and doctor_profile.department_id != target_department_id
    ):
        _record_denial_and_raise(
            request=request,
            actor_user=user,
            actor_role_code="R-03",
            module_code=audit_module_code,
            resource_type=audit_resource_type,
            resource_id=target_resource_id,
            reason=f"cross_department_access:{target_department_id}",
            message="Cross-department clinical access is not permitted.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    if required_permissions:
        authorized = any(
            has_scoped_permission(
                user,
                active_grant,
                module_code=mod,
                resource_code=res,
                action=act,
                department_id=doctor_profile.department_id,
            )
            for mod, res, act in required_permissions
        )
        if not authorized:
            perms_label = ",".join(
                f"{mod}:{res}:{act}" for mod, res, act in required_permissions
            )
            _record_denial_and_raise(
                request=request,
                actor_user=user,
                actor_role_code="R-03",
                module_code=audit_module_code,
                resource_type=audit_resource_type,
                resource_id=target_resource_id,
                reason=f"missing_permission:{perms_label}",
                message="Required clinical permission scope is not granted.",
                record_denial_audit=record_denial_audit,
                denial_sink=denial_sink,
            )

    return AuthorizedDoctorContext(
        user=user,
        doctor_profile=doctor_profile,
        grant=active_grant,
        department_id=doctor_profile.department_id,
        role_code="R-03",
    )


def authorize_doctor_filter_params(
    doctor_ctx: AuthorizedDoctorContext,
    *,
    requested_doctor_id: uuid.UUID | None = None,
    requested_department_id: uuid.UUID | None = None,
    request=None,
    audit_module_code: str = "FR-OPD",
    audit_resource_type: str = "Encounter",
) -> None:
    """Reject client-supplied doctor_id or department_id values that diverge from R-03 context."""
    if (
        requested_department_id is not None
        and requested_department_id != doctor_ctx.department_id
    ):
        _record_denial_and_raise(
            request=request,
            actor_user=doctor_ctx.user,
            actor_role_code=doctor_ctx.role_code,
            module_code=audit_module_code,
            resource_type=audit_resource_type,
            reason=f"client_department_override_denied:{requested_department_id}",
            message="Requested department filter is outside your authorized department.",
        )
    if (
        requested_doctor_id is not None
        and requested_doctor_id != doctor_ctx.doctor_profile.id
    ):
        _record_denial_and_raise(
            request=request,
            actor_user=doctor_ctx.user,
            actor_role_code=doctor_ctx.role_code,
            module_code=audit_module_code,
            resource_type=audit_resource_type,
            reason=f"client_doctor_override_denied:{requested_doctor_id}",
            message="Access to another doctor's clinical worklist is not permitted.",
        )


def authorize_doctor_encounter_access(
    encounter: Encounter,
    *,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
    doctor_ctx: AuthorizedDoctorContext | None = None,
    required_permissions: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = DEFAULT_OPD_TRANSITION_PERMISSIONS,
    audit_module_code: str = "FR-OPD",
    record_denial_audit: bool = True,
    denial_sink: dict | None = None,
) -> AuthorizedDoctorContext:
    """Enforce strict assigned-doctor + active departmental grant access on an Encounter."""
    ctx = doctor_ctx or resolve_active_r03_doctor_context(
        request=request,
        actor_user=actor_user,
        actor_grant=actor_grant,
        required_permissions=required_permissions,
        target_department_id=encounter.department_id,
        target_resource_id=encounter.id,
        audit_module_code=audit_module_code,
        audit_resource_type="Encounter",
        record_denial_audit=record_denial_audit,
        denial_sink=denial_sink,
    )

    if encounter.doctor_id is None:
        _record_denial_and_raise(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            module_code=audit_module_code,
            resource_type="Encounter",
            resource_id=encounter.id,
            reason="unassigned_encounter_denied",
            message="Encounter has no assigned doctor and cannot be accessed.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    assigned_doctor = encounter.doctor
    if (
        assigned_doctor is None
        or not assigned_doctor.user.is_active
        or assigned_doctor.user.account_state != AccountState.ACTIVE
        or assigned_doctor.department_id != encounter.department_id
    ):
        _record_denial_and_raise(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            module_code=audit_module_code,
            resource_type="Encounter",
            resource_id=encounter.id,
            reason="inactive_or_inconsistent_encounter_doctor",
            message="Assigned encounter doctor context is inactive or inconsistent.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    if ctx.department_id != encounter.department_id:
        _record_denial_and_raise(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            module_code=audit_module_code,
            resource_type="Encounter",
            resource_id=encounter.id,
            reason=f"cross_department_encounter:{encounter.department_id}",
            message="Cross-department encounter access is not permitted.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    if (
        encounter.doctor_id != ctx.doctor_profile.id
        or assigned_doctor.user_id != ctx.user.id
    ):
        _record_denial_and_raise(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            module_code=audit_module_code,
            resource_type="Encounter",
            resource_id=encounter.id,
            reason=f"not_assigned_doctor:{encounter.id}",
            message="Only the assigned doctor may access or operate on this encounter.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    return ctx


def filter_encounters_for_doctor(
    *,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
    queryset=None,
    required_permissions: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = DEFAULT_OPD_READ_PERMISSIONS,
    requested_doctor_id: uuid.UUID | None = None,
    requested_department_id: uuid.UUID | None = None,
):
    """Return Encounters restricted to caller's active DoctorProfile & department (excludes unassigned)."""
    ctx = resolve_active_r03_doctor_context(
        request=request,
        actor_user=actor_user,
        actor_grant=actor_grant,
        required_permissions=required_permissions,
        audit_module_code="FR-OPD",
        audit_resource_type="Encounter",
    )
    authorize_doctor_filter_params(
        ctx,
        requested_doctor_id=requested_doctor_id,
        requested_department_id=requested_department_id,
        request=request,
    )
    base_qs = (
        queryset
        if queryset is not None
        else Encounter.objects.select_related(
            "patient", "appointment", "doctor", "doctor__user", "department"
        )
    )
    return base_qs.filter(
        doctor_id=ctx.doctor_profile.id,
        doctor__isnull=False,
        department_id=ctx.department_id,
    )


def _encounter_detail_queryset():
    return Encounter.objects.select_related(
        "patient",
        "appointment",
        "doctor",
        "doctor__user",
        "doctor__default_service",
        "department",
    ).prefetch_related(
        Prefetch(
            "queue_tokens",
            queryset=QueueToken.objects.order_by("-created_at"),
        )
    )


def _parse_encounter_uuid_or_404(raw_id: uuid.UUID | str, label: str = "Encounter") -> uuid.UUID:
    if isinstance(raw_id, uuid.UUID):
        return raw_id
    try:
        return uuid.UUID(str(raw_id))
    except (ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message=f"{label} was not found.",
            status_code=404,
        ) from exc


def get_authorized_encounter_for_doctor(
    encounter_id: uuid.UUID | str,
    *,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
    required_permissions: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = DEFAULT_OPD_READ_PERMISSIONS,
    for_update: bool = False,
) -> tuple[Encounter, AuthorizedDoctorContext]:
    """Fetch an Encounter and enforce strict assigned-doctor authorization."""
    enc_uuid = _parse_encounter_uuid_or_404(encounter_id, "Encounter")
    qs = _encounter_detail_queryset()
    if for_update:
        qs = qs.select_for_update(of=("self",))
    encounter = qs.filter(id=enc_uuid).first()
    if encounter is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Encounter was not found.",
            status_code=404,
        )
    ctx = authorize_doctor_encounter_access(
        encounter,
        request=request,
        actor_user=actor_user,
        actor_grant=actor_grant,
        required_permissions=required_permissions,
    )
    return encounter, ctx


def list_opd_encounters_queryset(request, *, worklist_mode: bool = False):
    """List strict assigned-doctor Encounters / OPD Worklist for active R-03 clinicians."""
    raw_doc = (request.query_params.get("doctor_id") or "").strip()
    raw_dept = (request.query_params.get("department_id") or "").strip()
    req_doc_id = _parse_encounter_uuid_or_404(raw_doc, "Doctor") if raw_doc else None
    req_dept_id = _parse_encounter_uuid_or_404(raw_dept, "Department") if raw_dept else None

    queryset = filter_encounters_for_doctor(
        request=request,
        queryset=_encounter_detail_queryset(),
        required_permissions=DEFAULT_OPD_READ_PERMISSIONS,
        requested_doctor_id=req_doc_id,
        requested_department_id=req_dept_id,
    )

    patient_raw = (request.query_params.get("patient_id") or "").strip()
    if patient_raw:
        queryset = queryset.filter(
            patient_id=_parse_encounter_uuid_or_404(patient_raw, "Patient")
        )

    status_raw = (request.query_params.get("status") or "").strip()
    if status_raw:
        if status_raw not in EncounterStatus.values:
            raise ValidationError({"status": [f"Unsupported status '{status_raw}'."]})
        queryset = queryset.filter(status=status_raw)
    elif worklist_mode:
        include_completed = (
            (request.query_params.get("include_completed") or "").strip().lower()
            in ("1", "true", "yes")
        )
        if not include_completed:
            queryset = queryset.filter(
                status__in=(EncounterStatus.DRAFT, EncounterStatus.IN_PROGRESS)
            )

    visit_raw = (request.query_params.get("visit_type") or "").strip()
    if visit_raw:
        if visit_raw not in VisitType.values:
            raise ValidationError({"visit_type": [f"Unsupported visit_type '{visit_raw}'."]})
        queryset = queryset.filter(visit_type=visit_raw)

    date_raw = (request.query_params.get("date") or "").strip()
    if date_raw:
        parsed_date = parse_date(date_raw)
        if parsed_date is None:
            raise ValidationError({"date": ["date must be YYYY-MM-DD format."]})
        day_start = datetime.combine(parsed_date, time.min, tzinfo=IST_ZONE)
        day_end = day_start + timedelta(days=1)
        queryset = queryset.filter(
            Q(appointment__appointment_date=parsed_date)
            | Q(appointment__isnull=True, created_at__gte=day_start, created_at__lt=day_end)
        )

    search = (request.query_params.get("search") or "").strip()
    if search:
        queryset = queryset.filter(
            Q(encounter_number__icontains=search)
            | Q(patient__uhid__icontains=search)
            | Q(patient__first_name__icontains=search)
            | Q(patient__last_name__icontains=search)
        )

    default_order = "created_at" if worklist_mode else "-created_at"
    ordering = parse_ordering_param(
        request, allowed=OPD_WORKLIST_ALLOWED_ORDERINGS, default=default_order
    )
    return queryset.order_by(ordering, "id")


def update_opd_encounter(
    request,
    encounter_id_raw: str,
    validated_data: dict[str, Any],
) -> Encounter:
    """Update permitted operational fields (`reason`, `follow_up`) on non-completed Encounter."""
    enc_uuid = _parse_encounter_uuid_or_404(encounter_id_raw, "Encounter")
    denial_sink: dict[str, Any] = {}
    try:
        with transaction.atomic():
            encounter = (
                _encounter_detail_queryset()
                .select_for_update(of=("self",))
                .filter(id=enc_uuid)
                .first()
            )
            if encounter is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Encounter was not found.",
                    status_code=404,
                )

            ctx = authorize_doctor_encounter_access(
                encounter,
                request=request,
                required_permissions=DEFAULT_OPD_TRANSITION_PERMISSIONS,
                audit_module_code="FR-OPD",
                record_denial_audit=False,
                denial_sink=denial_sink,
            )

            if encounter.status == EncounterStatus.COMPLETED:
                raise NextCareApiError(
                    code="INVALID_ENCOUNTER_STATE",
                    message="Completed encounter cannot be modified.",
                    status_code=409,
                )

            updated_fields: list[str] = []
            for field_name in ("reason", "follow_up"):
                if field_name in validated_data:
                    setattr(encounter, field_name, validated_data[field_name])
                    updated_fields.append(field_name)

            if updated_fields:
                encounter.save(update_fields=[*updated_fields, "updated_at"])
                record_audit_event(
                    request=request,
                    actor_user=ctx.user,
                    actor_role_code=ctx.role_code,
                    action="opd.encounter.updated",
                    module_code="FR-OPD",
                    resource_type="Encounter",
                    resource_id=encounter.id,
                    outcome=AuditOutcome.SUCCESS,
                    after_snapshot={
                        "status": encounter.status,
                        "updated_fields": updated_fields,
                    },
                )
    except PermissionDenied:
        if denial_sink:
            record_audit_event(**denial_sink)
        raise

    return _encounter_detail_queryset().get(id=enc_uuid)


def _validate_snapshot_service_row(
    svc: ServiceCatalog | None,
    *,
    code_label: str,
    department: Department,
) -> tuple[ServiceCatalog, str, str]:
    """Validate consultation service category & department compatibility for Encounter snapshot.

    Preserves inactive (`is_active=False`) services when otherwise valid so billing
    reconciliation receives the canonical service identity without blocking clinical care.
    """
    if svc is None:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=f"Selected consultation service '{code_label}' was not found.",
            status_code=400,
            field_errors={"service_code": [f"Unknown consultation service '{code_label}'."]},
        )
    if (svc.service_category or "").strip().upper() != CONSULTATION_SERVICE_CATEGORY:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=(
                f"Service '{svc.service_code}' has invalid category "
                f"'{svc.service_category}' for OPD consultation."
            ),
            status_code=400,
            field_errors={"service_code": ["Service must belong to CONSULTATION category."]},
        )
    if svc.department_id is not None and svc.department_id != department.id:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message=(
                f"Service '{svc.service_code}' is incompatible with "
                f"department '{department.code}'."
            ),
            status_code=400,
            field_errors={
                "service_code": [
                    f"Service '{svc.service_code}' is not valid for department '{department.code}'."
                ]
            },
        )
    clean_code = svc.service_code.strip()
    clean_name = (svc.name or clean_code).strip()[:200]
    return svc, clean_code, clean_name


def _resolve_encounter_service_snapshot(
    *,
    department: Department,
    doctor: DoctorProfile | None,
    appointment: Appointment | None = None,
    captured_at: datetime | None = None,
) -> tuple[ServiceCatalog | None, str | None, str | None, str, datetime]:
    """Resolve immutable Encounter consultation service snapshot per NC-DEC8-V3-B4-CD03-001.

    Precedence for appointment-linked Encounters:
      1. Explicit consultation service stored on Appointment (`appointment.service` / `service_code`).
      2. Only if no appointment service was selected: `doctor.default_service`.
    Walk-ins (`appointment is None`) capture `doctor.default_service`.
    """
    snap_at = captured_at or timezone.now()

    if appointment is not None:
        appt_code = (appointment.service_code or "").strip()
        if appointment.service_id is not None:
            svc, code, name = _validate_snapshot_service_row(
                appointment.service,
                code_label=appt_code or str(appointment.service_id),
                department=department,
            )
            return svc, code, name, ConsultationServiceSnapshotStatus.CAPTURED, snap_at
        if appt_code:
            svc_by_code = ServiceCatalog.objects.filter(service_code=appt_code).first()
            svc, code, name = _validate_snapshot_service_row(
                svc_by_code,
                code_label=appt_code,
                department=department,
            )
            return svc, code, name, ConsultationServiceSnapshotStatus.CAPTURED, snap_at

    if doctor is not None and doctor.default_service_id is not None:
        svc, code, name = _validate_snapshot_service_row(
            doctor.default_service,
            code_label=doctor.default_service.service_code,
            department=department,
        )
        return svc, code, name, ConsultationServiceSnapshotStatus.CAPTURED, snap_at

    return None, None, None, ConsultationServiceSnapshotStatus.UNCONFIGURED, snap_at


def ensure_encounter(appointment_id: uuid.UUID | str, *, actor_user=None) -> Encounter:
    """Direct internal service ensuring exactly one canonical Encounter per Appointment.

    Designed for atomic invocation inside check-in transactions and safe lookup/reuse
    by downstream OPD, Nursing (A), and Prescription (A) services without HTTP loopback.
    """
    try:
        appt_uuid = (
            appointment_id
            if isinstance(appointment_id, uuid.UUID)
            else uuid.UUID(str(appointment_id))
        )
    except (ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Appointment was not found.",
            status_code=404,
        ) from exc

    with transaction.atomic():
        appt = (
            Appointment.objects.select_for_update(of=("self",))
            .select_related(
                "patient",
                "doctor",
                "doctor__user",
                "doctor__default_service",
                "department",
                "service",
            )
            .filter(id=appt_uuid)
            .first()
        )
        if appt is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Appointment was not found.",
                status_code=404,
            )

        if appt.patient.identity_status == IdentityStatus.MERGED:
            raise NextCareApiError(
                code="PATIENT_IDENTITY_MERGED",
                message="Cannot create an encounter for a merged patient identity.",
                status_code=409,
            )

        if (
            not appt.department.is_active
            or not appt.department.is_clinical
            or appt.doctor.department_id != appt.department_id
        ):
            raise NextCareApiError(
                code="ENCOUNTER_INVALID_CONTEXT",
                message="Appointment doctor and department must be active and consistent.",
                status_code=409,
            )

        if not appt.doctor.user.is_active or appt.doctor.user.account_state != AccountState.ACTIVE:
            raise NextCareApiError(
                code="DOCTOR_UNAVAILABLE",
                message="Appointment doctor account is inactive.",
                status_code=409,
            )

        existing = (
            Encounter.objects.select_for_update()
            .filter(appointment=appt)
            .first()
        )
        if existing is not None:
            if (
                existing.patient_id != appt.patient_id
                or existing.doctor_id != appt.doctor_id
                or existing.department_id != appt.department_id
            ):
                raise NextCareApiError(
                    code="ENCOUNTER_CONTEXT_MISMATCH",
                    message="Existing encounter references diverge from canonical appointment.",
                    status_code=409,
                )
            return existing

        if appt.status in (
            AppointmentStatus.REQUESTED,
            AppointmentStatus.REJECTED,
            AppointmentStatus.CANCELLED,
            AppointmentStatus.NO_SHOW,
        ):
            raise NextCareApiError(
                code="APPOINTMENT_INVALID_TRANSITION",
                message=f"Cannot ensure encounter for '{appt.status}' appointment.",
                status_code=409,
            )

        svc, svc_code, svc_name, snap_status, snap_at = _resolve_encounter_service_snapshot(
            department=appt.department,
            doctor=appt.doctor,
            appointment=appt,
            captured_at=timezone.now(),
        )
        encounter_number, _, _ = allocate_sequence_number(
            "ENCOUNTER", default_prefix="ENC", default_padding=6
        )
        try:
            with transaction.atomic():
                return Encounter.objects.create(
                    encounter_number=encounter_number,
                    patient=appt.patient,
                    appointment=appt,
                    doctor=appt.doctor,
                    department=appt.department,
                    consultation_service=svc,
                    consultation_service_code=svc_code,
                    consultation_service_name=svc_name,
                    consultation_service_snapshot_status=snap_status,
                    consultation_service_snapshot_at=snap_at,
                    visit_type=appt.visit_type,
                    status=EncounterStatus.DRAFT,
                    reason=appt.remarks,
                    created_by=actor_user,
                )
        except IntegrityError:
            # Concurrent check-in safety: fetch committed row under unique constraint
            return Encounter.objects.select_for_update().get(appointment=appt)


def start_telemedicine_encounter(*, appointment, actor_user, reason, now):
    enc = ensure_encounter(appointment.pk, actor_user=actor_user)
    if enc.status != EncounterStatus.DRAFT:
        raise NextCareApiError(
            code="ENCOUNTER_INVALID_CONTEXT",
            message="A teleconsultation requires an unstarted encounter.", status_code=409,
        )
    enc.status = EncounterStatus.IN_PROGRESS
    enc.started_at = now
    enc.reason = reason[:300]
    enc.save(update_fields=["status", "started_at", "reason", "updated_at"])
    return enc


def complete_telemedicine_encounter(*, appointment, encounter_id, now):
    enc = Encounter.objects.select_for_update().filter(
        pk=encounter_id, appointment=appointment, patient_id=appointment.patient_id,
        doctor_id=appointment.doctor_id, department_id=appointment.department_id,
        status=EncounterStatus.IN_PROGRESS,
    ).first()
    if enc is None:
        raise NextCareApiError(
            code="ENCOUNTER_INVALID_CONTEXT",
            message="Teleconsultation encounter is inconsistent.", status_code=409,
        )
    enc.status = EncounterStatus.COMPLETED
    enc.completed_at = now
    enc.save(update_fields=["status", "completed_at", "updated_at"])
    return enc


def create_walkin_encounter_for_token(
    *,
    token: QueueToken,
    doctor: DoctorProfile,
    visit_type: str = VisitType.NEW,
    reason: str = "",
    actor_user=None,
) -> Encounter:
    """Create exactly one canonical Encounter originated from an unscheduled walk-in QueueToken.

    Caller must hold a row lock on `token` (`select_for_update`), confirm `token.appointment_id`
    is None, and have verified Reception (`R-05`) authorization and patient/department validity.
    """
    existing = (
        Encounter.objects.select_for_update(of=("self",))
        .filter(origin_queue_token=token)
        .first()
    )
    if existing is not None:
        if (
            existing.patient_id != token.patient_id
            or existing.department_id != token.department_id
            or existing.doctor_id != doctor.id
        ):
            raise NextCareApiError(
                code="QUEUE_ENCOUNTER_CONFLICT",
                message="Queue token already originated an Encounter with conflicting context.",
                status_code=409,
            )
        return existing

    svc, svc_code, svc_name, snap_status, snap_at = _resolve_encounter_service_snapshot(
        department=token.department,
        doctor=doctor,
        appointment=None,
        captured_at=timezone.now(),
    )
    encounter_number, _, _ = allocate_sequence_number(
        "ENCOUNTER", default_prefix="ENC", default_padding=6
    )
    try:
        with transaction.atomic():
            return Encounter.objects.create(
                encounter_number=encounter_number,
                patient=token.patient,
                appointment=None,
                origin_queue_token=token,
                doctor=doctor,
                department=token.department,
                consultation_service=svc,
                consultation_service_code=svc_code,
                consultation_service_name=svc_name,
                consultation_service_snapshot_status=snap_status,
                consultation_service_snapshot_at=snap_at,
                visit_type=visit_type,
                status=EncounterStatus.DRAFT,
                reason=(reason or "").strip()[:300],
                created_by=actor_user,
            )
    except IntegrityError as exc:
        existing_race = Encounter.objects.select_for_update(of=("self",)).get(
            origin_queue_token=token
        )
        if (
            existing_race.patient_id != token.patient_id
            or existing_race.department_id != token.department_id
            or existing_race.doctor_id != doctor.id
        ):
            raise NextCareApiError(
                code="QUEUE_ENCOUNTER_CONFLICT",
                message="Queue token already originated an Encounter with conflicting context.",
                status_code=409,
            ) from exc
        return existing_race


def _build_realtime_envelope(
    *,
    event_type: str,
    resource_type: str,
    resource_id: uuid.UUID,
    version: int,
    occurred_at: datetime,
    correlation_id: uuid.UUID,
    department_id: uuid.UUID,
    status_value: str,
    display_token: str | None = None,
    counter_label: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "schema_version": 1,
        "resource_type": resource_type,
        "resource_id": str(resource_id),
        "version": int(version),
        "occurred_at": occurred_at.isoformat(),
        "correlation_id": str(correlation_id),
        "department_id": str(department_id),
        "status": status_value,
    }
    if display_token:
        payload["display_token"] = display_token
    if counter_label:
        approved = get_approved_counters_for_department(str(department_id))
        if counter_label in approved and is_valid_counter_label(counter_label):
            payload["counter_label"] = counter_label
    return payload


def _record_realtime_outbox_event(
    *,
    payload: dict[str, Any],
    aggregate_type: str,
    aggregate_id: uuid.UUID,
    occurred_at: datetime,
) -> None:
    IntegrationOutbox.objects.create(
        event_id=uuid.UUID(payload["event_id"]),
        event_type=payload["event_type"],
        schema_version=payload["schema_version"],
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=payload,
        occurred_at=occurred_at,
        available_at=occurred_at,
        correlation_id=uuid.UUID(payload["correlation_id"]),
    )


def _safe_emit_realtime_envelopes(envelopes: list[dict[str, Any]]) -> None:
    for payload in envelopes:
        for group_name in ("workspace_reception", "workspace_doctor"):
            try:
                emit_workspace_event(group_name, payload)
            except RealtimePayloadError:
                raise
            except (OSError, ConnectionError, TimeoutError, RedisError) as exc:
                logger.warning(
                    "opd_ws_emit_skipped group=%s reason=%s",
                    group_name,
                    exc.__class__.__name__,
                )


def _resolve_consultation_service_payload(encounter: Encounter) -> tuple[str | None, str]:
    """Resolve INT-02 consultation service_code and description strictly from Encounter snapshot."""
    snap_status = encounter.consultation_service_snapshot_status
    if snap_status == ConsultationServiceSnapshotStatus.CAPTURED:
        code = (encounter.consultation_service_code or "").strip() or None
        desc = (
            encounter.consultation_service_name
            or code
            or UNCONFIGURED_CONSULT_DESCRIPTION
        ).strip()[:240]
        return code, desc
    if snap_status == ConsultationServiceSnapshotStatus.UNCONFIGURED:
        return None, UNCONFIGURED_CONSULT_DESCRIPTION
    return None, LEGACY_UNKNOWN_CONSULT_DESCRIPTION


def _create_int02_consultation_outbox(
    *,
    encounter: Encounter,
    actor_user,
    occurred_at: datetime,
    correlation_id: uuid.UUID,
) -> IntegrationOutbox:
    """Create canonical billing.charge_requested.v1 INT-02 outbox row inside caller tx."""
    if IntegrationOutbox.objects.filter(
        event_type="billing.charge_requested.v1",
        aggregate_type="Encounter",
        aggregate_id=encounter.id,
    ).exists():
        raise NextCareApiError(
            code="DUPLICATE_CONSULTATION_CHARGE",
            message="Consultation charge outbox event already exists for this encounter.",
            status_code=409,
        )

    service_code, description = _resolve_consultation_service_payload(encounter)
    event_id = uuid.uuid4()
    payload = {
        "event_id": str(event_id),
        "source_module": "FR-OPD",
        "source_record_id": str(encounter.id),
        "charge_key": "opd-consult",
        "patient_id": str(encounter.patient_id),
        "encounter_id": str(encounter.id),
        "admission_id": None,
        "service_code": service_code,
        "description": description,
        "quantity": "1.000",
        "unit_price": None,
        "discount_amount": "0.00",
        "tax_code": None,
        "performed_at": occurred_at.isoformat(),
        "ordered_by_user_id": str(actor_user.id),
        "approved_by_user_id": None,
        "idempotency_key": f"opd-enc-{encounter.id}",
        "correlation_id": str(correlation_id),
    }
    return IntegrationOutbox.objects.create(
        event_id=event_id,
        event_type="billing.charge_requested.v1",
        schema_version=1,
        aggregate_type="Encounter",
        aggregate_id=encounter.id,
        payload=payload,
        occurred_at=occurred_at,
        available_at=occurred_at,
        correlation_id=correlation_id,
    )


def _execute_consultation_transition(
    *,
    target_action: str,
    encounter_id: uuid.UUID | str,
    actor_user=None,
    actor_role_code: str = "",
    grant_department_id: uuid.UUID | None = None,
    actor_grant: WorkspaceGrant | None = None,
    request=None,
    required_permissions: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = DEFAULT_OPD_TRANSITION_PERMISSIONS,
    audit_module_code: str = "FR-OPD",
    record_denial_audit: bool = True,
    denial_sink: dict | None = None,
    expected_token_id: uuid.UUID | None = None,
    expected_token_version: int | None = None,
    strict_direct_start: bool = False,
) -> Encounter:
    """Canonical atomic start/complete service shared by OPD endpoints and Queue delegation.

    Enforces consistent row-lock ordering (Appointment -> Encounter -> QueueToken),
    strict assigned-doctor authorization, synchronized Encounter/Appointment/QueueToken
    states, durable AuditEvent(s), and single INT-02 IntegrationOutbox emission +
    on_commit dispatch via schedule_outbox_dispatch on completion.
    """
    enc_uuid = _parse_encounter_uuid_or_404(encounter_id, "Encounter")
    resolved_user, resolved_grant = _extract_actor_and_grant(
        request=request, actor_user=actor_user, actor_grant=actor_grant
    )
    local_sink: dict[str, Any] = {} if denial_sink is None else denial_sink

    if actor_role_code and actor_role_code != "R-03":
        if record_denial_audit:
            _record_denial_and_raise(
                request=request,
                actor_user=resolved_user,
                actor_role_code=actor_role_code,
                module_code=audit_module_code,
                resource_type="Encounter",
                resource_id=enc_uuid,
                reason=f"role_forbidden:{actor_role_code}",
                message=f"Only authorized clinicians (R-03) may {target_action} encounters.",
            )
        _record_denial_and_raise(
            request=request,
            actor_user=resolved_user,
            actor_role_code=actor_role_code,
            module_code=audit_module_code,
            resource_type="Encounter",
            resource_id=enc_uuid,
            reason=f"role_forbidden:{actor_role_code}",
            message=f"Only authorized clinicians (R-03) may {target_action} encounters.",
            record_denial_audit=False,
            denial_sink=local_sink,
        )

    now = timezone.now()
    corr_id = (getattr(request, "request_id", None) if request is not None else None) or uuid.uuid4()

    try:
        with transaction.atomic():
            # Pre-read appointment_id to maintain strict global lock order:
            # Appointment -> Encounter -> QueueToken (prevents deadlocks between OPD & Queue paths).
            appt_ref_id = (
                Encounter.objects.filter(id=enc_uuid)
                .values_list("appointment_id", flat=True)
                .first()
            )
            appt: Appointment | None = None
            if appt_ref_id is not None:
                appt = (
                    Appointment.objects.select_for_update(of=("self",))
                    .filter(id=appt_ref_id)
                    .first()
                )

            encounter = (
                Encounter.objects.select_for_update(of=("self",))
                .select_related(
                    "patient",
                    "appointment",
                    "doctor",
                    "doctor__user",
                    "doctor__default_service",
                    "department",
                )
                .filter(id=enc_uuid)
                .first()
            )
            if encounter is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message=(
                        "Linked encounter was not found."
                        if expected_token_id is not None
                        else "Encounter was not found."
                    ),
                    status_code=404,
                )

            if appt is None and encounter.appointment_id is not None:
                appt = (
                    Appointment.objects.select_for_update(of=("self",))
                    .filter(id=encounter.appointment_id)
                    .first()
                )

            locked_tokens: list[QueueToken] = []
            primary_token: QueueToken | None = None
            if expected_token_id is not None:
                primary_token = (
                    QueueToken.objects.select_for_update(of=("self",))
                    .filter(id=expected_token_id)
                    .first()
                )
                if primary_token is None or primary_token.encounter_id != encounter.id:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Queue token was not found.",
                        status_code=404,
                    )
                locked_tokens = [primary_token]
            else:
                locked_tokens = list(
                    QueueToken.objects.select_for_update(of=("self",))
                    .filter(encounter_id=encounter.id)
                    .exclude(
                        status__in=(QueueTokenStatus.COMPLETED, QueueTokenStatus.CANCELLED)
                    )
                    .order_by("id")
                )

            if (
                grant_department_id is not None
                and grant_department_id != encounter.department_id
            ):
                _record_denial_and_raise(
                    request=request,
                    actor_user=resolved_user,
                    actor_role_code=actor_role_code or "R-03",
                    module_code=audit_module_code,
                    resource_type="Encounter",
                    resource_id=encounter.id,
                    reason=f"cross_department_access:{encounter.department_id}",
                    message="Cross-department encounter transition is not permitted.",
                    record_denial_audit=False,
                    denial_sink=local_sink,
                )

            ctx = authorize_doctor_encounter_access(
                encounter,
                request=request,
                actor_user=resolved_user,
                actor_grant=resolved_grant,
                required_permissions=required_permissions,
                audit_module_code=audit_module_code,
                record_denial_audit=False,
                denial_sink=local_sink,
            )

            if primary_token is not None:
                if primary_token.department_id != ctx.department_id:
                    _record_denial_and_raise(
                        request=request,
                        actor_user=ctx.user,
                        actor_role_code=ctx.role_code,
                        module_code=audit_module_code,
                        resource_type="QueueToken",
                        resource_id=primary_token.id,
                        reason=f"cross_department_access:{primary_token.department_id}",
                        message="Cross-department queue token access is not permitted.",
                        record_denial_audit=False,
                        denial_sink=local_sink,
                    )
                if primary_token.doctor_id is None:
                    _record_denial_and_raise(
                        request=request,
                        actor_user=ctx.user,
                        actor_role_code=ctx.role_code,
                        module_code=audit_module_code,
                        resource_type="QueueToken",
                        resource_id=primary_token.id,
                        reason="unassigned_queue_token",
                        message="Unassigned queue tokens cannot be started or completed by a doctor.",
                        record_denial_audit=False,
                        denial_sink=local_sink,
                    )
                if primary_token.doctor_id != ctx.doctor_profile.id:
                    _record_denial_and_raise(
                        request=request,
                        actor_user=ctx.user,
                        actor_role_code=ctx.role_code,
                        module_code=audit_module_code,
                        resource_type="QueueToken",
                        resource_id=primary_token.id,
                        reason=f"non_assigned_doctor_access:{primary_token.doctor_id}",
                        message="Queue token is assigned to a different clinician.",
                        record_denial_audit=False,
                        denial_sink=local_sink,
                    )
                if (
                    expected_token_version is not None
                    and primary_token.version != expected_token_version
                ):
                    raise NextCareApiError(
                        code="VERSION_CONFLICT",
                        message="Queue token has been modified concurrently.",
                        status_code=409,
                    )
                allowed_token_from = (
                    (QueueTokenStatus.CALLED, QueueTokenStatus.RECALLED)
                    if target_action == "start"
                    else (QueueTokenStatus.IN_SERVICE,)
                )
                if primary_token.status not in allowed_token_from:
                    raise NextCareApiError(
                        code="QUEUE_INVALID_TRANSITION",
                        message=(
                            f"Cannot '{target_action}' token from status "
                            f"'{primary_token.status}'."
                        ),
                        status_code=409,
                    )

            ws_outbox_events: list[dict[str, Any]] = []
            charge_outbox: IntegrationOutbox | None = None

            if target_action == "start":
                if encounter.status == EncounterStatus.COMPLETED:
                    raise NextCareApiError(
                        code="INVALID_ENCOUNTER_STATE",
                        message="Completed encounter cannot be restarted.",
                        status_code=409,
                    )
                if encounter.status == EncounterStatus.IN_PROGRESS and strict_direct_start:
                    raise NextCareApiError(
                        code="INVALID_ENCOUNTER_STATE",
                        message="Encounter is already in progress.",
                        status_code=409,
                    )
                before_enc_status = encounter.status
                if encounter.status == EncounterStatus.DRAFT:
                    encounter.status = EncounterStatus.IN_PROGRESS
                    encounter.started_at = encounter.started_at or now
                    encounter.save(update_fields=["status", "started_at", "updated_at"])

                for tok in locked_tokens:
                    if tok.status not in (
                        QueueTokenStatus.WAITING,
                        QueueTokenStatus.CALLED,
                        QueueTokenStatus.RECALLED,
                        QueueTokenStatus.SKIPPED,
                        QueueTokenStatus.IN_SERVICE,
                    ):
                        continue
                    before_tok_status = tok.status
                    before_tok_ver = tok.version
                    if tok.status != QueueTokenStatus.IN_SERVICE:
                        tok.status = QueueTokenStatus.IN_SERVICE
                        tok.started_at = tok.started_at or now
                        tok.version += 1
                        tok.save(update_fields=["status", "started_at", "version", "updated_at"])
                        record_audit_event(
                            request=request,
                            actor_user=ctx.user,
                            actor_role_code=ctx.role_code,
                            action="queue.token.started",
                            module_code="FR-QUE",
                            resource_type="QueueToken",
                            resource_id=tok.id,
                            outcome=AuditOutcome.SUCCESS,
                            before_snapshot={"status": before_tok_status, "version": before_tok_ver},
                            after_snapshot={
                                "status": tok.status,
                                "version": tok.version,
                                "display_token": tok.display_token,
                                "counter_label": tok.counter_label,
                            },
                        )
                        tok_ws = _build_realtime_envelope(
                            event_type="queue.token.started",
                            resource_type="queue_token",
                            resource_id=tok.id,
                            version=tok.version,
                            occurred_at=now,
                            correlation_id=corr_id,
                            department_id=tok.department_id,
                            status_value=tok.status,
                            display_token=tok.display_token,
                            counter_label=tok.counter_label or None,
                        )
                        ws_outbox_events.append(tok_ws)
                        _record_realtime_outbox_event(
                            payload=tok_ws,
                            aggregate_type="QueueToken",
                            aggregate_id=tok.id,
                            occurred_at=now,
                        )

                if appt is not None and appt.status in (
                    AppointmentStatus.REQUESTED,
                    AppointmentStatus.CONFIRMED,
                    AppointmentStatus.CHECKED_IN,
                    AppointmentStatus.WAITING,
                ):
                    appt.status = AppointmentStatus.IN_CONSULTATION
                    appt.version += 1
                    appt.save(update_fields=["status", "version", "updated_at"])
                    appt_ws = _build_realtime_envelope(
                        event_type="appointment.status_changed",
                        resource_type="appointment",
                        resource_id=appt.id,
                        version=appt.version,
                        occurred_at=now,
                        correlation_id=corr_id,
                        department_id=appt.department_id,
                        status_value=appt.status,
                    )
                    ws_outbox_events.append(appt_ws)
                    _record_realtime_outbox_event(
                        payload=appt_ws,
                        aggregate_type="Appointment",
                        aggregate_id=appt.id,
                        occurred_at=now,
                    )

                record_audit_event(
                    request=request,
                    actor_user=ctx.user,
                    actor_role_code=ctx.role_code,
                    action="opd.encounter.started",
                    module_code="FR-OPD",
                    resource_type="Encounter",
                    resource_id=encounter.id,
                    outcome=AuditOutcome.SUCCESS,
                    before_snapshot={"status": before_enc_status},
                    after_snapshot={
                        "status": encounter.status,
                        "doctor_id": str(encounter.doctor_id),
                        "department_id": str(encounter.department_id),
                    },
                )
            else:
                if encounter.status != EncounterStatus.IN_PROGRESS:
                    raise NextCareApiError(
                        code="INVALID_ENCOUNTER_STATE",
                        message=(
                            f"Encounter with status '{encounter.status}' cannot be completed."
                            if encounter.status == EncounterStatus.COMPLETED
                            else f"Encounter with status '{encounter.status}' cannot be completed before starting."
                        ),
                        status_code=409,
                    )
                before_enc_status = encounter.status
                encounter.status = EncounterStatus.COMPLETED
                encounter.completed_at = encounter.completed_at or now
                encounter.save(update_fields=["status", "completed_at", "updated_at"])

                if django_apps.is_installed("apps.emr"):
                    from apps.emr.services import finalize_encounter_draft_notes

                    finalize_encounter_draft_notes(
                        encounter=encounter,
                        actor_user=ctx.user,
                        actor_role_code=ctx.role_code,
                        now=now,
                        request=request,
                        correlation_id=corr_id,
                    )

                for tok in locked_tokens:
                    if tok.status in (QueueTokenStatus.COMPLETED, QueueTokenStatus.CANCELLED):
                        continue
                    before_tok_status = tok.status
                    before_tok_ver = tok.version
                    tok.status = QueueTokenStatus.COMPLETED
                    tok.completed_at = tok.completed_at or now
                    tok.version += 1
                    tok.save(update_fields=["status", "completed_at", "version", "updated_at"])
                    record_audit_event(
                        request=request,
                        actor_user=ctx.user,
                        actor_role_code=ctx.role_code,
                        action="queue.token.completed",
                        module_code="FR-QUE",
                        resource_type="QueueToken",
                        resource_id=tok.id,
                        outcome=AuditOutcome.SUCCESS,
                        before_snapshot={"status": before_tok_status, "version": before_tok_ver},
                        after_snapshot={
                            "status": tok.status,
                            "version": tok.version,
                            "display_token": tok.display_token,
                            "counter_label": tok.counter_label,
                        },
                    )
                    tok_ws = _build_realtime_envelope(
                        event_type="queue.token.completed",
                        resource_type="queue_token",
                        resource_id=tok.id,
                        version=tok.version,
                        occurred_at=now,
                        correlation_id=corr_id,
                        department_id=tok.department_id,
                        status_value=tok.status,
                        display_token=tok.display_token,
                        counter_label=tok.counter_label or None,
                    )
                    ws_outbox_events.append(tok_ws)
                    _record_realtime_outbox_event(
                        payload=tok_ws,
                        aggregate_type="QueueToken",
                        aggregate_id=tok.id,
                        occurred_at=now,
                    )

                if appt is not None and appt.status not in (
                    AppointmentStatus.CANCELLED,
                    AppointmentStatus.NO_SHOW,
                    AppointmentStatus.COMPLETED,
                ):
                    appt.status = AppointmentStatus.COMPLETED
                    appt.version += 1
                    appt.save(update_fields=["status", "version", "updated_at"])
                    appt_ws = _build_realtime_envelope(
                        event_type="appointment.status_changed",
                        resource_type="appointment",
                        resource_id=appt.id,
                        version=appt.version,
                        occurred_at=now,
                        correlation_id=corr_id,
                        department_id=appt.department_id,
                        status_value=appt.status,
                    )
                    ws_outbox_events.append(appt_ws)
                    _record_realtime_outbox_event(
                        payload=appt_ws,
                        aggregate_type="Appointment",
                        aggregate_id=appt.id,
                        occurred_at=now,
                    )

                charge_outbox = _create_int02_consultation_outbox(
                    encounter=encounter,
                    actor_user=ctx.user,
                    occurred_at=now,
                    correlation_id=corr_id,
                )
                record_audit_event(
                    request=request,
                    actor_user=ctx.user,
                    actor_role_code=ctx.role_code,
                    action="opd.encounter.completed",
                    module_code="FR-OPD",
                    resource_type="Encounter",
                    resource_id=encounter.id,
                    outcome=AuditOutcome.SUCCESS,
                    before_snapshot={"status": before_enc_status},
                    after_snapshot={
                        "status": encounter.status,
                        "doctor_id": str(encounter.doctor_id),
                        "department_id": str(encounter.department_id),
                        "charge_outbox_id": str(charge_outbox.id),
                    },
                )
                if django_apps.is_installed("apps.notifications"):
                    from apps.notifications.services import try_notify_scoped_recipients

                    notif_title = f"Consultation {encounter.encounter_number} completed"
                    notif_msg = (
                        f"OPD consultation completed in {encounter.department.name}."
                    )
                    try_notify_scoped_recipients(
                        workspace_slug="reception",
                        required_permission=("FR-QUE", "queue_token", PermissionAction.VIEW),
                        event_type="opd.completed",
                        event_key=f"opd-complete-rec-{encounter.id}",
                        title=notif_title,
                        message=notif_msg,
                        resource_type="encounter",
                        resource_id=encounter.id,
                        module_code="FR-OPD",
                        action_path="/portal/reception",
                        correlation_id=corr_id,
                        created_by=ctx.user,
                    )
                    try_notify_scoped_recipients(
                        workspace_slug="nursing",
                        department_id=encounter.department_id,
                        role_codes=("R-04",),
                        event_type="opd.completed",
                        event_key=f"opd-complete-nur-{encounter.id}",
                        title=notif_title,
                        message=notif_msg,
                        resource_type="encounter",
                        resource_id=encounter.id,
                        module_code="FR-OPD",
                        action_path="/portal/nursing",
                        correlation_id=corr_id,
                        created_by=ctx.user,
                    )

            if ws_outbox_events or charge_outbox is not None:
                outbox_id_to_dispatch = charge_outbox.id if charge_outbox is not None else None
                evs_to_emit = list(ws_outbox_events)

                def _post_commit() -> None:
                    if evs_to_emit:
                        _safe_emit_realtime_envelopes(evs_to_emit)
                    if outbox_id_to_dispatch is not None:
                        schedule_outbox_dispatch(outbox_id_to_dispatch)

                transaction.on_commit(_post_commit)

            return _encounter_detail_queryset().get(id=encounter.id)
    except PermissionDenied:
        if expected_token_id is not None and audit_module_code == "FR-QUE" and local_sink:
            local_sink["resource_type"] = "QueueToken"
            local_sink["resource_id"] = expected_token_id
        if record_denial_audit and local_sink:
            record_audit_event(**local_sink)
        raise


def start_consultation(
    *,
    encounter_id: uuid.UUID | str,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
) -> Encounter:
    """Direct OPD start endpoint service (`POST /api/v1/opd/encounters/{id}/start/`)."""
    role_code = ""
    if request is not None:
        grant = getattr(request, "active_grant", None)
        if grant is not None and getattr(grant, "user_role", None) is not None:
            role_code = grant.user_role.role.code
    return _execute_consultation_transition(
        target_action="start",
        encounter_id=encounter_id,
        actor_user=actor_user,
        actor_role_code=role_code,
        actor_grant=actor_grant,
        request=request,
        required_permissions=DEFAULT_OPD_TRANSITION_PERMISSIONS,
        audit_module_code="FR-OPD",
        record_denial_audit=True,
        strict_direct_start=True,
    )


def complete_consultation(
    *,
    encounter_id: uuid.UUID | str,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
) -> Encounter:
    """Direct OPD completion endpoint service (`POST /api/v1/opd/encounters/{id}/complete/`)."""
    role_code = ""
    if request is not None:
        grant = getattr(request, "active_grant", None)
        if grant is not None and getattr(grant, "user_role", None) is not None:
            role_code = grant.user_role.role.code
    return _execute_consultation_transition(
        target_action="complete",
        encounter_id=encounter_id,
        actor_user=actor_user,
        actor_role_code=role_code,
        actor_grant=actor_grant,
        request=request,
        required_permissions=DEFAULT_OPD_TRANSITION_PERMISSIONS,
        audit_module_code="FR-OPD",
        record_denial_audit=True,
    )


def start_encounter_from_queue(
    *,
    encounter_id: uuid.UUID,
    actor_user,
    actor_role_code: str = "R-03",
    grant_department_id: uuid.UUID | None = None,
    actor_grant: WorkspaceGrant | None = None,
    request=None,
    required_permissions: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = (
        *QUEUE_CLINICAL_PERMISSIONS,
        *DEFAULT_OPD_TRANSITION_PERMISSIONS,
    ),
    audit_module_code: str = "FR-OPD",
    record_denial_audit: bool = True,
    denial_sink: dict | None = None,
    expected_token_id: uuid.UUID | None = None,
    expected_token_version: int | None = None,
) -> Encounter:
    """Delegate queue 'start' clinical transition into canonical consultation start service."""
    return _execute_consultation_transition(
        target_action="start",
        encounter_id=encounter_id,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        grant_department_id=grant_department_id,
        actor_grant=actor_grant,
        request=request,
        required_permissions=required_permissions,
        audit_module_code=audit_module_code,
        record_denial_audit=record_denial_audit,
        denial_sink=denial_sink,
        expected_token_id=expected_token_id,
        expected_token_version=expected_token_version,
    )


def complete_encounter_from_queue(
    *,
    encounter_id: uuid.UUID,
    actor_user,
    actor_role_code: str = "R-03",
    grant_department_id: uuid.UUID | None = None,
    actor_grant: WorkspaceGrant | None = None,
    request=None,
    required_permissions: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = (
        *QUEUE_CLINICAL_PERMISSIONS,
        *DEFAULT_OPD_TRANSITION_PERMISSIONS,
    ),
    audit_module_code: str = "FR-OPD",
    record_denial_audit: bool = True,
    denial_sink: dict | None = None,
    expected_token_id: uuid.UUID | None = None,
    expected_token_version: int | None = None,
) -> Encounter:
    """Delegate queue 'complete' clinical transition into canonical consultation completion service."""
    return _execute_consultation_transition(
        target_action="complete",
        encounter_id=encounter_id,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        grant_department_id=grant_department_id,
        actor_grant=actor_grant,
        request=request,
        required_permissions=required_permissions,
        audit_module_code=audit_module_code,
        record_denial_audit=record_denial_audit,
        denial_sink=denial_sink,
        expected_token_id=expected_token_id,
        expected_token_version=expected_token_version,
    )
