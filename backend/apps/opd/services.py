import uuid
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.administration.services import allocate_sequence_number
from apps.appointments.models import Appointment, AppointmentStatus, DoctorProfile
from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.iam.models import AccountState, PermissionAction, WorkspaceGrant
from apps.iam.services import active_grants_for_user, has_scoped_permission
from apps.patients.models import IdentityStatus

from .models import Encounter, EncounterStatus

DEFAULT_OPD_TRANSITION_PERMISSIONS: tuple[tuple[str, str, str], ...] = (
    ("FR-OPD", "encounter", PermissionAction.UPDATE),
    ("FR-OPD", "encounter", PermissionAction.CREATE),
)

DEFAULT_OPD_READ_PERMISSIONS: tuple[tuple[str, str, str], ...] = (
    ("FR-OPD", "encounter", PermissionAction.VIEW),
    ("FR-OPD", "encounter", PermissionAction.CREATE),
)

QUEUE_CLINICAL_PERMISSIONS: tuple[tuple[str, str, str], ...] = (
    ("FR-QUE", "queue_token", PermissionAction.UPDATE),
)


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
    try:
        enc_uuid = (
            encounter_id
            if isinstance(encounter_id, uuid.UUID)
            else uuid.UUID(str(encounter_id))
        )
    except (ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Encounter was not found.",
            status_code=404,
        ) from exc

    qs = Encounter.objects.select_related(
        "patient", "appointment", "doctor", "doctor__user", "department"
    )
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

        if appt.status in (AppointmentStatus.CANCELLED, AppointmentStatus.NO_SHOW):
            raise NextCareApiError(
                code="APPOINTMENT_INVALID_TRANSITION",
                message=f"Cannot ensure encounter for '{appt.status}' appointment.",
                status_code=409,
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
                    visit_type=appt.visit_type,
                    status=EncounterStatus.DRAFT,
                    reason=appt.remarks,
                    created_by=actor_user,
                )
        except IntegrityError:
            # Concurrent check-in safety: fetch committed row under unique constraint
            return Encounter.objects.select_for_update().get(appointment=appt)


def _run_queue_encounter_transition(
    *,
    target_action: str,
    encounter_id: uuid.UUID,
    actor_user,
    actor_role_code: str = "",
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
) -> Encounter:
    """Lock Encounter and transition status only after 7-point assigned-doctor authorization."""
    local_sink: dict = {} if denial_sink is None else denial_sink

    if actor_role_code and actor_role_code != "R-03":
        if record_denial_audit:
            _record_denial_and_raise(
                request=request,
                actor_user=actor_user,
                actor_role_code=actor_role_code,
                module_code=audit_module_code,
                resource_type="Encounter",
                resource_id=encounter_id,
                reason=f"role_forbidden:{actor_role_code}",
                message=f"Only authorized clinicians (R-03) may {target_action} encounters.",
            )
        _record_denial_and_raise(
            request=request,
            actor_user=actor_user,
            actor_role_code=actor_role_code,
            module_code=audit_module_code,
            resource_type="Encounter",
            resource_id=encounter_id,
            reason=f"role_forbidden:{actor_role_code}",
            message=f"Only authorized clinicians (R-03) may {target_action} encounters.",
            record_denial_audit=False,
            denial_sink=local_sink,
        )

    try:
        with transaction.atomic():
            encounter = (
                Encounter.objects.select_for_update(of=("self",))
                .select_related("doctor", "doctor__user", "department")
                .filter(id=encounter_id)
                .first()
            )
            if encounter is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Linked encounter was not found.",
                    status_code=404,
                )

            if (
                grant_department_id is not None
                and grant_department_id != encounter.department_id
            ):
                _record_denial_and_raise(
                    request=request,
                    actor_user=actor_user,
                    actor_role_code=actor_role_code or "R-03",
                    module_code=audit_module_code,
                    resource_type="Encounter",
                    resource_id=encounter.id,
                    reason=f"cross_department_access:{encounter.department_id}",
                    message="Cross-department encounter transition is not permitted.",
                    record_denial_audit=False,
                    denial_sink=local_sink,
                )

            authorize_doctor_encounter_access(
                encounter,
                request=request,
                actor_user=actor_user,
                actor_grant=actor_grant,
                required_permissions=required_permissions,
                audit_module_code=audit_module_code,
                record_denial_audit=False,
                denial_sink=local_sink,
            )

            if target_action == "start":
                if encounter.status == EncounterStatus.COMPLETED:
                    raise NextCareApiError(
                        code="INVALID_ENCOUNTER_STATE",
                        message="Completed encounter cannot be restarted.",
                        status_code=409,
                    )
                if encounter.status == EncounterStatus.DRAFT:
                    encounter.status = EncounterStatus.IN_PROGRESS
                    encounter.started_at = encounter.started_at or timezone.now()
                    encounter.save(update_fields=["status", "started_at", "updated_at"])
            else:
                if encounter.status != EncounterStatus.IN_PROGRESS:
                    raise NextCareApiError(
                        code="INVALID_ENCOUNTER_STATE",
                        message=(
                            f"Encounter with status '{encounter.status}' cannot be completed "
                            "before starting."
                        ),
                        status_code=409,
                    )
                now = timezone.now()
                encounter.status = EncounterStatus.COMPLETED
                encounter.completed_at = encounter.completed_at or now
                encounter.save(update_fields=["status", "completed_at", "updated_at"])

            return encounter
    except PermissionDenied:
        if record_denial_audit and local_sink:
            record_audit_event(**local_sink)
        raise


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
) -> Encounter:
    """Delegate queue 'start' clinical transition to Encounter with assigned-doctor guard."""
    return _run_queue_encounter_transition(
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
) -> Encounter:
    """Delegate queue 'complete' clinical transition to Encounter with assigned-doctor guard."""
    return _run_queue_encounter_transition(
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
    )
