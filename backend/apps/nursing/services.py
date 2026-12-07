import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from datetime import time as dt_time
from typing import Any
from zoneinfo import ZoneInfo

from django.apps import apps as django_apps
from django.db import OperationalError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from redis.exceptions import RedisError
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.administration.services import allocate_sequence_number
from apps.appointments.models import QueueToken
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
from apps.common.realtime import RealtimePayloadError, emit_workspace_event
from apps.iam.models import AccountState, PermissionAction, WorkspaceGrant
from apps.iam.services import active_grants_for_user, has_scoped_permission
from apps.opd.models import Encounter, EncounterStatus
from apps.opd.services import (
    authorize_doctor_encounter_access,
    resolve_active_r03_doctor_context,
)
from apps.patients.models import IdentityStatus

from .models import AssessmentType, NursingAssessment, NursingAssessmentStatus
from .serializers import NursingAssessmentSerializer

logger = logging.getLogger("nextcare.nursing")
IST_ZONE = ZoneInfo("Asia/Kolkata")
TRANSIENT_PG_SQLSTATES = frozenset({"40001", "40P01"})
MAX_SERIALIZATION_RETRIES = 3

VITAL_MUTABLE_FIELDS = (
    "temperature_c",
    "pulse_bpm",
    "respiratory_rate",
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "spo2_percent",
    "weight_kg",
    "height_cm",
    "pain_score",
)


@dataclass(frozen=True)
class AuthorizedNurseContext:
    user: object
    grant: WorkspaceGrant
    department_id: uuid.UUID
    role_code: str


@dataclass(frozen=True)
class NursingMutationResult:
    status_code: int
    payload: dict[str, Any]


def _pgcode_from_exc(exc: BaseException) -> str | None:
    cause = getattr(exc, "__cause__", None) or exc
    return getattr(cause, "sqlstate", None) or getattr(cause, "pgcode", None)


def _is_transient_pg_error(exc: BaseException) -> bool:
    return _pgcode_from_exc(exc) in TRANSIENT_PG_SQLSTATES


def _parse_uuid_or_404(raw_id: str, label: str = "Resource") -> uuid.UUID:
    try:
        return uuid.UUID(str(raw_id))
    except (ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message=f"{label} was not found.",
            status_code=404,
        ) from exc


def _caller_role_and_grant(request) -> tuple[str, WorkspaceGrant | None]:
    grant = getattr(request, "active_grant", None)
    if grant is None:
        session = getattr(request, "auth", None)
        if session is not None:
            grant = getattr(session, "active_grant", None)
    if grant is None:
        return "", None
    return grant.user_role.role.code, grant


def _record_denial_and_raise(
    *,
    request=None,
    actor_user=None,
    actor_role_code: str = "",
    resource_type: str = "NursingAssessment",
    resource_id=None,
    reason: str,
    message: str,
    record_denial_audit: bool = True,
    denial_sink: dict[str, Any] | None = None,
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
        "module_code": "FR-NUR",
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


def resolve_active_r04_nurse_context(
    *,
    request=None,
    actor_user=None,
    actor_grant: WorkspaceGrant | None = None,
    required_permissions: tuple[tuple[str, str, str], ...] = (
        ("FR-NUR", "assessment", PermissionAction.VIEW),
    ),
    target_department_id: uuid.UUID | None = None,
    target_resource_id: uuid.UUID | None = None,
    audit_resource_type: str = "NursingAssessment",
    record_denial_audit: bool = True,
    denial_sink: dict[str, Any] | None = None,
) -> AuthorizedNurseContext:
    """Validate active R-04 Nurse user, unrevoked/unexpired department Nursing grant, and RBAC."""
    user = actor_user if actor_user is not None else getattr(request, "user", None)
    grant = actor_grant
    if grant is None and request is not None:
        _, grant = _caller_role_and_grant(request)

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
            resource_type=audit_resource_type,
            resource_id=target_resource_id,
            reason="inactive_or_unauthenticated_nurse",
            message="Authenticated active clinician/nurse account is required.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    grants_qs = active_grants_for_user(user).filter(
        workspace__slug="nursing",
        user_role__role__code="R-04",
        user_role__department__isnull=False,
        user_role__department__is_active=True,
        user_role__department__is_clinical=True,
    )
    if grant is not None:
        grants_qs = grants_qs.filter(id=grant.id)

    active_grant = grants_qs.select_related("user_role__department").first()
    if active_grant is None or active_grant.user_role.department_id is None:
        _record_denial_and_raise(
            request=request,
            actor_user=user,
            actor_role_code=fallback_role or "R-04",
            resource_type=audit_resource_type,
            resource_id=target_resource_id,
            reason="inactive_revoked_expired_or_missing_nursing_grant",
            message="Active departmental Nursing workspace grant is required.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    nurse_dept_id = active_grant.user_role.department_id
    if target_department_id is not None and nurse_dept_id != target_department_id:
        _record_denial_and_raise(
            request=request,
            actor_user=user,
            actor_role_code="R-04",
            resource_type=audit_resource_type,
            resource_id=target_resource_id,
            reason=f"cross_department_nursing_access:{target_department_id}",
            message="Cross-department nursing access is not permitted.",
            record_denial_audit=record_denial_audit,
            denial_sink=denial_sink,
        )

    if required_permissions:
        authorized = all(
            has_scoped_permission(
                user,
                active_grant,
                module_code=mod,
                resource_code=res,
                action=act,
                department_id=nurse_dept_id,
            )
            for mod, res, act in required_permissions
        )
        if not authorized:
            perms_label = ",".join(
                f"{m}:{r}:{a}" for m, r, a in required_permissions
            )
            _record_denial_and_raise(
                request=request,
                actor_user=user,
                actor_role_code="R-04",
                resource_type=audit_resource_type,
                resource_id=target_resource_id,
                reason=f"missing_nursing_permission:{perms_label}",
                message="Required nursing permission scope is not granted.",
                record_denial_audit=record_denial_audit,
                denial_sink=denial_sink,
            )

    return AuthorizedNurseContext(
        user=user,
        grant=active_grant,
        department_id=nurse_dept_id,
        role_code="R-04",
    )


def _assessment_queryset():
    return NursingAssessment.objects.select_related(
        "encounter",
        "patient",
        "department",
        "assigned_doctor",
        "assigned_doctor__user",
        "recorded_by",
        "completed_by",
    )


def _safe_emit_nursing_realtime(
    *,
    event_type: str,
    assessment: NursingAssessment,
    correlation_id: uuid.UUID,
) -> None:
    """Publish strictly zero-PHI post-commit WS invalidation for nursing assessments."""
    payload = {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "schema_version": 1,
        "resource_type": "nursing_assessment",
        "resource_id": str(assessment.id),
        "version": int(assessment.version),
        "occurred_at": timezone.now().isoformat(),
        "correlation_id": str(correlation_id),
        "department_id": str(assessment.department_id),
        "status": assessment.status,
    }
    target_groups = (
        ("workspace_nursing", "workspace_doctor")
        if event_type == "nursing.assessment.completed"
        else ("workspace_nursing",)
    )
    for group_name in target_groups:
        try:
            emit_workspace_event(group_name, payload)
        except RealtimePayloadError:
            raise
        except (OSError, ConnectionError, TimeoutError, RedisError) as exc:
            logger.warning(
                "nursing_realtime_emit_failed group=%s event_type=%s err=%s",
                group_name,
                event_type,
                exc.__class__.__name__,
            )


def _validate_bp_pair(sys_bp: int | None, dia_bp: int | None) -> None:
    if sys_bp is not None and dia_bp is not None and sys_bp <= dia_bp:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Systolic BP (mmHg) must be greater than diastolic BP (mmHg).",
            status_code=400,
            field_errors={
                "systolic_bp_mmhg": [
                    "Systolic BP (mmHg) must be greater than diastolic BP (mmHg)."
                ]
            },
        )


def _validate_encounter_for_nursing_write(
    encounter: Encounter,
    *,
    supplied_patient_id: uuid.UUID | None = None,
    supplied_department_id: uuid.UUID | None = None,
) -> None:
    if encounter.patient.identity_status == IdentityStatus.MERGED:
        raise NextCareApiError(
            code="PATIENT_IDENTITY_MERGED",
            message="Cannot record nursing assessments against a merged patient identity.",
            status_code=409,
        )
    if not encounter.department.is_active or not encounter.department.is_clinical:
        raise NextCareApiError(
            code="ENCOUNTER_INVALID_CONTEXT",
            message="Encounter department must be active and clinical.",
            status_code=409,
        )
    if (
        supplied_patient_id is not None
        and supplied_patient_id != encounter.patient_id
    ):
        raise NextCareApiError(
            code="PATIENT_ENCOUNTER_MISMATCH",
            message="Supplied patient_id does not match the canonical Encounter patient.",
            status_code=409,
        )
    if (
        supplied_department_id is not None
        and supplied_department_id != encounter.department_id
    ):
        raise NextCareApiError(
            code="CLINICAL_CONTEXT_MISMATCH",
            message="Supplied department_id does not match the canonical Encounter department.",
            status_code=409,
        )
    if encounter.status == EncounterStatus.COMPLETED:
        raise NextCareApiError(
            code="ENCOUNTER_ALREADY_COMPLETED",
            message="Routine outpatient nursing assessments cannot be added or modified on a completed encounter.",
            status_code=409,
        )


def _has_any_clinical_content(assessment: NursingAssessment) -> bool:
    for field in VITAL_MUTABLE_FIELDS:
        if getattr(assessment, field) is not None:
            return True
    if (assessment.observations or "").strip():
        return True
    return bool((assessment.escalation_note or "").strip())


def list_nursing_worklist(request) -> list[dict[str, Any]]:
    """Build department-scoped outpatient Nursing worklist joined cleanly to Encounter/Queue."""
    dept_param = (request.query_params.get("department_id") or "").strip()
    target_dept_id = (
        _parse_uuid_or_404(dept_param, "Department") if dept_param else None
    )
    nurse_ctx = resolve_active_r04_nurse_context(
        request=request,
        required_permissions=(("FR-NUR", "worklist", PermissionAction.VIEW),),
        target_department_id=target_dept_id,
        audit_resource_type="NursingWorklist",
    )

    qs = (
        Encounter.objects.select_related(
            "patient", "department", "doctor", "doctor__user", "appointment"
        )
        .filter(department_id=nurse_ctx.department_id)
        .exclude(patient__identity_status=IdentityStatus.MERGED)
        .order_by("-created_at")
    )

    enc_status = (request.query_params.get("status") or "").strip()
    if enc_status:
        if enc_status not in EncounterStatus.values:
            raise ValidationError({"status": [f"Unsupported encounter status '{enc_status}'."]})
        qs = qs.filter(status=enc_status)
    else:
        qs = qs.filter(status__in=[EncounterStatus.DRAFT, EncounterStatus.IN_PROGRESS])

    date_raw = (request.query_params.get("date") or "").strip()
    if date_raw:
        parsed_date = parse_date(date_raw)
        if parsed_date is None:
            raise ValidationError({"date": ["date must be YYYY-MM-DD."]})
        start_dt = datetime.combine(parsed_date, dt_time.min, tzinfo=IST_ZONE)
        end_dt = datetime.combine(parsed_date, dt_time.max, tzinfo=IST_ZONE)
        qs = qs.filter(created_at__gte=start_dt, created_at__lte=end_dt)

    search_raw = (request.query_params.get("search") or "").strip()
    if search_raw:
        qs = qs.filter(
            Q(encounter_number__icontains=search_raw)
            | Q(patient__uhid__icontains=search_raw)
            | Q(patient__first_name__icontains=search_raw)
            | Q(patient__last_name__icontains=search_raw)
        )

    encounters = list(qs[:200])
    enc_ids = [e.id for e in encounters]

    tokens_by_enc: dict[uuid.UUID, QueueToken] = {}
    if enc_ids:
        for tok in (
            QueueToken.objects.filter(encounter_id__in=enc_ids)
            .order_by("encounter_id", "-created_at")
        ):
            if tok.encounter_id and tok.encounter_id not in tokens_by_enc:
                tokens_by_enc[tok.encounter_id] = tok

    assessments_by_enc: dict[uuid.UUID, list[NursingAssessment]] = {}
    if enc_ids:
        for assmt in (
            NursingAssessment.objects.filter(encounter_id__in=enc_ids)
            .order_by("-recorded_at", "-created_at")
        ):
            assessments_by_enc.setdefault(assmt.encounter_id, []).append(assmt)

    queue_status_filter = (request.query_params.get("queue_status") or "").strip()
    assessment_status_filter = (
        request.query_params.get("assessment_status") or ""
    ).strip()
    if assessment_status_filter and assessment_status_filter not in (
        "none",
        NursingAssessmentStatus.DRAFT,
        NursingAssessmentStatus.COMPLETED,
    ):
        raise ValidationError(
            {
                "assessment_status": [
                    "Unsupported assessment_status filter (use none, draft, or completed)."
                ]
            }
        )

    rows: list[dict[str, Any]] = []
    for enc in encounters:
        tok = tokens_by_enc.get(enc.id)
        if queue_status_filter and (tok is None or tok.status != queue_status_filter):
            continue

        assmts = assessments_by_enc.get(enc.id, [])
        latest = assmts[0] if assmts else None
        has_draft = any(a.status == NursingAssessmentStatus.DRAFT for a in assmts)
        completed_count = sum(
            1 for a in assmts if a.status == NursingAssessmentStatus.COMPLETED
        )
        has_completed = completed_count > 0

        if assessment_status_filter == "none" and assmts:
            continue
        if assessment_status_filter == NursingAssessmentStatus.DRAFT and not has_draft:
            continue
        if (
            assessment_status_filter == NursingAssessmentStatus.COMPLETED
            and not has_completed
        ):
            continue

        rows.append(
            {
                "encounter_id": enc.id,
                "encounter_number": enc.encounter_number,
                "encounter_status": enc.status,
                "visit_type": enc.visit_type,
                "reason": enc.reason,
                "department_id": enc.department_id,
                "department_code": enc.department.code,
                "department_name": enc.department.name,
                "patient_id": enc.patient_id,
                "patient_uhid": enc.patient.uhid,
                "patient_name": enc.patient.full_name,
                "patient_date_of_birth": enc.patient.date_of_birth,
                "patient_approximate_age": enc.patient.age_years_estimate,
                "patient_sex": enc.patient.sex_at_registration,
                "assigned_doctor_id": enc.doctor_id,
                "assigned_doctor_name": enc.doctor.display_name if enc.doctor_id else None,
                "queue_token_id": tok.id if tok else None,
                "display_token": tok.display_token if tok else None,
                "queue_status": tok.status if tok else None,
                "priority": tok.priority if tok else None,
                "counter_label": tok.counter_label if tok else None,
                "latest_assessment_id": latest.id if latest else None,
                "latest_assessment_number": latest.assessment_number if latest else None,
                "latest_assessment_status": latest.status if latest else None,
                "completed_assessment_count": completed_count,
                "has_draft": has_draft,
                "has_completed": has_completed,
                "encounter_created_at": enc.created_at,
                "started_at": enc.started_at,
            }
        )
    return rows


def list_nursing_assessments_queryset(request):
    """Return authorized NursingAssessment queryset for R-04 (dept) or R-03 (assigned doctor, completed only)."""
    role_code, _ = _caller_role_and_grant(request)

    dept_raw = (request.query_params.get("department_id") or "").strip()
    target_dept_id = (
        _parse_uuid_or_404(dept_raw, "Department") if dept_raw else None
    )
    enc_raw = (request.query_params.get("encounter_id") or "").strip()
    enc_uuid = _parse_uuid_or_404(enc_raw, "Encounter") if enc_raw else None

    qs = _assessment_queryset()

    if role_code == "R-04":
        nurse_ctx = resolve_active_r04_nurse_context(
            request=request,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.VIEW),),
            target_department_id=target_dept_id,
        )
        qs = qs.filter(department_id=nurse_ctx.department_id)
        if enc_uuid is not None:
            enc = Encounter.objects.filter(id=enc_uuid).first()
            if enc is not None and enc.department_id != nurse_ctx.department_id:
                _record_denial_and_raise(
                    request=request,
                    actor_user=request.user,
                    actor_role_code="R-04",
                    resource_id=enc.id,
                    reason=f"cross_department_encounter_query:{enc.department_id}",
                    message="Cross-department nursing assessment query is not permitted.",
                )
            qs = qs.filter(encounter_id=enc_uuid)
    elif role_code == "R-03":
        doctor_ctx = resolve_active_r03_doctor_context(
            request=request,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.VIEW),),
            target_department_id=target_dept_id,
            audit_module_code="FR-NUR",
            audit_resource_type="NursingAssessment",
        )
        qs = qs.filter(
            department_id=doctor_ctx.department_id,
            encounter__doctor_id=doctor_ctx.doctor_profile.id,
            status=NursingAssessmentStatus.COMPLETED,
        )
        if enc_uuid is not None:
            enc = (
                Encounter.objects.select_related("doctor", "doctor__user", "department")
                .filter(id=enc_uuid)
                .first()
            )
            if enc is not None:
                authorize_doctor_encounter_access(
                    enc,
                    request=request,
                    doctor_ctx=doctor_ctx,
                    required_permissions=(("FR-NUR", "assessment", PermissionAction.VIEW),),
                    audit_module_code="FR-NUR",
                )
            qs = qs.filter(encounter_id=enc_uuid)
    else:
        _record_denial_and_raise(
            request=request,
            actor_user=request.user,
            actor_role_code=role_code,
            reason=f"role_forbidden:{role_code}",
            message="Authorized nurse or assigned doctor role is required.",
        )

    status_raw = (request.query_params.get("status") or "").strip()
    if status_raw:
        if status_raw not in NursingAssessmentStatus.values:
            raise ValidationError(
                {"status": [f"Unsupported nursing assessment status '{status_raw}'."]}
            )
        if role_code == "R-03" and status_raw == NursingAssessmentStatus.DRAFT:
            return qs.none()
        qs = qs.filter(status=status_raw)

    date_raw = (request.query_params.get("date") or "").strip()
    if date_raw:
        parsed_date = parse_date(date_raw)
        if parsed_date is None:
            raise ValidationError({"date": ["date must be YYYY-MM-DD."]})
        start_dt = datetime.combine(parsed_date, dt_time.min, tzinfo=IST_ZONE)
        end_dt = datetime.combine(parsed_date, dt_time.max, tzinfo=IST_ZONE)
        qs = qs.filter(recorded_at__gte=start_dt, recorded_at__lte=end_dt)

    search_raw = (request.query_params.get("search") or "").strip()
    if search_raw:
        qs = qs.filter(
            Q(assessment_number__icontains=search_raw)
            | Q(encounter__encounter_number__icontains=search_raw)
            | Q(patient__uhid__icontains=search_raw)
            | Q(patient__first_name__icontains=search_raw)
            | Q(patient__last_name__icontains=search_raw)
        )

    return qs.order_by("-recorded_at", "-created_at", "id")


def get_authorized_nursing_assessment(request, assessment_id_raw: str) -> NursingAssessment:
    """Fetch a single NursingAssessment enforcing strict R-04 dept or R-03 assigned-doctor read."""
    assmt_uuid = _parse_uuid_or_404(assessment_id_raw, "NursingAssessment")
    role_code, _ = _caller_role_and_grant(request)

    assessment = _assessment_queryset().filter(id=assmt_uuid).first()
    if assessment is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Nursing assessment was not found.",
            status_code=404,
        )

    if role_code == "R-04":
        resolve_active_r04_nurse_context(
            request=request,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.VIEW),),
            target_department_id=assessment.department_id,
            target_resource_id=assessment.id,
        )
        return assessment

    if role_code == "R-03":
        doctor_ctx = resolve_active_r03_doctor_context(
            request=request,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.VIEW),),
            target_department_id=assessment.department_id,
            target_resource_id=assessment.id,
            audit_module_code="FR-NUR",
            audit_resource_type="NursingAssessment",
        )
        authorize_doctor_encounter_access(
            assessment.encounter,
            request=request,
            doctor_ctx=doctor_ctx,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.VIEW),),
            audit_module_code="FR-NUR",
        )
        if assessment.status != NursingAssessmentStatus.COMPLETED:
            _record_denial_and_raise(
                request=request,
                actor_user=request.user,
                actor_role_code="R-03",
                resource_id=assessment.id,
                reason="draft_nursing_assessment_restricted",
                message="Doctors may only view completed nursing assessments after handoff.",
            )
        return assessment

    _record_denial_and_raise(
        request=request,
        actor_user=request.user,
        actor_role_code=role_code,
        resource_id=assessment.id,
        reason=f"role_forbidden:{role_code}",
        message="Access to nursing clinical records is restricted.",
    )
    raise AssertionError("Unreachable")


def create_nursing_assessment(
    request,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> NursingMutationResult:
    """Create a draft outpatient NursingAssessment linked to a canonical Encounter."""
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    encounter_id = validated_data["encounter_id"]
    supplied_patient_id = validated_data.get("patient_id")
    supplied_dept_id = validated_data.get("department_id")

    def _pre_check():
        nurse_ctx = resolve_active_r04_nurse_context(
            request=request,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.CREATE),),
        )
        enc_preview = (
            Encounter.objects.select_related("department", "patient")
            .filter(id=encounter_id)
            .first()
        )
        if enc_preview is not None and enc_preview.department_id != nurse_ctx.department_id:
            _record_denial_and_raise(
                request=request,
                actor_user=request.user,
                actor_role_code="R-04",
                resource_id=enc_preview.id,
                reason=f"cross_department_nursing_access:{enc_preview.department_id}",
                message="Cross-department nursing assessment creation is not permitted.",
            )

    _pre_check()

    hash_payload = {
        "encounter_id": str(encounter_id),
        "patient_id": str(supplied_patient_id) if supplied_patient_id else None,
        "department_id": str(supplied_dept_id) if supplied_dept_id else None,
        "assessment_type": validated_data.get(
            "assessment_type", AssessmentType.OUTPATIENT_VITALS
        ),
        "vitals": {field: validated_data.get(field) for field in VITAL_MUTABLE_FIELDS},
        "observations": validated_data.get("observations", ""),
        "escalation_flag": bool(validated_data.get("escalation_flag", False)),
        "escalation_note": validated_data.get("escalation_note", ""),
        "handoff_note": validated_data.get("handoff_note", ""),
        "recorded_at": (
            validated_data["recorded_at"].isoformat()
            if validated_data.get("recorded_at")
            else None
        ),
    }
    request_sha256 = compute_request_sha256(hash_payload)
    lease = acquire_idempotency_lease(
        scope="FR-NUR:create_assessment",
        actor_user=request.user,
        idempotency_key=idempotency_key,
        request_sha256=request_sha256,
        pre_replay_check=_pre_check,
    )
    if lease.outcome == "replay":
        return NursingMutationResult(status_code=200, payload=lease.cached_body or {})

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    denial_sink: dict[str, Any] = {}

    def _attempt() -> dict[str, Any]:
        for attempt in range(MAX_SERIALIZATION_RETRIES):
            try:
                with transaction.atomic():
                    encounter = (
                        Encounter.objects.select_for_update(of=("self",))
                        .select_related("patient", "department", "doctor", "doctor__user")
                        .filter(id=encounter_id)
                        .first()
                    )
                    if encounter is None:
                        raise NextCareApiError(
                            code="RESOURCE_NOT_FOUND",
                            message="Encounter was not found.",
                            status_code=404,
                        )

                    nurse_ctx = resolve_active_r04_nurse_context(
                        request=request,
                        required_permissions=(
                            ("FR-NUR", "assessment", PermissionAction.CREATE),
                        ),
                        target_department_id=encounter.department_id,
                        target_resource_id=encounter.id,
                        record_denial_audit=False,
                        denial_sink=denial_sink,
                    )
                    _validate_encounter_for_nursing_write(
                        encounter,
                        supplied_patient_id=supplied_patient_id,
                        supplied_department_id=supplied_dept_id,
                    )

                    _validate_bp_pair(
                        validated_data.get("systolic_bp_mmhg"),
                        validated_data.get("diastolic_bp_mmhg"),
                    )

                    assessment_number, _, _ = allocate_sequence_number(
                        "NURSING_ASSESSMENT", default_prefix="NUR", default_padding=6
                    )
                    now = timezone.now()
                    recorded_at = validated_data.get("recorded_at") or now

                    assessment = NursingAssessment.objects.create(
                        assessment_number=assessment_number,
                        encounter=encounter,
                        patient=encounter.patient,
                        department=encounter.department,
                        assigned_doctor=encounter.doctor,
                        recorded_by=nurse_ctx.user,
                        assessment_type=validated_data.get(
                            "assessment_type", AssessmentType.OUTPATIENT_VITALS
                        ),
                        status=NursingAssessmentStatus.DRAFT,
                        temperature_c=validated_data.get("temperature_c"),
                        pulse_bpm=validated_data.get("pulse_bpm"),
                        respiratory_rate=validated_data.get("respiratory_rate"),
                        systolic_bp_mmhg=validated_data.get("systolic_bp_mmhg"),
                        diastolic_bp_mmhg=validated_data.get("diastolic_bp_mmhg"),
                        spo2_percent=validated_data.get("spo2_percent"),
                        weight_kg=validated_data.get("weight_kg"),
                        height_cm=validated_data.get("height_cm"),
                        pain_score=validated_data.get("pain_score"),
                        observations=validated_data.get("observations", ""),
                        escalation_flag=bool(validated_data.get("escalation_flag", False)),
                        escalation_note=validated_data.get("escalation_note", ""),
                        handoff_note=validated_data.get("handoff_note", ""),
                        recorded_at=recorded_at,
                    )
                    assessment = _assessment_queryset().get(id=assessment.id)
                    body = NursingAssessmentSerializer(assessment).data

                    record_audit_event(
                        request=request,
                        actor_user=nurse_ctx.user,
                        actor_role_code="R-04",
                        action="nursing.assessment.created",
                        module_code="FR-NUR",
                        resource_type="NursingAssessment",
                        resource_id=assessment.id,
                        outcome=AuditOutcome.SUCCESS,
                        after_snapshot={
                            "assessment_number": assessment.assessment_number,
                            "encounter_id": str(assessment.encounter_id),
                            "patient_id": str(assessment.patient_id),
                            "status": assessment.status,
                            "escalation_flag": assessment.escalation_flag,
                        },
                    )
                    transaction.on_commit(
                        lambda a=assessment, c=corr_id: _safe_emit_nursing_realtime(
                            event_type="nursing.assessment.updated",
                            assessment=a,
                            correlation_id=c,
                        )
                    )
                    complete_idempotency_lease(
                        lease_id=lease.lease_id,
                        lease_token=lease.lease_token,
                        response_status=201,
                        response_body=body,
                    )
                    return body
            except OperationalError as exc:
                if _is_transient_pg_error(exc) and attempt < MAX_SERIALIZATION_RETRIES - 1:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Exceeded retry limit creating nursing assessment.")

    try:
        payload = _attempt()
    except PermissionDenied:
        if denial_sink:
            record_audit_event(**denial_sink)
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code="PERMISSION_DENIED",
        )
        raise
    except Exception as exc:
        err_code = getattr(exc, "code", None) or exc.__class__.__name__
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(err_code),
        )
        raise

    return NursingMutationResult(status_code=201, payload=payload)


def update_nursing_assessment(
    request,
    assessment_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> NursingMutationResult:
    """Update a draft outpatient NursingAssessment cleanly without mutating canonical context."""
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    assmt_uuid = _parse_uuid_or_404(assessment_id_raw, "NursingAssessment")

    def _pre_check():
        nurse_ctx = resolve_active_r04_nurse_context(
            request=request,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.UPDATE),),
        )
        preview = (
            NursingAssessment.objects.filter(id=assmt_uuid)
            .values("id", "department_id")
            .first()
        )
        if preview is not None and preview["department_id"] != nurse_ctx.department_id:
            _record_denial_and_raise(
                request=request,
                actor_user=request.user,
                actor_role_code="R-04",
                resource_id=assmt_uuid,
                reason=f"cross_department_nursing_access:{preview['department_id']}",
                message="Cross-department nursing assessment update is not permitted.",
            )

    _pre_check()

    hash_payload = {
        "assessment_id": str(assmt_uuid),
        "fields": {
            k: (v.isoformat() if isinstance(v, datetime) else v)
            for k, v in sorted(validated_data.items())
        },
    }
    request_sha256 = compute_request_sha256(hash_payload)
    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:update_assessment:{assmt_uuid}",
        actor_user=request.user,
        idempotency_key=idempotency_key,
        request_sha256=request_sha256,
        pre_replay_check=_pre_check,
    )
    if lease.outcome == "replay":
        return NursingMutationResult(status_code=200, payload=lease.cached_body or {})

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    denial_sink: dict[str, Any] = {}

    def _attempt() -> dict[str, Any]:
        for attempt in range(MAX_SERIALIZATION_RETRIES):
            try:
                with transaction.atomic():
                    assessment = (
                        _assessment_queryset()
                        .select_for_update(of=("self",))
                        .filter(id=assmt_uuid)
                        .first()
                    )
                    if assessment is None:
                        raise NextCareApiError(
                            code="RESOURCE_NOT_FOUND",
                            message="Nursing assessment was not found.",
                            status_code=404,
                        )
                    nurse_ctx = resolve_active_r04_nurse_context(
                        request=request,
                        required_permissions=(
                            ("FR-NUR", "assessment", PermissionAction.UPDATE),
                        ),
                        target_department_id=assessment.department_id,
                        target_resource_id=assessment.id,
                        record_denial_audit=False,
                        denial_sink=denial_sink,
                    )

                    if assessment.status != NursingAssessmentStatus.DRAFT:
                        raise NextCareApiError(
                            code="ASSESSMENT_IMMUTABLE",
                            message="Completed nursing assessments are immutable and cannot be modified.",
                            status_code=409,
                        )

                    _validate_encounter_for_nursing_write(assessment.encounter)

                    expected_version = validated_data.get("expected_version")
                    if (
                        expected_version is not None
                        and assessment.version != expected_version
                    ):
                        raise NextCareApiError(
                            code="VERSION_CONFLICT",
                            message="Nursing assessment was modified concurrently.",
                            status_code=409,
                        )

                    for field in VITAL_MUTABLE_FIELDS:
                        if field in validated_data:
                            setattr(assessment, field, validated_data[field])
                    _validate_bp_pair(
                        assessment.systolic_bp_mmhg,
                        assessment.diastolic_bp_mmhg,
                    )

                    for text_field in (
                        "observations",
                        "escalation_flag",
                        "escalation_note",
                        "handoff_note",
                        "recorded_at",
                    ):
                        if text_field in validated_data:
                            setattr(assessment, text_field, validated_data[text_field])

                    assessment.version += 1
                    assessment.save()
                    assessment = _assessment_queryset().get(id=assessment.id)
                    body = NursingAssessmentSerializer(assessment).data

                    record_audit_event(
                        request=request,
                        actor_user=nurse_ctx.user,
                        actor_role_code="R-04",
                        action="nursing.assessment.updated",
                        module_code="FR-NUR",
                        resource_type="NursingAssessment",
                        resource_id=assessment.id,
                        outcome=AuditOutcome.SUCCESS,
                        after_snapshot={
                            "assessment_number": assessment.assessment_number,
                            "patient_id": str(assessment.patient_id),
                            "status": assessment.status,
                            "version": assessment.version,
                            "escalation_flag": assessment.escalation_flag,
                        },
                    )
                    transaction.on_commit(
                        lambda a=assessment, c=corr_id: _safe_emit_nursing_realtime(
                            event_type="nursing.assessment.updated",
                            assessment=a,
                            correlation_id=c,
                        )
                    )
                    complete_idempotency_lease(
                        lease_id=lease.lease_id,
                        lease_token=lease.lease_token,
                        response_status=200,
                        response_body=body,
                    )
                    return body
            except OperationalError as exc:
                if _is_transient_pg_error(exc) and attempt < MAX_SERIALIZATION_RETRIES - 1:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Exceeded retry limit updating nursing assessment.")

    try:
        payload = _attempt()
    except PermissionDenied:
        if denial_sink:
            record_audit_event(**denial_sink)
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code="PERMISSION_DENIED",
        )
        raise
    except Exception as exc:
        err_code = getattr(exc, "code", None) or exc.__class__.__name__
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(err_code),
        )
        raise

    return NursingMutationResult(status_code=200, payload=payload)


def complete_nursing_assessment(
    request,
    assessment_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> NursingMutationResult:
    """Atomically complete a draft NursingAssessment and publish doctor handoff readiness."""
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    assmt_uuid = _parse_uuid_or_404(assessment_id_raw, "NursingAssessment")

    if validated_data.get("handoff_confirmed") is not True:
        raise NextCareApiError(
            code="VALIDATION_ERROR",
            message="Explicit nurse handoff confirmation is required to complete the assessment.",
            status_code=400,
            field_errors={
                "handoff_confirmed": [
                    "Confirm clinical review and doctor handoff before completing."
                ]
            },
        )

    def _pre_check():
        nurse_ctx = resolve_active_r04_nurse_context(
            request=request,
            required_permissions=(("FR-NUR", "assessment", PermissionAction.UPDATE),),
        )
        preview = (
            NursingAssessment.objects.filter(id=assmt_uuid)
            .values("id", "department_id")
            .first()
        )
        if preview is not None and preview["department_id"] != nurse_ctx.department_id:
            _record_denial_and_raise(
                request=request,
                actor_user=request.user,
                actor_role_code="R-04",
                resource_id=assmt_uuid,
                reason=f"cross_department_nursing_access:{preview['department_id']}",
                message="Cross-department nursing assessment completion is not permitted.",
            )

    _pre_check()

    request_sha256 = compute_request_sha256(
        {
            "assessment_id": str(assmt_uuid),
            "handoff_confirmed": True,
            "handoff_note": validated_data.get("handoff_note", ""),
            "expected_version": validated_data.get("expected_version"),
        }
    )
    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:complete_assessment:{assmt_uuid}",
        actor_user=request.user,
        idempotency_key=idempotency_key,
        request_sha256=request_sha256,
        pre_replay_check=_pre_check,
    )
    if lease.outcome == "replay":
        return NursingMutationResult(status_code=200, payload=lease.cached_body or {})

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    denial_sink: dict[str, Any] = {}

    def _attempt() -> dict[str, Any]:
        for attempt in range(MAX_SERIALIZATION_RETRIES):
            try:
                with transaction.atomic():
                    assessment = (
                        _assessment_queryset()
                        .select_for_update(of=("self",))
                        .filter(id=assmt_uuid)
                        .first()
                    )
                    if assessment is None:
                        raise NextCareApiError(
                            code="RESOURCE_NOT_FOUND",
                            message="Nursing assessment was not found.",
                            status_code=404,
                        )
                    nurse_ctx = resolve_active_r04_nurse_context(
                        request=request,
                        required_permissions=(
                            ("FR-NUR", "assessment", PermissionAction.UPDATE),
                        ),
                        target_department_id=assessment.department_id,
                        target_resource_id=assessment.id,
                        record_denial_audit=False,
                        denial_sink=denial_sink,
                    )

                    if assessment.status != NursingAssessmentStatus.DRAFT:
                        raise NextCareApiError(
                            code="INVALID_ASSESSMENT_TRANSITION",
                            message="Assessment has already been completed and is immutable.",
                            status_code=409,
                            details={"current_status": assessment.status},
                        )

                    _validate_encounter_for_nursing_write(assessment.encounter)

                    expected_version = validated_data.get("expected_version")
                    if (
                        expected_version is not None
                        and assessment.version != expected_version
                    ):
                        raise NextCareApiError(
                            code="VERSION_CONFLICT",
                            message="Nursing assessment was modified concurrently.",
                            status_code=409,
                        )

                    if not _has_any_clinical_content(assessment):
                        raise NextCareApiError(
                            code="VALIDATION_ERROR",
                            message="Record at least one vital sign measurement or nursing observation before completing.",
                            status_code=400,
                            field_errors={
                                "observations": [
                                    "Provide at least one vital sign measurement or observation note."
                                ]
                            },
                        )

                    now = timezone.now()
                    handoff_note = validated_data.get("handoff_note", "").strip()
                    assessment.status = NursingAssessmentStatus.COMPLETED
                    assessment.completed_by = nurse_ctx.user
                    assessment.completed_at = now
                    assessment.handoff_confirmed = True
                    if handoff_note:
                        assessment.handoff_note = handoff_note
                    assessment.version += 1
                    assessment.save()

                    assessment = _assessment_queryset().get(id=assessment.id)
                    body = NursingAssessmentSerializer(assessment).data

                    record_audit_event(
                        request=request,
                        actor_user=nurse_ctx.user,
                        actor_role_code="R-04",
                        action="nursing.assessment.completed",
                        module_code="FR-NUR",
                        resource_type="NursingAssessment",
                        resource_id=assessment.id,
                        outcome=AuditOutcome.SUCCESS,
                        before_snapshot={"status": NursingAssessmentStatus.DRAFT},
                        after_snapshot={
                            "assessment_number": assessment.assessment_number,
                            "encounter_id": str(assessment.encounter_id),
                            "patient_id": str(assessment.patient_id),
                            "status": assessment.status,
                            "handoff_confirmed": True,
                            "escalation_flag": assessment.escalation_flag,
                            "version": assessment.version,
                        },
                    )
                    transaction.on_commit(
                        lambda a=assessment, c=corr_id: _safe_emit_nursing_realtime(
                            event_type="nursing.assessment.completed",
                            assessment=a,
                            correlation_id=c,
                        )
                    )
                    if (
                        django_apps.is_installed("apps.notifications")
                        and assessment.encounter.doctor_id
                        and assessment.encounter.doctor.user_id
                    ):
                        from apps.notifications.services import try_notify_users

                        try_notify_users(
                            recipient_users=[assessment.encounter.doctor.user],
                            workspace_slug="doctor",
                            department_id=assessment.department_id,
                            event_type="nur.completed",
                            event_key=f"nur-comp-{assessment.id}",
                            title=f"Vitals completed ({assessment.assessment_number})",
                            message="Outpatient nursing assessment and doctor handoff completed.",
                            resource_type="nursing_assessment",
                            resource_id=assessment.id,
                            module_code="FR-NUR",
                            priority="high" if assessment.escalation_flag else "normal",
                            action_path="/portal/doctor",
                            correlation_id=corr_id,
                            created_by=nurse_ctx.user,
                        )
                    complete_idempotency_lease(
                        lease_id=lease.lease_id,
                        lease_token=lease.lease_token,
                        response_status=200,
                        response_body=body,
                    )
                    return body
            except OperationalError as exc:
                if _is_transient_pg_error(exc) and attempt < MAX_SERIALIZATION_RETRIES - 1:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("Exceeded retry limit completing nursing assessment.")

    try:
        payload = _attempt()
    except PermissionDenied:
        if denial_sink:
            record_audit_event(**denial_sink)
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code="PERMISSION_DENIED",
        )
        raise
    except Exception as exc:
        err_code = getattr(exc, "code", None) or exc.__class__.__name__
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(err_code),
        )
        raise

    return NursingMutationResult(status_code=200, payload=payload)
