import logging
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.apps import apps as django_apps
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from redis.exceptions import RedisError
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.administration.models import Department, HospitalProfile, SystemConfiguration
from apps.administration.services import allocate_sequence_number
from apps.audit.models import AuditOutcome
from apps.beds.models import Ward
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import (
    acquire_idempotency_lease,
    complete_idempotency_lease,
    compute_request_sha256,
    release_failed_idempotency_lease,
    validate_idempotency_key,
)
from apps.common.realtime import emit_workspace_event, validate_realtime_envelope
from apps.emr.models import AllergyStatus, PatientAllergy
from apps.iam.models import PermissionAction, ScopeType, WorkspaceGrant
from apps.iam.services import active_grants_for_user, has_scoped_permission
from apps.ipd.models import ACTIVE_ADMISSION_STATUSES, Admission
from apps.prescriptions.models import Prescription, PrescriptionItem, PrescriptionStatus

from .inpatient_serializers import (
    InpatientNursingAssessmentSerializer,
    MedicationAdministrationRecordSerializer,
    SeniorNursingApprovalSerializer,
    ShiftHandoverSerializer,
)
from .models import (
    CarePlanStatus,
    CareTaskStatus,
    EscalationLevel,
    IntakeOutputRecord,
    IoEntryType,
    MarAdministrationStatus,
    MedicationAdministrationRecord,
    NursingAssessment,
    NursingAssessmentStatus,
    NursingCarePlan,
    NursingCareTask,
    SeniorApprovalRequestType,
    SeniorApprovalStatus,
    SeniorNursingApproval,
    ShiftHandover,
    ShiftHandoverStatus,
)

logger = logging.getLogger("nextcare.nursing.inpatient")
HOSPITAL_SCOPED_NUR_ROLES = frozenset({"R-01", "R-02"})


@dataclass(frozen=True)
class InpatientNursingContext:
    user: Any
    grant: WorkspaceGrant
    role_code: str
    hospital: HospitalProfile
    department_id: uuid.UUID | None
    is_hospital_scoped: bool


def _parse_uuid_or_404(raw_id: Any, label: str = "Resource") -> uuid.UUID:
    if isinstance(raw_id, uuid.UUID):
        return raw_id
    try:
        return uuid.UUID(str(raw_id))
    except (TypeError, ValueError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message=f"{label} was not found.",
            status_code=404,
        ) from exc


def resolve_inpatient_nursing_context(
    request,
    *,
    required_permissions: list[tuple[str, str, str]] | None = None,
    target_department_id: uuid.UUID | None = None,
    audit_resource_type: str = "NursingCarePlan",
    audit_resource_id: uuid.UUID | None = None,
) -> InpatientNursingContext:
    user = getattr(request, "user", None)
    grant = getattr(request, "active_grant", None)
    if grant is None and user is not None and getattr(user, "is_authenticated", False):
        session = getattr(request, "auth", None)
        if session is not None:
            grant = (
                active_grants_for_user(user)
                .select_related(
                    "workspace",
                    "user_role__role",
                    "user_role__department",
                    "user_role__department__hospital",
                )
                .filter(id=session.active_grant_id)
                .first()
            )
    if grant is None:
        raise PermissionDenied("Active workspace grant is required.")

    role_code = grant.user_role.role.code
    dept = grant.user_role.department
    hospital = (
        dept.hospital
        if dept is not None
        else HospitalProfile.objects.filter(is_active=True).order_by("created_at").first()
    )
    if hospital is None:
        raise NextCareApiError(
            code="HOSPITAL_NOT_CONFIGURED",
            message="No active HospitalProfile is configured.",
            status_code=409,
        )

    is_hospital_scoped = role_code in HOSPITAL_SCOPED_NUR_ROLES
    if required_permissions:
        authorized = any(
            has_scoped_permission(
                user,
                grant,
                module_code=mod,
                resource_code=res,
                action=act,
                department_id=target_department_id,
            )
            for mod, res, act in required_permissions
        )
        if not authorized:
            record_audit_event(
                request=request,
                actor_user=user,
                actor_role_code=role_code,
                action="auth.permission_denied",
                module_code="FR-NUR",
                resource_type=audit_resource_type,
                resource_id=audit_resource_id,
                outcome=AuditOutcome.DENIED,
                reason="missing_nursing_permission_or_scope",
            )
            raise PermissionDenied(
                "Required FR-NUR permission or department scope is not granted."
            )

    if (
        not is_hospital_scoped
        and target_department_id is not None
        and grant.user_role.department_id != target_department_id
    ):
        from apps.iam.models import RolePermission

        has_hosp_binding = RolePermission.objects.filter(
            role_id=grant.user_role.role_id,
            scope_type=ScopeType.HOSPITAL,
            permission__module_code="FR-NUR",
        ).exists()
        if not has_hosp_binding:
            record_audit_event(
                request=request,
                actor_user=user,
                actor_role_code=role_code,
                action="auth.permission_denied",
                module_code="FR-NUR",
                resource_type=audit_resource_type,
                resource_id=audit_resource_id,
                outcome=AuditOutcome.DENIED,
                reason=f"cross_department_nursing_access:{target_department_id}",
            )
            raise PermissionDenied("Cross-department nursing access is not permitted.")

    return InpatientNursingContext(
        user=user,
        grant=grant,
        role_code=role_code,
        hospital=hospital,
        department_id=grant.user_role.department_id,
        is_hospital_scoped=is_hospital_scoped,
    )


def _safe_emit_nursing_realtime(
    *,
    event_type: str,
    resource_type: str,
    resource_id: uuid.UUID,
    status_value: str,
    department_id: uuid.UUID,
    correlation_id: uuid.UUID,
    occurred_at,
    version: int = 1,
) -> None:
    try:
        envelope = validate_realtime_envelope(
            {
                "event_id": str(uuid.uuid4()),
                "event_type": event_type,
                "schema_version": 1,
                "resource_type": resource_type,
                "resource_id": str(resource_id),
                "version": max(1, int(version)),
                "status": status_value,
                "department_id": str(department_id),
                "occurred_at": occurred_at.isoformat(),
                "correlation_id": str(correlation_id),
            }
        )
        for ws in ("nursing", "ipd", "icu"):
            emit_workspace_event(f"workspace_{ws}", envelope)
    except (RedisError, Exception):
        logger.warning(
            "Inpatient nursing realtime dispatch skipped after non-fatal error",
            extra={"event_type": event_type, "resource_id": str(resource_id)},
            exc_info=True,
        )


def _try_notify_nursing_event(
    *,
    event_type: str,
    event_key: str,
    title: str,
    message: str,
    resource_type: str,
    resource_id: uuid.UUID,
    department_id: uuid.UUID,
    correlation_id: uuid.UUID,
    created_by,
    required_permission: tuple[str, str, str] | None = None,
) -> None:
    if not django_apps.is_installed("apps.notifications"):
        return
    from apps.notifications.services import try_notify_scoped_recipients

    for ws in ("nursing", "ipd"):
        try_notify_scoped_recipients(
            workspace_slug=ws,
            event_type=event_type,
            event_key=f"{event_key}-{ws}",
            title=title,
            message=message,
            resource_type=resource_type,
            resource_id=resource_id,
            module_code="FR-NUR",
            department_id=department_id,
            required_permission=required_permission,
            action_path=f"/portal/{ws}",
            correlation_id=correlation_id,
            created_by=created_by,
        )


def _resolve_active_admission(
    ctx: InpatientNursingContext, admission_id: uuid.UUID, *, lock: bool = False
) -> Admission:
    qs = Admission.objects.select_related("patient", "encounter", "department")
    if lock:
        qs = qs.select_for_update(of=("self",))
    adm = qs.filter(id=admission_id, hospital=ctx.hospital).first()
    if adm is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Inpatient admission was not found.",
            status_code=404,
        )
    if (
        not ctx.is_hospital_scoped
        and ctx.department_id is not None
        and adm.department_id != ctx.department_id
    ):
        raise PermissionDenied("Cross-department inpatient nursing access is not permitted.")
    if adm.status not in ACTIVE_ADMISSION_STATUSES:
        raise NextCareApiError(
            code="ADMISSION_NOT_ACTIVE",
            message=f"Admission {adm.admission_number} is '{adm.status}' and closed for new entries.",
            status_code=409,
        )
    return adm


def _find_matching_active_allergies(patient_id: uuid.UUID, item: PrescriptionItem) -> list[str]:
    item_tokens = " ".join(
        filter(
            None,
            [
                item.medicine_code_snapshot,
                item.medicine_name_snapshot,
                item.generic_name_snapshot,
                item.brand_name_snapshot,
            ],
        )
    ).lower()
    conflicts: list[str] = []
    for allergy in PatientAllergy.objects.filter(
        patient_id=patient_id, status=AllergyStatus.ACTIVE
    ):
        subst = (allergy.substance or "").strip().lower()
        if subst and (subst in item_tokens or any(w in subst for w in item_tokens.split() if len(w) >= 4)):
            conflicts.append(allergy.substance)
    return conflicts


def _is_high_alert_medication(item: PrescriptionItem) -> bool:
    """Check optional hospital SystemConfiguration for high-alert drugs without inventing lists."""
    now = timezone.now()
    cfg = (
        SystemConfiguration.objects.filter(
            config_key="nursing.high_alert_medicines",
            is_active=True,
            effective_from__lte=now,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=now))
        .order_by("-effective_from")
        .first()
    )
    if cfg is None or not isinstance(cfg.config_value, dict):
        return False
    codes = {str(c).strip().upper() for c in cfg.config_value.get("medicine_codes", []) if c}
    generics = {str(g).strip().lower() for g in cfg.config_value.get("generic_names", []) if g}
    if item.medicine_code_snapshot and item.medicine_code_snapshot.strip().upper() in codes:
        return True
    return bool(item.generic_name_snapshot and item.generic_name_snapshot.strip().lower() in generics)


def _enforce_configured_senior_approver_policy(ctx: InpatientNursingContext) -> None:
    """Honor optional SystemConfiguration('nursing.senior_approvers') allowlist if active."""
    now = timezone.now()
    cfg = (
        SystemConfiguration.objects.filter(
            config_key="nursing.senior_approvers",
            is_active=True,
            effective_from__lte=now,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=now))
        .order_by("-effective_from")
        .first()
    )
    if cfg is None or not isinstance(cfg.config_value, dict):
        return
    if not cfg.config_value.get("enforce_allowlist"):
        return
    allowed_usernames = {str(u).strip() for u in cfg.config_value.get("usernames", []) if u}
    allowed_user_ids = {str(uid).strip() for uid in cfg.config_value.get("user_ids", []) if uid}
    if ctx.user.username not in allowed_usernames and str(ctx.user.id) not in allowed_user_ids:
        raise PermissionDenied("User is not listed in active hospital nursing.senior_approvers policy.")


def _create_senior_approval_internal(
    *,
    department_id: uuid.UUID,
    admission_id: uuid.UUID | None,
    patient_id: uuid.UUID,
    request_type: str,
    target_resource_type: str,
    target_resource_id: uuid.UUID,
    clinical_justification: str,
    escalation_level: str,
    requested_by,
    correlation_id: uuid.UUID,
) -> SeniorNursingApproval:
    sa_num, _, _ = allocate_sequence_number(
        "NURSING_SENIOR_APPROVAL", default_prefix="NURSA", default_padding=6
    )
    now = timezone.now()
    approval = SeniorNursingApproval.objects.create(
        approval_number=sa_num,
        department_id=department_id,
        admission_id=admission_id,
        patient_id=patient_id,
        request_type=request_type,
        target_resource_type=target_resource_type,
        target_resource_id=target_resource_id,
        clinical_justification=clinical_justification.strip(),
        escalation_level=escalation_level,
        status=SeniorApprovalStatus.PENDING,
        requested_by=requested_by,
        requested_at=now,
    )
    _try_notify_nursing_event(
        event_type="nur.senior_approval_requested",
        event_key=f"nur-sa-req-{approval.id}",
        title=f"Senior nursing review needed ({sa_num})",
        message=f"Senior approval requested ({request_type}, level={escalation_level}).",
        resource_type="senior_nursing_approval",
        resource_id=approval.id,
        department_id=department_id,
        correlation_id=correlation_id,
        created_by=requested_by,
        required_permission=("FR-NUR", "senior_approval", PermissionAction.APPROVE),
    )
    transaction.on_commit(
        lambda a_id=approval.id, d_id=department_id: _safe_emit_nursing_realtime(
            event_type="nursing.senior_approval.updated",
            resource_type="senior_nursing_approval",
            resource_id=a_id,
            status_value=SeniorApprovalStatus.PENDING,
            department_id=d_id,
            correlation_id=correlation_id,
            occurred_at=now,
        )
    )
    return approval


def record_inpatient_assessment(
    request, validated_data: dict[str, Any], *, raw_idempotency_key: str | None
) -> tuple[int, dict[str, Any]]:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    adm_uuid = validated_data["admission_id"]
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "assessment", PermissionAction.CREATE)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="NursingAssessment",
    )
    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:ipd_assessment:{adm_uuid}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "admission_id": str(adm_uuid),
                "care_context": validated_data["care_context"],
                "assessment_type": validated_data["assessment_type"],
                "observations": validated_data.get("observations", ""),
                "escalation_flag": bool(validated_data.get("escalation_flag", False)),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            adm = _resolve_active_admission(ctx, adm_uuid)
            nur_num, _, _ = allocate_sequence_number(
                "NURSING_ASSESSMENT", default_prefix="NUR", default_padding=6
            )
            assessment = NursingAssessment.objects.create(
                assessment_number=nur_num,
                encounter=adm.encounter,
                admission=adm,
                patient=adm.patient,
                department=adm.department,
                assigned_doctor=adm.attending_doctor,
                recorded_by=ctx.user,
                completed_by=ctx.user,
                care_context=validated_data["care_context"],
                assessment_type=validated_data["assessment_type"],
                status=NursingAssessmentStatus.COMPLETED,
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
                handoff_confirmed=True,
                recorded_at=now,
                completed_at=now,
            )
            if assessment.escalation_flag:
                _create_senior_approval_internal(
                    department_id=adm.department_id,
                    admission_id=adm.id,
                    patient_id=adm.patient_id,
                    request_type=SeniorApprovalRequestType.CLINICAL_ESCALATION,
                    target_resource_type="nursing_assessment",
                    target_resource_id=assessment.id,
                    clinical_justification=assessment.escalation_note,
                    escalation_level=EscalationLevel.URGENT,
                    requested_by=ctx.user,
                    correlation_id=corr_id,
                )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="nursing.inpatient_assessment_recorded",
                module_code="FR-NUR",
                resource_type="NursingAssessment",
                resource_id=assessment.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "admission_id": str(adm.id),
                    "care_context": assessment.care_context,
                    "escalation_flag": assessment.escalation_flag,
                },
            )
            loaded = NursingAssessment.objects.select_related(
                "admission", "patient", "recorded_by"
            ).get(id=assessment.id)
            body = InpatientNursingAssessmentSerializer(loaded).data
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=201,
                response_body=body,
            )
            return 201, body
    except Exception as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(getattr(exc, "code", None) or exc.__class__.__name__),
        )
        raise


def list_inpatient_assessments(request, *, admission_id: str | None = None):
    adm_uuid = _parse_uuid_or_404(admission_id, "Admission") if admission_id else None
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first() if adm_uuid else None
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "assessment", PermissionAction.VIEW)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="NursingAssessment",
    )
    qs = NursingAssessment.objects.select_related("admission", "patient", "recorded_by").filter(
        admission__isnull=False,
        admission__hospital=ctx.hospital,
    )
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)
    if adm_uuid is not None:
        qs = qs.filter(admission_id=adm_uuid)
    return qs.order_by("-recorded_at", "-created_at")


def list_care_plans(request, *, admission_id: str | None = None):
    adm_uuid = _parse_uuid_or_404(admission_id, "Admission") if admission_id else None
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first() if adm_uuid else None
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "care_plan", PermissionAction.VIEW)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="NursingCarePlan",
    )
    qs = (
        NursingCarePlan.objects.select_related("created_by", "approved_by", "admission")
        .prefetch_related("tasks__completed_by")
        .filter(admission__hospital=ctx.hospital)
    )
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)
    if adm_uuid is not None:
        qs = qs.filter(admission_id=adm_uuid)
    return qs.order_by("-created_at")


def create_care_plan(request, validated_data: dict[str, Any]) -> NursingCarePlan:
    adm_uuid = validated_data["admission_id"]
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "care_plan", PermissionAction.CREATE)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="NursingCarePlan",
    )
    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        adm = _resolve_active_admission(ctx, adm_uuid)
        cp_num, _, _ = allocate_sequence_number(
            "NURSING_CARE_PLAN", default_prefix="NURCP", default_padding=6
        )
        req_review = bool(validated_data.get("require_senior_review", False))
        cp = NursingCarePlan.objects.create(
            plan_number=cp_num,
            admission=adm,
            patient=adm.patient,
            encounter=adm.encounter,
            department=adm.department,
            care_setting=validated_data["care_setting"],
            problem_statement=validated_data["problem_statement"],
            nursing_diagnosis=validated_data["nursing_diagnosis"],
            goal_description=validated_data["goal_description"],
            interventions=validated_data["interventions"],
            status=CarePlanStatus.UNDER_REVIEW if req_review else CarePlanStatus.ACTIVE,
            created_by=ctx.user,
        )
        for task_spec in validated_data.get("tasks", []):
            NursingCareTask.objects.create(
                care_plan=cp,
                admission=adm,
                title=task_spec["title"],
                instructions=task_spec.get("instructions", ""),
                frequency_label=task_spec.get("frequency_label", ""),
                scheduled_for=task_spec.get("scheduled_for"),
                assigned_to_id=task_spec.get("assigned_to_id"),
                status=CareTaskStatus.PENDING,
                created_by=ctx.user,
            )
        if req_review:
            _create_senior_approval_internal(
                department_id=adm.department_id,
                admission_id=adm.id,
                patient_id=adm.patient_id,
                request_type=SeniorApprovalRequestType.CARE_PLAN_REVIEW,
                target_resource_type="nursing_care_plan",
                target_resource_id=cp.id,
                clinical_justification=f"Care plan {cp.plan_number} submitted for senior review.",
                escalation_level=EscalationLevel.ROUTINE,
                requested_by=ctx.user,
                correlation_id=corr_id,
            )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="nursing.care_plan_created",
            module_code="FR-NUR",
            resource_type="NursingCarePlan",
            resource_id=cp.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"plan_number": cp.plan_number, "status": cp.status},
        )
        transaction.on_commit(
            lambda c_id=cp.id, c_ver=cp.version, c_st=cp.status, d_id=adm.department_id: (
                _safe_emit_nursing_realtime(
                    event_type="nursing.care_plan.updated",
                    resource_type="nursing_care_plan",
                    resource_id=c_id,
                    status_value=c_st,
                    department_id=d_id,
                    correlation_id=corr_id,
                    occurred_at=now,
                    version=c_ver,
                )
            )
        )
        return (
            NursingCarePlan.objects.select_related("created_by", "approved_by")
            .prefetch_related("tasks__completed_by")
            .get(id=cp.id)
        )


def add_care_task(request, care_plan_id_raw: str, validated_data: dict[str, Any]) -> NursingCareTask:
    cp_uuid = _parse_uuid_or_404(care_plan_id_raw, "NursingCarePlan")
    preview = NursingCarePlan.objects.only("department_id").filter(id=cp_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "care_plan", PermissionAction.UPDATE)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="NursingCarePlan",
        audit_resource_id=cp_uuid,
    )
    cp = NursingCarePlan.objects.select_related("admission").filter(
        id=cp_uuid, admission__hospital=ctx.hospital
    ).first()
    if cp is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="Nursing care plan was not found.", status_code=404
        )
    if cp.status in (CarePlanStatus.COMPLETED, CarePlanStatus.DISCONTINUED):
        raise NextCareApiError(
            code="CARE_PLAN_CLOSED",
            message=f"Care plan {cp.plan_number} is '{cp.status}' and closed.",
            status_code=409,
        )
    return NursingCareTask.objects.create(
        care_plan=cp,
        admission=cp.admission,
        title=validated_data["title"],
        instructions=validated_data.get("instructions", ""),
        frequency_label=validated_data.get("frequency_label", ""),
        scheduled_for=validated_data.get("scheduled_for"),
        assigned_to_id=validated_data.get("assigned_to_id"),
        status=CareTaskStatus.PENDING,
        created_by=ctx.user,
    )


def update_care_task(request, task_id_raw: str, validated_data: dict[str, Any]) -> NursingCareTask:
    task_uuid = _parse_uuid_or_404(task_id_raw, "NursingCareTask")
    preview = NursingCareTask.objects.select_related("care_plan").filter(id=task_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "care_plan", PermissionAction.UPDATE)],
        target_department_id=preview.care_plan.department_id if preview else None,
        audit_resource_type="NursingCareTask",
        audit_resource_id=task_uuid,
    )
    with transaction.atomic():
        task = (
            NursingCareTask.objects.select_for_update(of=("self",))
            .select_related("care_plan", "admission", "completed_by")
            .filter(id=task_uuid, admission__hospital=ctx.hospital)
            .first()
        )
        if task is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND", message="Nursing care task was not found.", status_code=404
            )
        if task.status in (CareTaskStatus.COMPLETED, CareTaskStatus.SKIPPED):
            raise NextCareApiError(
                code="TASK_ALREADY_CLOSED",
                message="Completed or skipped nursing task cannot transition further.",
                status_code=409,
            )
        task.status = validated_data["status"]
        task.outcome_note = validated_data.get("outcome_note", "")
        if task.status in (CareTaskStatus.COMPLETED, CareTaskStatus.SKIPPED):
            task.completed_by = ctx.user
            task.completed_at = timezone.now()
        task.save()
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action=f"nursing.care_task_{task.status}",
            module_code="FR-NUR",
            resource_type="NursingCareTask",
            resource_id=task.id,
            outcome=AuditOutcome.SUCCESS,
        )
        return task


def update_care_plan_status(
    request, care_plan_id_raw: str, validated_data: dict[str, Any]
) -> NursingCarePlan:
    cp_uuid = _parse_uuid_or_404(care_plan_id_raw, "NursingCarePlan")
    preview = NursingCarePlan.objects.only("department_id").filter(id=cp_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "care_plan", PermissionAction.UPDATE)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="NursingCarePlan",
        audit_resource_id=cp_uuid,
    )
    with transaction.atomic():
        cp = (
            NursingCarePlan.objects.select_for_update(of=("self",))
            .filter(id=cp_uuid, admission__hospital=ctx.hospital)
            .first()
        )
        if cp is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND", message="Nursing care plan was not found.", status_code=404
            )
        cp.status = validated_data["status"]
        cp.version += 1
        cp.save(update_fields=["status", "version", "updated_at"])
        return (
            NursingCarePlan.objects.select_related("created_by", "approved_by")
            .prefetch_related("tasks__completed_by")
            .get(id=cp.id)
        )


def list_mar_entries(request, *, admission_id: str | None = None):
    adm_uuid = _parse_uuid_or_404(admission_id, "Admission") if admission_id else None
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first() if adm_uuid else None
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "mar", PermissionAction.VIEW)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="MedicationAdministrationRecord",
    )
    qs = MedicationAdministrationRecord.objects.select_related(
        "prescription", "prescription_item", "administered_by", "recorded_by"
    ).filter(admission__hospital=ctx.hospital)
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)
    if adm_uuid is not None:
        qs = qs.filter(admission_id=adm_uuid)
    return qs.order_by("-scheduled_for", "-created_at")


def schedule_mar_dose(
    request, validated_data: dict[str, Any], *, raw_idempotency_key: str | None
) -> tuple[int, dict[str, Any]]:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    adm_uuid = validated_data["admission_id"]
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "mar", PermissionAction.CREATE)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="MedicationAdministrationRecord",
    )
    slot_key = validated_data["dose_slot_key"].strip()
    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:mar_schedule:{adm_uuid}:{validated_data['prescription_item_id']}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "admission_id": str(adm_uuid),
                "prescription_id": str(validated_data["prescription_id"]),
                "prescription_item_id": str(validated_data["prescription_item_id"]),
                "dose_slot_key": slot_key,
                "scheduled_for": validated_data["scheduled_for"].isoformat(),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    try:
        with transaction.atomic():
            adm = _resolve_active_admission(ctx, adm_uuid)
            rx = (
                Prescription.objects.filter(
                    id=validated_data["prescription_id"], patient=adm.patient
                )
                .select_related("patient")
                .first()
            )
            if rx is None:
                raise NextCareApiError(
                    code="INVALID_PRESCRIPTION",
                    message="Prescription does not belong to the admitted patient.",
                    status_code=400,
                )
            if rx.status != PrescriptionStatus.FINALIZED:
                raise NextCareApiError(
                    code="PRESCRIPTION_NOT_FINALIZED",
                    message=f"Only finalized prescriptions can be scheduled on MAR (status '{rx.status}').",
                    status_code=409,
                )
            if rx.valid_until is not None and rx.valid_until < timezone.localdate():
                raise NextCareApiError(
                    code="PRESCRIPTION_EXPIRED",
                    message="Prescription has expired and cannot be scheduled for administration.",
                    status_code=409,
                )
            rx_item = PrescriptionItem.objects.filter(
                id=validated_data["prescription_item_id"], prescription=rx
            ).first()
            if rx_item is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Prescription item was not found on selected prescription.",
                    status_code=404,
                )

            if MedicationAdministrationRecord.objects.filter(
                prescription_item=rx_item, dose_slot_key=slot_key
            ).exists():
                raise NextCareApiError(
                    code="DUPLICATE_MAR_SLOT",
                    message=f"Dose slot '{slot_key}' is already scheduled for {rx_item.medicine_name_snapshot}.",
                    status_code=409,
                )

            mar_num, _, _ = allocate_sequence_number(
                "NURSING_MAR", default_prefix="MAR", default_padding=6
            )
            mar = MedicationAdministrationRecord.objects.create(
                mar_number=mar_num,
                admission=adm,
                patient=adm.patient,
                encounter=adm.encounter,
                department=adm.department,
                prescription=rx,
                prescription_item=rx_item,
                care_setting=validated_data["care_setting"],
                dose_slot_key=slot_key,
                scheduled_for=validated_data["scheduled_for"],
                administration_status=MarAdministrationStatus.SCHEDULED,
                dose_unit=rx_item.dose_unit,
                route=rx_item.route,
                allergy_checked=False,
                recorded_by=ctx.user,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="nursing.mar_scheduled",
                module_code="FR-NUR",
                resource_type="MedicationAdministrationRecord",
                resource_id=mar.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "mar_number": mar.mar_number,
                    "prescription_id": str(rx.id),
                    "dose_slot_key": slot_key,
                },
            )
            loaded = MedicationAdministrationRecord.objects.select_related(
                "prescription", "prescription_item", "administered_by", "recorded_by"
            ).get(id=mar.id)
            body = MedicationAdministrationRecordSerializer(loaded).data
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=201,
                response_body=body,
            )
            return 201, body
    except IntegrityError as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code="DUPLICATE_MAR_SLOT",
        )
        raise NextCareApiError(
            code="DUPLICATE_MAR_SLOT",
            message="Concurrent MAR dose scheduling detected for the same dose slot.",
            status_code=409,
        ) from exc
    except Exception as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(getattr(exc, "code", None) or exc.__class__.__name__),
        )
        raise


def administer_mar_dose(
    request,
    mar_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    mar_uuid = _parse_uuid_or_404(mar_id_raw, "MedicationAdministrationRecord")
    preview = MedicationAdministrationRecord.objects.only("department_id").filter(id=mar_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "mar", PermissionAction.ADMINISTER)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="MedicationAdministrationRecord",
        audit_resource_id=mar_uuid,
    )
    if not validated_data.get("allergy_checked", True):
        raise ValidationError({"allergy_checked": ["Explicit allergy safety confirmation is required."]})

    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:mar_administer:{mar_uuid}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "mar_id": str(mar_uuid),
                "batch_number": validated_data.get("batch_number", ""),
                "route": validated_data.get("route", ""),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    try:
        with transaction.atomic():
            mar = (
                MedicationAdministrationRecord.objects.select_for_update(of=("self",))
                .select_related("admission", "patient", "prescription", "prescription_item")
                .filter(id=mar_uuid, admission__hospital=ctx.hospital)
                .first()
            )
            if mar is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND", message="MAR entry was not found.", status_code=404
                )
            if mar.admission.status not in ACTIVE_ADMISSION_STATUSES:
                raise NextCareApiError(
                    code="ADMISSION_NOT_ACTIVE",
                    message="Medication cannot be administered on a closed admission.",
                    status_code=409,
                )
            if mar.prescription.status != PrescriptionStatus.FINALIZED:
                raise NextCareApiError(
                    code="PRESCRIPTION_NOT_FINALIZED",
                    message=f"Prescription {mar.prescription.prescription_number} is '{mar.prescription.status}', administration blocked.",
                    status_code=409,
                )
            if mar.administration_status == MarAdministrationStatus.ADMINISTERED:
                raise NextCareApiError(
                    code="DUPLICATE_MAR_ADMINISTRATION",
                    message=f"Dose {mar.mar_number} has already been administered at {mar.administered_at}.",
                    status_code=409,
                )
            if mar.administration_status not in (
                MarAdministrationStatus.SCHEDULED,
                MarAdministrationStatus.EXCEPTION_PENDING,
            ):
                raise NextCareApiError(
                    code="INVALID_MAR_STATE",
                    message=f"MAR entry in '{mar.administration_status}' state cannot be directly administered.",
                    status_code=409,
                )

            # Allergy conflict guard
            allergy_conflicts = _find_matching_active_allergies(
                mar.patient_id, mar.prescription_item
            )
            if allergy_conflicts:
                approved_override = (
                    SeniorNursingApproval.objects.filter(
                        target_resource_type="mar_entry",
                        target_resource_id=mar.id,
                        request_type=SeniorApprovalRequestType.ALLERGY_OVERRIDE,
                        status=SeniorApprovalStatus.APPROVED,
                    )
                    .exclude(reviewed_by=ctx.user)
                    .first()
                )
                if approved_override is None:
                    raise NextCareApiError(
                        code="ALLERGY_CONFLICT",
                        message=(
                            f"Active allergy conflict ({', '.join(allergy_conflicts)}) detected for "
                            f"{mar.prescription_item.medicine_name_snapshot}. Senior clinical override approval is required."
                        ),
                        status_code=409,
                    )
                mar.allergy_override_approved_by = approved_override.reviewed_by

            # High-alert medication senior check guard (if configured in SystemConfiguration)
            if _is_high_alert_medication(mar.prescription_item):
                approved_ha = (
                    SeniorNursingApproval.objects.filter(
                        target_resource_type="mar_entry",
                        target_resource_id=mar.id,
                        request_type=SeniorApprovalRequestType.HIGH_ALERT_ADMINISTRATION,
                        status=SeniorApprovalStatus.APPROVED,
                    )
                    .exclude(reviewed_by=ctx.user)
                    .first()
                )
                if approved_ha is None:
                    raise NextCareApiError(
                        code="SENIOR_APPROVAL_REQUIRED",
                        message=f"High-alert medication {mar.prescription_item.medicine_name_snapshot} requires approved Senior Nursing verification.",
                        status_code=409,
                    )

            mar.administration_status = MarAdministrationStatus.ADMINISTERED
            mar.administered_dose = (
                validated_data.get("administered_dose") or mar.prescription_item.dose
            )
            mar.dose_unit = (
                validated_data.get("dose_unit") or mar.prescription_item.dose_unit
            )
            mar.route = validated_data.get("route") or mar.prescription_item.route
            mar.batch_number = validated_data.get("batch_number", "")
            mar.witnessed_by_id = validated_data.get("witnessed_by_id")
            now = timezone.now()
            mar.allergy_checked = True
            mar.administered_by = ctx.user
            mar.administered_at = now
            mar.version += 1
            mar.save()

            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="nursing.mar_administered",
                module_code="FR-NUR",
                resource_type="MedicationAdministrationRecord",
                resource_id=mar.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "mar_number": mar.mar_number,
                    "prescription_item_id": str(mar.prescription_item_id),
                    "dose_slot_key": mar.dose_slot_key,
                },
            )
            transaction.on_commit(
                lambda m_id=mar.id, m_ver=mar.version, d_id=mar.department_id: (
                    _safe_emit_nursing_realtime(
                        event_type="nursing.mar.updated",
                        resource_type="mar_entry",
                        resource_id=m_id,
                        status_value=MarAdministrationStatus.ADMINISTERED,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                        version=m_ver,
                    )
                )
            )
            loaded = MedicationAdministrationRecord.objects.select_related(
                "prescription", "prescription_item", "administered_by", "recorded_by"
            ).get(id=mar.id)
            body = MedicationAdministrationRecordSerializer(loaded).data
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=200,
                response_body=body,
            )
            return 200, body
    except IntegrityError as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code="DUPLICATE_MAR_ADMINISTRATION",
        )
        raise NextCareApiError(
            code="DUPLICATE_MAR_ADMINISTRATION",
            message="Dose slot was already administered concurrently.",
            status_code=409,
        ) from exc
    except Exception as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(getattr(exc, "code", None) or exc.__class__.__name__),
        )
        raise


def record_mar_exception(
    request,
    mar_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    mar_uuid = _parse_uuid_or_404(mar_id_raw, "MedicationAdministrationRecord")
    preview = MedicationAdministrationRecord.objects.only("department_id").filter(id=mar_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "mar", PermissionAction.ADMINISTER)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="MedicationAdministrationRecord",
        audit_resource_id=mar_uuid,
    )
    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:mar_exception:{mar_uuid}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "mar_id": str(mar_uuid),
                "status": validated_data["administration_status"],
                "reason": validated_data["exception_reason"],
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    try:
        with transaction.atomic():
            mar = (
                MedicationAdministrationRecord.objects.select_for_update(of=("self",))
                .select_related("admission", "patient", "prescription", "prescription_item")
                .filter(id=mar_uuid, admission__hospital=ctx.hospital)
                .first()
            )
            if mar is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND", message="MAR entry was not found.", status_code=404
                )
            if mar.administration_status == MarAdministrationStatus.ADMINISTERED:
                raise NextCareApiError(
                    code="INVALID_MAR_STATE",
                    message="Already administered dose cannot be converted to missed/refused.",
                    status_code=409,
                )
            mar.administration_status = validated_data["administration_status"]
            mar.exception_reason = validated_data["exception_reason"].strip()
            mar.escalation_required = bool(validated_data.get("escalation_required", False))
            mar.escalation_note = validated_data.get("escalation_note", "")
            mar.version += 1
            mar.save()

            if mar.escalation_required:
                _create_senior_approval_internal(
                    department_id=mar.department_id,
                    admission_id=mar.admission_id,
                    patient_id=mar.patient_id,
                    request_type=SeniorApprovalRequestType.MISSED_DOSE_ESCALATION,
                    target_resource_type="mar_entry",
                    target_resource_id=mar.id,
                    clinical_justification=(
                        f"MAR {mar.mar_number} ({mar.administration_status}): "
                        f"{mar.escalation_note or mar.exception_reason}"
                    ),
                    escalation_level=EscalationLevel.URGENT,
                    requested_by=ctx.user,
                    correlation_id=corr_id,
                )
            _try_notify_nursing_event(
                event_type="nur.mar_exception",
                event_key=f"nur-mar-exc-{mar.id}-v{mar.version}",
                title=f"MAR {mar.administration_status}: {mar.mar_number}",
                message=f"Dose slot {mar.dose_slot_key} marked {mar.administration_status}.",
                resource_type="mar_entry",
                resource_id=mar.id,
                department_id=mar.department_id,
                correlation_id=corr_id,
                created_by=ctx.user,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action=f"nursing.mar_{mar.administration_status}",
                module_code="FR-NUR",
                resource_type="MedicationAdministrationRecord",
                resource_id=mar.id,
                outcome=AuditOutcome.SUCCESS,
                reason=mar.exception_reason,
            )
            loaded = MedicationAdministrationRecord.objects.select_related(
                "prescription", "prescription_item", "administered_by", "recorded_by"
            ).get(id=mar.id)
            body = MedicationAdministrationRecordSerializer(loaded).data
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=200,
                response_body=body,
            )
            return 200, body
    except Exception as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(getattr(exc, "code", None) or exc.__class__.__name__),
        )
        raise


def list_intake_output_with_balance(request, *, admission_id_raw: str) -> dict[str, Any]:
    adm_uuid = _parse_uuid_or_404(admission_id_raw, "Admission")
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "intake_output", PermissionAction.VIEW)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="IntakeOutputRecord",
    )
    adm = Admission.objects.filter(id=adm_uuid, hospital=ctx.hospital).first()
    if adm is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="Admission was not found.", status_code=404
        )
    qs = IntakeOutputRecord.objects.select_related("recorded_by").filter(admission=adm)
    intake_sum = (
        qs.filter(entry_type=IoEntryType.INTAKE).aggregate(total=Sum("volume_ml"))["total"]
        or Decimal("0.00")
    )
    output_sum = (
        qs.filter(entry_type=IoEntryType.OUTPUT).aggregate(total=Sum("volume_ml"))["total"]
        or Decimal("0.00")
    )
    from .inpatient_serializers import IntakeOutputRecordSerializer

    return {
        "admission_id": str(adm.id),
        "total_intake_ml": format(intake_sum, ".2f"),
        "total_output_ml": format(output_sum, ".2f"),
        "net_balance_ml": format(intake_sum - output_sum, ".2f"),
        "records": IntakeOutputRecordSerializer(qs[:100], many=True).data,
    }


def record_intake_output(request, validated_data: dict[str, Any]) -> IntakeOutputRecord:
    adm_uuid = validated_data["admission_id"]
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "intake_output", PermissionAction.CREATE)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="IntakeOutputRecord",
    )
    with transaction.atomic():
        adm = _resolve_active_admission(ctx, adm_uuid)
        io_num, _, _ = allocate_sequence_number(
            "NURSING_IO", default_prefix="NURIO", default_padding=6
        )
        rec = IntakeOutputRecord.objects.create(
            record_number=io_num,
            admission=adm,
            patient=adm.patient,
            encounter=adm.encounter,
            department=adm.department,
            care_setting=validated_data["care_setting"],
            entry_type=validated_data["entry_type"],
            category=validated_data["category"],
            route_or_site=validated_data.get("route_or_site", ""),
            volume_ml=validated_data["volume_ml"],
            recorded_at=validated_data.get("recorded_at") or timezone.now(),
            notes=validated_data.get("notes", ""),
            recorded_by=ctx.user,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="nursing.intake_output_recorded",
            module_code="FR-NUR",
            resource_type="IntakeOutputRecord",
            resource_id=rec.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "entry_type": rec.entry_type,
                "volume_ml": str(rec.volume_ml),
                "admission_id": str(adm.id),
            },
        )
        return IntakeOutputRecord.objects.select_related("recorded_by").get(id=rec.id)


def list_shift_handovers(request, *, admission_id: str | None = None):
    adm_uuid = _parse_uuid_or_404(admission_id, "Admission") if admission_id else None
    preview = Admission.objects.only("department_id").filter(id=adm_uuid).first() if adm_uuid else None
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "handover", PermissionAction.VIEW)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="ShiftHandover",
    )
    qs = ShiftHandover.objects.select_related(
        "outgoing_nurse", "incoming_nurse", "senior_reviewed_by"
    ).filter(department__hospital=ctx.hospital)
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)
    if adm_uuid is not None:
        qs = qs.filter(admission_id=adm_uuid)
    return qs.order_by("-shift_date", "-submitted_at")


def create_shift_handover(
    request, validated_data: dict[str, Any], *, raw_idempotency_key: str | None
) -> tuple[int, dict[str, Any]]:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    adm_uuid = validated_data.get("admission_id")
    dept_uuid = validated_data.get("department_id")
    if dept_uuid is None and adm_uuid is not None:
        adm_preview = Admission.objects.only("department_id").filter(id=adm_uuid).first()
        dept_uuid = adm_preview.department_id if adm_preview else None

    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "handover", PermissionAction.CREATE)],
        target_department_id=dept_uuid,
        audit_resource_type="ShiftHandover",
    )
    resolved_dept_id = dept_uuid or ctx.department_id
    if resolved_dept_id is None:
        raise ValidationError({"department_id": ["department_id is required."]})

    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:handover:{resolved_dept_id}:{validated_data['shift_date'].isoformat()}:{validated_data['shift_code']}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "department_id": str(resolved_dept_id),
                "admission_id": str(adm_uuid) if adm_uuid else None,
                "shift_code": validated_data["shift_code"],
                "shift_date": validated_data["shift_date"].isoformat(),
                "summary_notes": validated_data["summary_notes"],
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            dept = Department.objects.filter(
                id=resolved_dept_id, hospital=ctx.hospital, is_active=True
            ).first()
            if dept is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND", message="Department was not found.", status_code=404
                )
            adm = _resolve_active_admission(ctx, adm_uuid) if adm_uuid else None
            ward = (
                Ward.objects.filter(
                    id=validated_data["ward_id"], hospital=ctx.hospital
                ).first()
                if validated_data.get("ward_id")
                else None
            )

            task_qs = NursingCareTask.objects.filter(
                admission__department=dept,
                status__in=[CareTaskStatus.PENDING, CareTaskStatus.IN_PROGRESS],
            )
            if adm is not None:
                task_qs = task_qs.filter(admission=adm)
            pending_tasks = [
                {
                    "task_id": str(t.id),
                    "admission_id": str(t.admission_id),
                    "title": t.title,
                    "status": t.status,
                }
                for t in task_qs[:25]
            ]

            alert_qs = MedicationAdministrationRecord.objects.filter(
                department=dept,
                administration_status__in=[
                    MarAdministrationStatus.MISSED,
                    MarAdministrationStatus.REFUSED,
                    MarAdministrationStatus.EXCEPTION_PENDING,
                ],
            )
            if adm is not None:
                alert_qs = alert_qs.filter(admission=adm)
            alerts = [
                {
                    "mar_id": str(m.id),
                    "mar_number": m.mar_number,
                    "status": m.administration_status,
                }
                for m in alert_qs[:25]
            ]

            sh_num, _, _ = allocate_sequence_number(
                "NURSING_SHIFT_HANDOVER", default_prefix="NURSH", default_padding=6
            )
            handover = ShiftHandover.objects.create(
                handover_number=sh_num,
                department=dept,
                ward=ward,
                admission=adm,
                care_setting=validated_data["care_setting"],
                shift_code=validated_data["shift_code"],
                shift_date=validated_data["shift_date"],
                hr_shift_reference=validated_data.get("hr_shift_reference", ""),
                outgoing_nurse=ctx.user,
                pending_tasks_snapshot=pending_tasks,
                clinical_alerts=alerts,
                summary_notes=validated_data["summary_notes"],
                status=ShiftHandoverStatus.SUBMITTED,
                submitted_at=now,
            )

            if validated_data.get("require_senior_signoff") and adm is not None:
                _create_senior_approval_internal(
                    department_id=dept.id,
                    admission_id=adm.id,
                    patient_id=adm.patient_id,
                    request_type=SeniorApprovalRequestType.SHIFT_HANDOVER_SIGNOFF,
                    target_resource_type="shift_handover",
                    target_resource_id=handover.id,
                    clinical_justification=f"Shift handover {handover.handover_number} awaiting senior review.",
                    escalation_level=EscalationLevel.ROUTINE,
                    requested_by=ctx.user,
                    correlation_id=corr_id,
                )

            _try_notify_nursing_event(
                event_type="nur.shift_handover",
                event_key=f"nur-sh-{handover.id}",
                title=f"Shift handover submitted ({handover.handover_number})",
                message=f"{handover.shift_code} handover submitted with {len(pending_tasks)} pending tasks.",
                resource_type="shift_handover",
                resource_id=handover.id,
                department_id=dept.id,
                correlation_id=corr_id,
                created_by=ctx.user,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="nursing.shift_handover_submitted",
                module_code="FR-NUR",
                resource_type="ShiftHandover",
                resource_id=handover.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "handover_number": handover.handover_number,
                    "pending_task_count": len(pending_tasks),
                },
            )
            loaded = ShiftHandover.objects.select_related(
                "outgoing_nurse", "incoming_nurse", "senior_reviewed_by"
            ).get(id=handover.id)
            body = ShiftHandoverSerializer(loaded).data
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=201,
                response_body=body,
            )
            return 201, body
    except Exception as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(getattr(exc, "code", None) or exc.__class__.__name__),
        )
        raise


def acknowledge_shift_handover(
    request, handover_id_raw: str, validated_data: dict[str, Any]
) -> ShiftHandover:
    sh_uuid = _parse_uuid_or_404(handover_id_raw, "ShiftHandover")
    preview = ShiftHandover.objects.only("department_id").filter(id=sh_uuid).first()
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "handover", PermissionAction.UPDATE)],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="ShiftHandover",
        audit_resource_id=sh_uuid,
    )
    with transaction.atomic():
        sh = (
            ShiftHandover.objects.select_for_update(of=("self",))
            .select_related("outgoing_nurse", "incoming_nurse", "senior_reviewed_by")
            .filter(id=sh_uuid, department__hospital=ctx.hospital)
            .first()
        )
        if sh is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND", message="Shift handover was not found.", status_code=404
            )
        if sh.outgoing_nurse_id == ctx.user.id:
            raise NextCareApiError(
                code="SAME_NURSE_HANDOVER_ACK",
                message="Outgoing nurse cannot acknowledge their own shift handover.",
                status_code=409,
            )
        if sh.status not in (ShiftHandoverStatus.SUBMITTED, ShiftHandoverStatus.REJECTED):
            raise NextCareApiError(
                code="INVALID_HANDOVER_STATE",
                message=f"Handover in '{sh.status}' state cannot be acknowledged.",
                status_code=409,
            )
        sh.incoming_nurse = ctx.user
        sh.acknowledged_at = timezone.now()
        sh.status = ShiftHandoverStatus.ACKNOWLEDGED
        if validated_data.get("acknowledgement_note"):
            sh.senior_review_note = validated_data["acknowledgement_note"]
        sh.save()
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="nursing.shift_handover_acknowledged",
            module_code="FR-NUR",
            resource_type="ShiftHandover",
            resource_id=sh.id,
            outcome=AuditOutcome.SUCCESS,
        )
        return sh


def list_senior_approvals(request, *, status_filter: str | None = None):
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[("FR-NUR", "assessment", PermissionAction.VIEW)],
        audit_resource_type="SeniorNursingApproval",
    )
    qs = SeniorNursingApproval.objects.select_related(
        "requested_by", "reviewed_by", "patient", "admission"
    ).filter(department__hospital=ctx.hospital)
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)
    if status_filter:
        qs = qs.filter(status=status_filter)
    return qs.order_by("-requested_at")


def create_senior_approval_request(
    request, validated_data: dict[str, Any]
) -> SeniorNursingApproval:
    adm_id = validated_data.get("admission_id")
    preview = Admission.objects.only("department_id").filter(id=adm_id).first() if adm_id else None
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[
            ("FR-NUR", "assessment", PermissionAction.CREATE),
            ("FR-NUR", "care_plan", PermissionAction.CREATE),
            ("FR-NUR", "mar", PermissionAction.CREATE),
        ],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="SeniorNursingApproval",
    )
    dept_id = preview.department_id if preview else ctx.department_id
    if dept_id is None:
        raise ValidationError({"admission_id": ["Department or admission_id context required."]})

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    with transaction.atomic():
        approval = _create_senior_approval_internal(
            department_id=dept_id,
            admission_id=adm_id,
            patient_id=validated_data["patient_id"],
            request_type=validated_data["request_type"],
            target_resource_type=validated_data["target_resource_type"],
            target_resource_id=validated_data["target_resource_id"],
            clinical_justification=validated_data["clinical_justification"],
            escalation_level=validated_data["escalation_level"],
            requested_by=ctx.user,
            correlation_id=corr_id,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="nursing.senior_approval_requested",
            module_code="FR-NUR",
            resource_type="SeniorNursingApproval",
            resource_id=approval.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"approval_number": approval.approval_number, "request_type": approval.request_type},
        )
        return SeniorNursingApproval.objects.select_related("requested_by", "reviewed_by").get(
            id=approval.id
        )


def decide_senior_approval(
    request,
    approval_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    sa_uuid = _parse_uuid_or_404(approval_id_raw, "SeniorNursingApproval")
    preview = SeniorNursingApproval.objects.only("department_id").filter(id=sa_uuid).first()
    decision = validated_data["decision"]
    req_perm = (
        ("FR-NUR", "senior_approval", PermissionAction.APPROVE)
        if decision == "approve"
        else ("FR-NUR", "senior_approval", PermissionAction.REJECT)
    )
    ctx = resolve_inpatient_nursing_context(
        request,
        required_permissions=[req_perm],
        target_department_id=preview.department_id if preview else None,
        audit_resource_type="SeniorNursingApproval",
        audit_resource_id=sa_uuid,
    )
    _enforce_configured_senior_approver_policy(ctx)

    lease = acquire_idempotency_lease(
        scope=f"FR-NUR:senior_decision:{sa_uuid}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "approval_id": str(sa_uuid),
                "decision": decision,
                "note": validated_data["review_decision_note"],
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            approval = (
                SeniorNursingApproval.objects.select_for_update(of=("self",))
                .select_related("requested_by", "reviewed_by", "department")
                .filter(id=sa_uuid, department__hospital=ctx.hospital)
                .first()
            )
            if approval is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Senior nursing approval request was not found.",
                    status_code=404,
                )
            if approval.requested_by_id == ctx.user.id:
                record_audit_event(
                    request=request,
                    actor_user=ctx.user,
                    actor_role_code=ctx.role_code,
                    action="auth.permission_denied",
                    module_code="FR-NUR",
                    resource_type="SeniorNursingApproval",
                    resource_id=approval.id,
                    outcome=AuditOutcome.DENIED,
                    reason="self_approval_forbidden",
                )
                raise PermissionDenied("Requester cannot self-approve or self-reject a senior nursing review.")
            if approval.status != SeniorApprovalStatus.PENDING:
                raise NextCareApiError(
                    code="APPROVAL_ALREADY_DECIDED",
                    message=f"Senior review {approval.approval_number} is already '{approval.status}'.",
                    status_code=409,
                )

            approval.status = (
                SeniorApprovalStatus.APPROVED if decision == "approve" else SeniorApprovalStatus.REJECTED
            )
            approval.reviewed_by = ctx.user
            approval.reviewed_at = now
            approval.review_decision_note = validated_data["review_decision_note"].strip()
            approval.save()

            if approval.target_resource_type == "shift_handover":
                sh = ShiftHandover.objects.filter(id=approval.target_resource_id).first()
                if sh is not None:
                    sh.status = (
                        ShiftHandoverStatus.SENIOR_APPROVED
                        if decision == "approve"
                        else ShiftHandoverStatus.REJECTED
                    )
                    sh.senior_reviewed_by = ctx.user
                    sh.senior_reviewed_at = now
                    sh.senior_review_note = approval.review_decision_note
                    sh.save()
            elif approval.target_resource_type == "nursing_care_plan":
                cp = NursingCarePlan.objects.filter(id=approval.target_resource_id).first()
                if cp is not None:
                    if decision == "approve":
                        cp.status = CarePlanStatus.ACTIVE
                        cp.approved_by = ctx.user
                        cp.approved_at = now
                    else:
                        cp.status = CarePlanStatus.UNDER_REVIEW
                    cp.version += 1
                    cp.save()
            elif approval.target_resource_type == "mar_entry" and decision == "approve":
                mar = MedicationAdministrationRecord.objects.filter(
                    id=approval.target_resource_id
                ).first()
                if mar is not None and approval.request_type == SeniorApprovalRequestType.ALLERGY_OVERRIDE:
                    mar.allergy_override_approved_by = ctx.user
                    mar.save(update_fields=["allergy_override_approved_by", "updated_at"])

            _try_notify_nursing_event(
                event_type="nur.senior_approval_decided",
                event_key=f"nur-sa-dec-{approval.id}",
                title=f"Senior review {approval.status}: {approval.approval_number}",
                message=f"Senior nursing review {approval.approval_number} marked {approval.status}.",
                resource_type="senior_nursing_approval",
                resource_id=approval.id,
                department_id=approval.department_id,
                correlation_id=corr_id,
                created_by=ctx.user,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action=f"nursing.senior_approval_{approval.status}",
                module_code="FR-NUR",
                resource_type="SeniorNursingApproval",
                resource_id=approval.id,
                outcome=AuditOutcome.SUCCESS,
                reason=approval.review_decision_note,
            )
            transaction.on_commit(
                lambda a_id=approval.id, a_st=approval.status, d_id=approval.department_id: (
                    _safe_emit_nursing_realtime(
                        event_type="nursing.senior_approval.updated",
                        resource_type="senior_nursing_approval",
                        resource_id=a_id,
                        status_value=a_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = SeniorNursingApproval.objects.select_related(
                "requested_by", "reviewed_by"
            ).get(id=approval.id)
            body = SeniorNursingApprovalSerializer(loaded).data
            complete_idempotency_lease(
                lease_id=lease.lease_id,
                lease_token=lease.lease_token,
                response_status=200,
                response_body=body,
            )
            return 200, body
    except Exception as exc:
        release_failed_idempotency_lease(
            lease_id=lease.lease_id,
            lease_token=lease.lease_token,
            error_code=str(getattr(exc, "code", None) or exc.__class__.__name__),
        )
        raise
