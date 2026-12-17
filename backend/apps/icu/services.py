import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from django.apps import apps as django_apps
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.administration.models import Department, HospitalProfile, SystemConfiguration
from apps.administration.services import allocate_sequence_number
from apps.appointments.models import DoctorProfile
from apps.audit.models import AuditOutcome
from apps.beds.contracts import (
    allocate_bed_for_admission,
    release_bed_for_discharge,
    transfer_bed_for_admission,
)
from apps.beds.models import (
    AllocationSourceContext,
    Bed,
    BedStatus,
    BedType,
    RoomType,
    WardType,
)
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
from apps.emergency.models import (
    ACTIVE_ER_VISIT_STATUSES,
    EmergencyVisit,
    ErDispositionType,
    ErVisitStatus,
)
from apps.iam.models import PermissionAction, RolePermission, ScopeType, WorkspaceGrant
from apps.iam.services import active_grants_for_user, has_scoped_permission
from apps.integration.models import IntegrationOutbox
from apps.integration.services import schedule_outbox_dispatch
from apps.ipd.contracts import (
    admit_patient_to_icu_contract,
    complete_ipd_discharge_from_icu_contract,
    require_specialty_bed_match,
    require_ward_ownership,
    sync_admission_bed_from_icu_contract,
)
from apps.ipd.models import (
    Admission,
    AdmissionProgressNote,
    AdmissionSource,
    AdmissionStatus,
    IpdProgressNoteType,
)
from apps.notifications.models import Notification, NotificationPriority
from apps.nursing.contracts import get_admission_nursing_summary
from apps.nursing.models import (
    AssessmentType,
    CareSetting,
    NursingAssessment,
    NursingAssessmentStatus,
)
from apps.patients.models import IdentityStatus, Patient

from .models import (
    ACTIVE_ICU_STAY_STATUSES,
    TERMINAL_ICU_STAY_STATUSES,
    IcuAdmissionSource,
    IcuClinicalNote,
    IcuDeviceEntryMode,
    IcuDeviceMonitoringRecord,
    IcuDeviceType,
    IcuEscalationEvent,
    IcuEscalationSeverity,
    IcuEscalationStatus,
    IcuEscalationTriggerSource,
    IcuFlowsheetEntry,
    IcuNoteType,
    IcuStay,
    IcuStayStatus,
)

logger = logging.getLogger("nextcare.icu")

HOSPITAL_SCOPED_ICU_ROLES = frozenset({"R-01", "R-02", "R-10", "R-15"})
CLINICAL_DECISION_ROLES = frozenset({"R-01", "R-03"})

ICU_WARD_TYPES = frozenset({WardType.ICU, WardType.NICU_PICU})
ICU_ACCEPTABLE_WARD_TYPES = frozenset({WardType.ICU, WardType.NICU_PICU, WardType.ISOLATION})
STEP_DOWN_WARD_TYPES = frozenset(
    {
        WardType.GENERAL,
        WardType.SEMI_PRIVATE,
        WardType.PRIVATE,
        WardType.ISOLATION,
        WardType.MATERNITY,
        WardType.DAY_CARE,
    }
)


@dataclass(frozen=True)
class IcuActorContext:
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
            code="RESOURCE_NOT_FOUND", message=f"{label} was not found.", status_code=404
        ) from exc


def resolve_icu_actor_context(
    request,
    *,
    required_permissions: list[tuple[str, str, str]] | None = None,
    target_department_id: uuid.UUID | None = None,
    audit_resource_type: str = "IcuStay",
    audit_resource_id: uuid.UUID | None = None,
) -> IcuActorContext:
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
    if grant is None or not user or not user.is_active:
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

    is_hospital_scoped = role_code in HOSPITAL_SCOPED_ICU_ROLES or RolePermission.objects.filter(
        role_id=grant.user_role.role_id,
        scope_type=ScopeType.HOSPITAL,
        permission__module_code="FR-ICU",
    ).exists()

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
                module_code="FR-ICU",
                resource_type=audit_resource_type,
                resource_id=audit_resource_id,
                outcome=AuditOutcome.DENIED,
                reason="missing_icu_permission_or_scope",
            )
            raise PermissionDenied("Required FR-ICU permission or department scope is not granted.")

    if (
        not is_hospital_scoped
        and target_department_id is not None
        and grant.user_role.department_id != target_department_id
    ):
        record_audit_event(
            request=request,
            actor_user=user,
            actor_role_code=role_code,
            action="auth.permission_denied",
            module_code="FR-ICU",
            resource_type=audit_resource_type,
            resource_id=audit_resource_id,
            outcome=AuditOutcome.DENIED,
            reason="department_scope_mismatch",
        )
        raise PermissionDenied("Target ICU record belongs to another department.")

    return IcuActorContext(
        user=user,
        grant=grant,
        role_code=role_code,
        hospital=hospital,
        department_id=dept.id if dept else None,
        is_hospital_scoped=is_hospital_scoped,
    )


def _safe_emit_icu_realtime(
    *,
    workspace_slug: str,
    event_type: str,
    resource_type: str,
    resource_id: uuid.UUID,
    version: int,
    status_value: str,
    department_id: uuid.UUID | None,
    correlation_id: uuid.UUID,
    occurred_at: datetime,
) -> None:
    """Emit zero-PHI ICU realtime event without failing committed transactions."""
    if department_id is None:
        return
    try:
        envelope = validate_realtime_envelope(
            {
                "event_id": str(uuid.uuid4()),
                "event_type": event_type,
                "schema_version": 1,
                "resource_type": resource_type,
                "resource_id": str(resource_id),
                "version": version,
                "occurred_at": occurred_at.isoformat(),
                "correlation_id": str(correlation_id),
                "department_id": str(department_id),
                "status": status_value,
            }
        )
        emit_workspace_event(
            f"workspace_{workspace_slug}",
            envelope,
        )
    except Exception as exc:
        logger.warning("ICU realtime dispatch skipped after non-fatal error: %s", exc)


def _try_notify_icu_event(
    *,
    workspace_slug: str,
    event_type: str,
    event_key: str,
    title: str,
    message: str,
    resource_type: str,
    resource_id: uuid.UUID,
    department_id: uuid.UUID | None,
    correlation_id: uuid.UUID,
    created_by,
    priority: str = NotificationPriority.NORMAL,
    action_path: str = "/icu",
) -> None:
    try:
        grants = WorkspaceGrant.objects.select_related(
            "user_role", "user_role__role", "user_role__user"
        ).filter(
            workspace__slug=workspace_slug,
            revoked_at__isnull=True,
            user_role__is_active=True,
            user_role__user__is_active=True,
        )
        if department_id is not None:
            grants = grants.filter(
                Q(user_role__department_id=department_id)
                | Q(user_role__role__code__in=["R-01", "R-02"])
            )
        recipient_ids = list(
            grants.values_list("user_role__user_id", flat=True).distinct()[:50]
        )
    except Exception:
        logger.exception("ICU notification recipient resolution failed for event_type=%s", event_type)
        return

    for uid in recipient_ids:
        try:
            with transaction.atomic():
                Notification.objects.get_or_create(
                    recipient_user_id=uid,
                    event_key=event_key[:180],
                    defaults={
                        "event_type": event_type,
                        "module_code": "FR-ICU",
                        "resource_type": resource_type,
                        "resource_id": resource_id,
                        "workspace_slug": workspace_slug,
                        "department_id": department_id,
                        "title": title[:160],
                        "message": message[:400],
                        "priority": priority,
                        "action_path": action_path[:200],
                        "correlation_id": correlation_id,
                        "created_by": created_by,
                    },
                )
        except Exception:
            logger.exception("ICU notification write failed for recipient_id=%s", uid)


def _emit_icu_outbox(
    *,
    event_type: str,
    aggregate_type: str,
    aggregate_id: uuid.UUID,
    payload: dict[str, Any],
    correlation_id: uuid.UUID,
    occurred_at: datetime,
) -> IntegrationOutbox:
    outbox = IntegrationOutbox.objects.create(
        event_id=uuid.UUID(str(payload["event_id"])) if payload.get("event_id") else uuid.uuid4(),
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=payload,
        occurred_at=occurred_at,
        available_at=occurred_at,
        correlation_id=correlation_id,
    )
    transaction.on_commit(lambda oid=outbox.id: schedule_outbox_dispatch(oid))
    return outbox


def _is_icu_bed(bed: Bed) -> bool:
    return (
        bed.ward.ward_type in ICU_WARD_TYPES
        or bed.bed_type == BedType.ICU_VENTILATOR
        or bed.room.room_type == RoomType.ICU_BAY
    )


def _validate_icu_bed(bed: Bed) -> None:
    if not bed.is_active or not bed.room.is_active or not bed.ward.is_active:
        raise NextCareApiError(
            code="BED_INACTIVE",
            message=f"Bed {bed.bed_code} or its ward/room is inactive.",
            status_code=409,
        )
    if bed.ward.ward_type not in ICU_ACCEPTABLE_WARD_TYPES and bed.bed_type != BedType.ICU_VENTILATOR:
        raise NextCareApiError(
            code="INVALID_ICU_BED",
            message=f"Bed {bed.bed_code} (ward type '{bed.ward.ward_type}') is not configured as an ICU/ventilator/isolation bed.",
            status_code=409,
        )


def _stay_prefetched_qs(hospital_id: uuid.UUID):
    return IcuStay.objects.select_related(
        "hospital",
        "admission",
        "patient",
        "encounter",
        "department",
        "current_bed",
        "current_bed__ward",
        "current_bed__room",
        "step_down_bed",
        "attending_intensivist",
        "attending_intensivist__user",
        "admitting_doctor",
    ).prefetch_related(
        "flowsheet_entries",
        "escalations",
        "clinical_notes",
        "device_readings",
    ).filter(hospital_id=hospital_id)


def list_icu_stays_queryset(request):
    ctx = resolve_icu_actor_context(
        request,
        required_permissions=[("FR-ICU", "stay", PermissionAction.VIEW)],
        audit_resource_type="IcuStay",
    )
    qs = _stay_prefetched_qs(ctx.hospital.id)
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)

    params = request.query_params
    status_val = (params.get("status") or "").strip()
    if status_val == "active":
        qs = qs.filter(status__in=list(ACTIVE_ICU_STAY_STATUSES))
    elif status_val:
        qs = qs.filter(status=status_val)

    acuity = (params.get("acuity_level") or "").strip()
    if acuity:
        qs = qs.filter(acuity_level=acuity)

    iso_raw = (params.get("isolation_required") or "").strip().lower()
    if iso_raw in ("true", "false"):
        qs = qs.filter(isolation_required=(iso_raw == "true"))

    vent_raw = (params.get("ventilator_dependent") or "").strip().lower()
    if vent_raw in ("true", "false"):
        qs = qs.filter(ventilator_dependent=(vent_raw == "true"))

    ward_id = (params.get("ward_id") or "").strip()
    if ward_id:
        qs = qs.filter(current_bed__ward_id=_parse_uuid_or_404(ward_id, "Ward"))

    bed_id = (params.get("bed_id") or "").strip()
    if bed_id:
        qs = qs.filter(current_bed_id=_parse_uuid_or_404(bed_id, "Bed"))

    dept_id = (params.get("department_id") or "").strip()
    if dept_id:
        parsed_dept = _parse_uuid_or_404(dept_id, "Department")
        if not ctx.is_hospital_scoped and parsed_dept != ctx.department_id:
            raise PermissionDenied("Cannot filter ICU stays for another department.")
        qs = qs.filter(department_id=parsed_dept)

    esc_raw = (params.get("has_open_escalation") or "").strip().lower()
    if esc_raw == "true":
        qs = qs.filter(
            escalations__status__in=[IcuEscalationStatus.OPEN, IcuEscalationStatus.ACKNOWLEDGED]
        ).distinct()
    elif esc_raw == "false":
        qs = qs.exclude(
            escalations__status__in=[IcuEscalationStatus.OPEN, IcuEscalationStatus.ACKNOWLEDGED]
        )

    search = (params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(stay_number__icontains=search)
            | Q(admission__admission_number__icontains=search)
            | Q(patient__uhid__icontains=search)
            | Q(patient__first_name__icontains=search)
            | Q(patient__last_name__icontains=search)
            | Q(current_bed__bed_code__icontains=search)
            | Q(primary_diagnosis__icontains=search)
        )
    return qs.order_by("-admitted_at", "-created_at")


def get_authorized_icu_stay(
    request,
    stay_id_raw: str,
    *,
    required_permissions: list[tuple[str, str, str]],
) -> tuple[IcuActorContext, IcuStay]:
    stay_id = _parse_uuid_or_404(stay_id_raw, "IcuStay")
    preview = IcuStay.objects.only("id", "hospital_id", "department_id").filter(id=stay_id).first()
    if preview is None:
        resolve_icu_actor_context(
            request,
            required_permissions=required_permissions,
            audit_resource_type="IcuStay",
            audit_resource_id=stay_id,
        )
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="ICU stay was not found.", status_code=404
        )
    ctx = resolve_icu_actor_context(
        request,
        required_permissions=required_permissions,
        target_department_id=preview.department_id,
        audit_resource_type="IcuStay",
        audit_resource_id=stay_id,
    )
    stay = _stay_prefetched_qs(ctx.hospital.id).filter(id=stay_id).first()
    if stay is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="ICU stay was not found.", status_code=404
        )
    return ctx, stay


def get_icu_occupancy_summary(request) -> dict[str, Any]:
    ctx = resolve_icu_actor_context(
        request,
        required_permissions=[("FR-ICU", "occupancy", PermissionAction.VIEW)],
        audit_resource_type="Bed",
    )
    icu_beds_qs = Bed.objects.select_related(
        "ward", "ward__department", "room"
    ).filter(
        hospital=ctx.hospital,
        ward__is_active=True,
        room__is_active=True,
    ).filter(
        Q(ward__ward_type__in=list(ICU_WARD_TYPES))
        | Q(bed_type=BedType.ICU_VENTILATOR)
        | Q(room__room_type=RoomType.ICU_BAY)
    )
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        icu_beds_qs = icu_beds_qs.filter(ward__department_id=ctx.department_id)

    ward_id = (request.query_params.get("ward_id") or "").strip()
    if ward_id:
        icu_beds_qs = icu_beds_qs.filter(ward_id=_parse_uuid_or_404(ward_id, "Ward"))

    beds = list(icu_beds_qs.order_by("ward__name", "room__room_number", "bed_code"))
    active_stays_by_bed = {
        s.current_bed_id: s
        for s in IcuStay.objects.select_related("patient", "admission", "attending_intensivist__user")
        .filter(
            hospital=ctx.hospital,
            status__in=list(ACTIVE_ICU_STAY_STATUSES),
            current_bed_id__isnull=False,
        )
    }

    summary = {
        "total_beds": 0,
        "occupied_beds": 0,
        "available_clean_beds": 0,
        "reserved_beds": 0,
        "cleaning_beds": 0,
        "isolation_blocked_beds": 0,
        "out_of_service_beds": 0,
        "ventilator_beds_total": 0,
        "ventilator_beds_available": 0,
    }
    ward_stats: dict[str, dict[str, Any]] = {}
    bed_rows = []
    for b in beds:
        if not b.is_active:
            continue
        summary["total_beds"] += 1
        if b.bed_type == BedType.ICU_VENTILATOR:
            summary["ventilator_beds_total"] += 1
            if b.status == BedStatus.AVAILABLE and b.is_clean:
                summary["ventilator_beds_available"] += 1

        if b.status == BedStatus.OCCUPIED:
            summary["occupied_beds"] += 1
        elif b.status == BedStatus.AVAILABLE and b.is_clean:
            summary["available_clean_beds"] += 1
        elif b.status == BedStatus.RESERVED:
            summary["reserved_beds"] += 1
        elif b.status in (BedStatus.CLEANING_REQUIRED, BedStatus.CLEANING_IN_PROGRESS):
            summary["cleaning_beds"] += 1
        elif b.status == BedStatus.ISOLATION_BLOCKED:
            summary["isolation_blocked_beds"] += 1
        elif b.status == BedStatus.OUT_OF_SERVICE:
            summary["out_of_service_beds"] += 1

        wk = str(b.ward_id)
        if wk not in ward_stats:
            ward_stats[wk] = {
                "ward_id": wk,
                "ward_code": b.ward.code,
                "ward_name": b.ward.name,
                "ward_type": b.ward.ward_type,
                "department_id": str(b.ward.department_id),
                "total_beds": 0,
                "occupied_beds": 0,
                "available_clean_beds": 0,
            }
        ward_stats[wk]["total_beds"] += 1
        if b.status == BedStatus.OCCUPIED:
            ward_stats[wk]["occupied_beds"] += 1
        elif b.status == BedStatus.AVAILABLE and b.is_clean:
            ward_stats[wk]["available_clean_beds"] += 1

        active_stay = active_stays_by_bed.get(b.id)
        bed_rows.append(
            {
                "bed_id": str(b.id),
                "bed_code": b.bed_code,
                "bed_label": b.bed_label,
                "bed_type": b.bed_type,
                "status": b.status,
                "is_clean": b.is_clean,
                "is_isolation_bed": b.is_isolation_bed,
                "ward_id": str(b.ward_id),
                "ward_code": b.ward.code,
                "ward_name": b.ward.name,
                "room_number": b.room.room_number,
                "department_id": str(b.ward.department_id),
                "active_icu_stay": (
                    {
                        "icu_stay_id": str(active_stay.id),
                        "stay_number": active_stay.stay_number,
                        "admission_id": str(active_stay.admission_id),
                        "admission_number": active_stay.admission.admission_number,
                        "patient_uhid": active_stay.patient.uhid,
                        "patient_name": active_stay.patient.full_name,
                        "acuity_level": active_stay.acuity_level,
                        "status": active_stay.status,
                        "ventilator_dependent": active_stay.ventilator_dependent,
                    }
                    if active_stay
                    else None
                ),
            }
        )

    return {
        "summary": summary,
        "wards": list(ward_stats.values()),
        "beds": bed_rows,
    }


def _resolve_intensivist(
    hospital: HospitalProfile, doctor_id: uuid.UUID | None, fallback_doctor: DoctorProfile | None
) -> DoctorProfile:
    if doctor_id is not None:
        doc = (
            DoctorProfile.objects.select_related("user", "department")
            .filter(id=doctor_id, department__hospital=hospital, user__is_active=True)
            .first()
        )
        if doc is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Attending intensivist DoctorProfile was not found or inactive.",
                status_code=404,
            )
        return doc
    if fallback_doctor is not None:
        return fallback_doctor
    raise ValidationError(
        {"attending_intensivist_id": ["Attending intensivist DoctorProfile is required."]}
    )


def admit_to_icu(
    request, validated_data: dict[str, Any], *, raw_idempotency_key: str | None
) -> tuple[int, dict[str, Any]]:
    from .serializers import IcuStayDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    adm_id = validated_data.get("admission_id")
    er_visit_id = validated_data.get("er_visit_id")
    patient_id = validated_data.get("patient_id")
    dept_id = validated_data.get("department_id")
    bed_id = validated_data.get("bed_id")

    if not adm_id and not er_visit_id and not patient_id:
        raise ValidationError(
            {"admission_id": ["Provide admission_id, er_visit_id, or patient_id for ICU admission."]}
        )

    preview_dept_id = dept_id
    if bed_id is not None:
        preview_bed = Bed.objects.select_related("ward").filter(id=bed_id).first()
        if preview_bed is not None:
            preview_dept_id = preview_bed.ward.department_id
    elif preview_dept_id is None and adm_id is not None:
        preview_adm = Admission.objects.only("department_id").filter(id=adm_id).first()
        preview_dept_id = preview_adm.department_id if preview_adm else None

    ctx = resolve_icu_actor_context(
        request,
        required_permissions=[("FR-ICU", "stay", PermissionAction.CREATE)],
        target_department_id=preview_dept_id,
        audit_resource_type="IcuStay",
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors/intensivists (R-03) or administration (R-01) may admit to ICU.")

    lease = acquire_idempotency_lease(
        scope=f"FR-ICU:admit:{ctx.hospital.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "admission_id": str(adm_id) if adm_id else None,
                "er_visit_id": str(er_visit_id) if er_visit_id else None,
                "patient_id": str(patient_id) if patient_id else None,
                "department_id": str(dept_id) if dept_id else None,
                "bed_id": str(bed_id) if bed_id else None,
                "acuity_level": validated_data["acuity_level"],
                "icu_indication": validated_data["icu_indication"].strip(),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            bed_exception_approved = bool(validated_data.get("bed_exception_approved", False))
            bed_exception_reason = (validated_data.get("bed_exception_reason") or "").strip()
            iso_req = bool(validated_data.get("isolation_required", False))
            vent_dep = bool(validated_data.get("ventilator_dependent", False))
            icu_bed = None

            if bed_id is not None:
                if bed_exception_approved:
                    raise ValidationError(
                        {"bed_exception_approved": ["Cannot set bed exception when bed_id is supplied."]}
                    )
                icu_bed = (
                    Bed.objects.select_related("ward", "ward__department", "room")
                    .filter(id=bed_id, hospital=ctx.hospital)
                    .first()
                )
                if icu_bed is None:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Selected ICU bed was not found.",
                        status_code=404,
                    )
                _validate_icu_bed(icu_bed)
                if (
                    not ctx.is_hospital_scoped
                    and ctx.department_id != icu_bed.ward.department_id
                ):
                    raise PermissionDenied("Cannot admit into another department's ICU bed.")

            admission: Admission
            source_type = validated_data["source_type"]
            primary_dx = (validated_data.get("primary_diagnosis") or "").strip()
            icu_indication = validated_data["icu_indication"].strip()
            if not icu_indication:
                raise ValidationError({"icu_indication": ["Clinical ICU indication is required."]})

            er_visit = None
            if adm_id is not None:
                # Lock Admission cleanly without joins, ORDER BY, or LIMIT so PostgreSQL
                # EvalPlanQual never drops the row under concurrent bed/department updates.
                try:
                    Admission.objects.select_for_update().order_by().only("id").get(
                        id=adm_id, hospital=ctx.hospital
                    )
                except Admission.DoesNotExist as exc:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Inpatient admission was not found.",
                        status_code=404,
                    ) from exc

                admission = (
                    Admission.objects.select_related(
                        "patient",
                        "encounter",
                        "department",
                        "current_bed",
                        "current_bed__ward",
                        "current_bed__room",
                        "active_bed_allocation",
                        "attending_doctor",
                    )
                    .get(id=adm_id, hospital=ctx.hospital)
                )
                require_ward_ownership(admission)
                if admission.status not in (AdmissionStatus.ADMITTED, AdmissionStatus.TRANSFER_PENDING):
                    raise NextCareApiError(
                        code="ADMISSION_NOT_ACTIVE",
                        message=f"Admission {admission.admission_number} is '{admission.status}' and cannot enter ICU.",
                        status_code=409,
                    )
                patient = admission.patient
                if (
                    patient.identity_status == IdentityStatus.MERGED
                    or patient.merged_into_patient_id is not None
                ):
                    raise NextCareApiError(
                        code="PATIENT_MERGED",
                        message="Cannot admit a merged patient identity to ICU.",
                        status_code=409,
                    )
                if IcuStay.objects.select_for_update(of=("self",)).order_by().filter(
                    Q(admission=admission) | Q(patient=patient),
                    status__in=list(ACTIVE_ICU_STAY_STATUSES),
                ).exists():
                    raise NextCareApiError(
                        code="DUPLICATE_ACTIVE_ICU_STAY",
                        message=f"Patient {patient.uhid} already has an active ICU stay.",
                        status_code=409,
                    )

                if icu_bed is not None:
                    if admission.current_bed_id is None:
                        bed_obj, alloc_obj = allocate_bed_for_admission(
                            hospital_id=ctx.hospital.id,
                            bed_id=icu_bed.id,
                            patient=patient,
                            admission_id=admission.id,
                            encounter=admission.encounter,
                            actor_user=ctx.user,
                            source_context=AllocationSourceContext.IPD_ADMISSION,
                            isolation_precaution=iso_req or admission.isolation_required,
                            notes=f"ICU Admission move for {admission.admission_number}",
                            correlation_id=corr_id,
                        )
                    elif admission.current_bed_id != icu_bed.id:
                        _from_b, bed_obj, alloc_obj = transfer_bed_for_admission(
                            hospital_id=ctx.hospital.id,
                            from_bed_id=admission.current_bed_id,
                            to_bed_id=icu_bed.id,
                            admission_id=admission.id,
                            patient=patient,
                            actor_user=ctx.user,
                            reason=f"Transferred to ICU: {icu_indication[:180]}",
                            isolation_precaution=iso_req or admission.isolation_required,
                            notes=f"ICU Admission from {admission.current_bed.bed_code}",
                            correlation_id=corr_id,
                        )
                    else:
                        bed_obj = admission.current_bed
                        alloc_obj = admission.active_bed_allocation

                    if admission.current_bed_id != bed_obj.id:
                        sync_admission_bed_from_icu_contract(
                            request=request,
                            admission=admission,
                            new_bed=bed_obj,
                            new_allocation=alloc_obj,
                            event_action="bed_transferred_to_icu",
                            reason=f"ICU admission ({icu_indication[:150]})",
                            actor_user=ctx.user,
                            actor_role_code=ctx.role_code,
                            correlation_id=corr_id,
                        )
                    icu_bed = bed_obj
                    active_alloc = alloc_obj
                elif admission.current_bed_id is not None:
                    _validate_icu_bed(admission.current_bed)
                    icu_bed = admission.current_bed
                    active_alloc = admission.active_bed_allocation
                else:
                    if not bed_exception_approved or not bed_exception_reason:
                        raise NextCareApiError(
                            code="ICU_BED_REQUIRED",
                            message="An ICU bed_id is required unless an approved bed exception reason is provided.",
                            status_code=409,
                        )
                    active_alloc = None

                target_dept = icu_bed.ward.department if icu_bed else admission.department
                if not primary_dx:
                    primary_dx = admission.provisional_diagnosis
                intensivist = _resolve_intensivist(
                    ctx.hospital,
                    validated_data.get("attending_intensivist_id"),
                    admission.attending_doctor,
                )
            else:
                if er_visit_id is not None:
                    try:
                        EmergencyVisit.objects.select_for_update().order_by().only("id").get(
                            id=er_visit_id, hospital=ctx.hospital
                        )
                    except EmergencyVisit.DoesNotExist as exc:
                        raise NextCareApiError(
                            code="RESOURCE_NOT_FOUND",
                            message="Emergency visit was not found.",
                            status_code=404,
                        ) from exc
                    er_visit = (
                        EmergencyVisit.objects.select_related(
                            "patient", "encounter", "department", "attending_doctor", "admitted_admission"
                        )
                        .get(id=er_visit_id, hospital=ctx.hospital)
                    )
                    if er_visit.admitted_admission_id is not None:
                        raise NextCareApiError(
                            code="ER_ALREADY_ADMITTED",
                            message="ER visit already has an IPD admission; pass admission_id to transfer into ICU.",
                            status_code=409,
                        )
                    if er_visit.status not in ACTIVE_ER_VISIT_STATUSES:
                        raise NextCareApiError(
                            code="ER_VISIT_NOT_ACTIVE",
                            message=f"ER visit {er_visit.visit_number} is '{er_visit.status}'.",
                            status_code=409,
                        )
                    patient = er_visit.patient
                    encounter_anchor = er_visit.encounter
                    fallback_doc = er_visit.attending_doctor
                    if not primary_dx:
                        primary_dx = er_visit.chief_complaint[:300]
                    adm_src = AdmissionSource.EMERGENCY_REFERRAL
                    if validated_data.get("source_type") == IcuAdmissionSource.IPD_TRANSFER:
                        source_type = IcuAdmissionSource.EMERGENCY_RESUSCITATION
                else:
                    try:
                        Patient.objects.select_for_update().order_by().only("id").get(
                            id=patient_id, hospital=ctx.hospital
                        )
                    except Patient.DoesNotExist as exc:
                        raise NextCareApiError(
                            code="RESOURCE_NOT_FOUND",
                            message="Patient was not found in this hospital.",
                            status_code=404,
                        ) from exc
                    patient = Patient.objects.get(id=patient_id, hospital=ctx.hospital)
                    encounter_anchor = None
                    fallback_doc = None
                    adm_src = AdmissionSource.DIRECT_INPATIENT
                    if not primary_dx:
                        raise ValidationError({"primary_diagnosis": ["primary_diagnosis is required."]})

                if (
                    patient.identity_status == IdentityStatus.MERGED
                    or patient.merged_into_patient_id is not None
                ):
                    raise NextCareApiError(
                        code="PATIENT_MERGED",
                        message="Cannot admit a merged patient identity to ICU.",
                        status_code=409,
                    )
                if IcuStay.objects.select_for_update(of=("self",)).filter(
                    patient=patient, status__in=list(ACTIVE_ICU_STAY_STATUSES)
                ).exists():
                    raise NextCareApiError(
                        code="DUPLICATE_ACTIVE_ICU_STAY",
                        message=f"Patient {patient.uhid} already has an active ICU stay.",
                        status_code=409,
                    )

                if icu_bed is not None:
                    target_dept = icu_bed.ward.department
                elif dept_id is not None:
                    target_dept = Department.objects.filter(
                        id=dept_id, hospital=ctx.hospital, is_active=True, is_clinical=True
                    ).first()
                    if target_dept is None:
                        raise NextCareApiError(
                            code="INVALID_DEPARTMENT",
                            message="Target ICU department must be active and clinical.",
                            status_code=400,
                        )
                elif ctx.department_id is not None:
                    target_dept = Department.objects.filter(
                        id=ctx.department_id, hospital=ctx.hospital, is_active=True, is_clinical=True
                    ).first()
                    if target_dept is None:
                        raise NextCareApiError(
                            code="INVALID_DEPARTMENT",
                            message="Caller department must be active and clinical.",
                            status_code=400,
                        )
                else:
                    raise ValidationError({"department_id": ["Clinical ICU department_id is required."]})

                if not ctx.is_hospital_scoped and ctx.department_id != target_dept.id:
                    raise PermissionDenied("Cannot admit into another ICU department.")

                intensivist = _resolve_intensivist(
                    ctx.hospital, validated_data.get("attending_intensivist_id"), fallback_doc
                )
                if (
                    er_visit is not None
                    and er_visit.observation_bed_allocation_id
                    and er_visit.observation_bed_id
                ):
                    obs_alloc = er_visit.observation_bed_allocation
                    if obs_alloc.allocation_status == "active":
                        release_bed_for_discharge(
                            hospital_id=ctx.hospital.id,
                            bed_id=er_visit.observation_bed_id,
                            allocation_id=er_visit.observation_bed_allocation_id,
                            actor_user=ctx.user,
                            reason=f"ER Disposition to ICU ({er_visit.visit_number})",
                            correlation_id=corr_id,
                        )
                admission = admit_patient_to_icu_contract(
                    request=request,
                    hospital=ctx.hospital,
                    patient=patient,
                    target_department=target_dept,
                    attending_doctor=intensivist,
                    admission_source=adm_src,
                    provisional_diagnosis=primary_dx,
                    chief_complaint=er_visit.chief_complaint if er_visit else primary_dx,
                    clinical_summary=icu_indication,
                    encounter=encounter_anchor,
                    er_referral_reference=er_visit.visit_number if er_visit else "",
                    bed_id=icu_bed.id if icu_bed else None,
                    bed_exception_approved=bed_exception_approved,
                    bed_exception_reason=bed_exception_reason,
                    isolation_required=iso_req,
                    actor_user=ctx.user,
                    actor_role_code=ctx.role_code,
                    correlation_id=corr_id,
                )
                icu_bed = admission.current_bed
                active_alloc = admission.active_bed_allocation

                if er_visit is not None:
                    er_visit.status = ErVisitStatus.ADMITTED_TO_IPD
                    er_visit.disposition_type = ErDispositionType.ADMIT_IPD
                    er_visit.admitted_admission = admission
                    er_visit.disposition_decided_at = now
                    er_visit.disposition_decided_by = ctx.user
                    er_visit.disposition_notes = f"Direct ICU Admission {admission.admission_number}"
                    er_visit.version += 1
                    er_visit.updated_by = ctx.user
                    er_visit.save()

            stay_num, _, _ = allocate_sequence_number(
                "ICU_STAY", default_prefix="ICU", default_padding=6
            )
            try:
                with transaction.atomic():
                    stay = IcuStay.objects.create(
                        stay_number=stay_num,
                        hospital=ctx.hospital,
                        admission=admission,
                        patient=admission.patient,
                        encounter=admission.encounter,
                        department=target_dept,
                        current_bed=icu_bed,
                        active_bed_allocation=active_alloc,
                        attending_intensivist=intensivist,
                        admitting_doctor=admission.admitting_doctor,
                        source_type=source_type,
                        acuity_level=validated_data["acuity_level"],
                        status=IcuStayStatus.ADMITTED,
                        isolation_required=iso_req or admission.isolation_required,
                        ventilator_dependent=vent_dep,
                        bed_exception_approved=(icu_bed is None and bed_exception_approved),
                        bed_exception_reason=bed_exception_reason if (icu_bed is None and bed_exception_approved) else "",
                        primary_diagnosis=primary_dx[:300],
                        icu_indication=icu_indication,
                        apache_sofa_summary=(validated_data.get("apache_sofa_summary") or "").strip(),
                        admitted_at=now,
                        created_by=ctx.user,
                        updated_by=ctx.user,
                    )
            except IntegrityError as exc:
                constraint_name = getattr(
                    getattr(exc.__cause__, "diag", None),
                    "constraint_name",
                    None,
                )
                if constraint_name not in {
                    "uq_icu_active_stay_per_admission",
                    "uq_icu_active_stay_per_patient",
                }:
                    raise
                raise NextCareApiError(
                    code="DUPLICATE_ACTIVE_ICU_STAY",
                    message=f"Patient {admission.patient.uhid} already has an active ICU stay.",
                    status_code=409,
                ) from exc

            _emit_icu_outbox(
                event_type="icu.stay_changed.v1",
                aggregate_type="IcuStay",
                aggregate_id=stay.id,
                payload={
                    "event_id": str(uuid.uuid4()),
                    "event_action": "admitted",
                    "icu_stay_id": str(stay.id),
                    "stay_number": stay.stay_number,
                    "admission_id": str(admission.id),
                    "patient_id": str(admission.patient_id),
                    "department_id": str(target_dept.id),
                    "bed_id": str(icu_bed.id) if icu_bed else None,
                    "status": stay.status,
                    "acuity_level": stay.acuity_level,
                    "occurred_at": now.isoformat(),
                },
                correlation_id=corr_id,
                occurred_at=now,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="icu.admitted",
                module_code="FR-ICU",
                resource_type="IcuStay",
                resource_id=stay.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "stay_number": stay.stay_number,
                    "admission_id": str(admission.id),
                    "bed_id": str(icu_bed.id) if icu_bed else None,
                    "acuity_level": stay.acuity_level,
                },
            )
            for ws in ("icu", "ipd", "nursing"):
                _try_notify_icu_event(
                    workspace_slug=ws,
                    event_type="icu.stay_admitted",
                    event_key=f"icu-admit-{stay.id}-{ws}",
                    title=f"ICU Admission {stay.stay_number}",
                    message=f"Patient admitted to {target_dept.name} ({stay.acuity_level}).",
                    resource_type="icu_stay",
                    resource_id=stay.id,
                    department_id=target_dept.id,
                    correlation_id=corr_id,
                    created_by=ctx.user,
                    priority=NotificationPriority.HIGH,
                )
            transaction.on_commit(
                lambda s_id=stay.id, s_ver=stay.version, s_st=stay.status, d_id=target_dept.id: (
                    _safe_emit_icu_realtime(
                        workspace_slug="icu",
                        event_type="icu.stay.updated",
                        resource_type="icu_stay",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _stay_prefetched_qs(ctx.hospital.id).get(id=stay.id)
            body = IcuStayDetailSerializer(loaded).data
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


def update_icu_stay_status(
    request, stay_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import IcuStayDetailSerializer

    ctx, preview = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "stay", PermissionAction.UPDATE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors (R-03) or administration (R-01) may update ICU stay status.")

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        stay = (
            IcuStay.objects.select_for_update(of=("self",))
            .filter(id=preview.id, hospital=ctx.hospital)
            .first()
        )
        if stay.status in TERMINAL_ICU_STAY_STATUSES:
            raise NextCareApiError(
                code="ICU_STAY_NOT_ACTIVE",
                message=f"ICU stay {stay.stay_number} is already '{stay.status}'.",
                status_code=409,
            )
        new_status = validated_data.get("status")
        if new_status and new_status != stay.status:
            stay.status = new_status
            if new_status == IcuStayStatus.STABILIZED and stay.stabilized_at is None:
                stay.stabilized_at = now
            elif new_status == IcuStayStatus.STEP_DOWN_PLANNED and stay.step_down_planned_at is None:
                stay.step_down_planned_at = now

        for field in ("acuity_level", "ventilator_dependent", "isolation_required", "apache_sofa_summary"):
            if field in validated_data:
                setattr(stay, field, validated_data[field])
        if validated_data.get("notes"):
            stay.outcome_notes = validated_data["notes"].strip()
        stay.version += 1
        stay.updated_by = ctx.user
        stay.save()

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="icu.stay_updated",
            module_code="FR-ICU",
            resource_type="IcuStay",
            resource_id=stay.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"status": stay.status, "acuity_level": stay.acuity_level},
        )
        transaction.on_commit(
            lambda s_id=stay.id, s_ver=stay.version, s_st=stay.status, d_id=stay.department_id: (
                _safe_emit_icu_realtime(
                    workspace_slug="icu",
                    event_type="icu.stay.updated",
                    resource_type="icu_stay",
                    resource_id=s_id,
                    version=s_ver,
                    status_value=s_st,
                    department_id=d_id,
                    correlation_id=corr_id,
                    occurred_at=now,
                )
            )
        )
    loaded = _stay_prefetched_qs(ctx.hospital.id).get(id=stay.id)
    return IcuStayDetailSerializer(loaded).data


def _evaluate_configured_icu_thresholds(
    entry: IcuFlowsheetEntry, now: datetime
) -> list[dict[str, Any]]:
    """Evaluate vital/flowsheet metrics strictly against active SystemConfiguration rules."""
    cfg = (
        SystemConfiguration.objects.filter(
            config_key="icu.escalation_policy",
            effective_from__lte=now,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=now))
        .first()
    )
    if cfg is None or not isinstance(cfg.config_value, dict):
        return []
    policy = cfg.config_value
    if not policy.get("auto_evaluate_flowsheet"):
        return []
    thresholds = policy.get("thresholds")
    if not isinstance(thresholds, dict) or not thresholds:
        return []

    breaches: list[dict[str, Any]] = []
    checks = [
        ("spo2_min", entry.spo2_percent, "<", "SpO2 below configured minimum"),
        ("map_min", entry.mean_arterial_pressure, "<", "MAP below configured minimum"),
        ("systolic_bp_min", entry.systolic_bp_mmhg, "<", "Systolic BP below configured minimum"),
        ("heart_rate_max", entry.heart_rate_bpm, ">", "Heart rate above configured maximum"),
        ("heart_rate_min", entry.heart_rate_bpm, "<", "Heart rate below configured minimum"),
        ("respiratory_rate_max", entry.respiratory_rate, ">", "Respiratory rate above configured maximum"),
        ("gcs_max", entry.gcs_total, "<=", "GCS score at or below configured escalation threshold"),
        ("lactate_min", entry.lactate_mmol_l, ">=", "Lactate at or above configured threshold"),
        ("temperature_max", entry.temperature_c, ">=", "Temperature at or above configured threshold"),
    ]
    for key, val, op, label in checks:
        if key not in thresholds or val is None:
            continue
        try:
            limit_dec = Decimal(str(thresholds[key]))
            val_dec = Decimal(str(val))
        except Exception:
            continue
        hit = (
            (op == "<" and val_dec < limit_dec)
            or (op == ">" and val_dec > limit_dec)
            or (op == "<=" and val_dec <= limit_dec)
            or (op == ">=" and val_dec >= limit_dec)
        )
        if hit:
            breaches.append(
                {
                    "rule": key,
                    "observed": str(val_dec),
                    "threshold": str(limit_dec),
                    "description": label,
                }
            )
    return breaches


def record_icu_flowsheet(
    request, stay_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import IcuFlowsheetEntrySerializer

    ctx, preview = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "flowsheet", PermissionAction.CREATE)],
    )
    if ctx.role_code not in ("R-01", "R-03", "R-04"):
        raise PermissionDenied("Only doctors, nurses, or admin may record ICU flowsheets.")

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    rec_at = validated_data.get("recorded_at") or now

    with transaction.atomic():
        stay = (
            IcuStay.objects.select_for_update(of=("self",))
            .select_related("admission", "patient", "encounter", "department", "current_bed", "attending_intensivist")
            .filter(id=preview.id, hospital=ctx.hospital)
            .first()
        )
        if stay.status in TERMINAL_ICU_STAY_STATUSES:
            raise NextCareApiError(
                code="ICU_STAY_NOT_ACTIVE",
                message=f"Cannot record flowsheet for {stay.status} ICU stay.",
                status_code=409,
            )

        gcs_eye = validated_data.get("gcs_eye")
        gcs_verbal = validated_data.get("gcs_verbal")
        gcs_motor = validated_data.get("gcs_motor")
        gcs_total = validated_data.get("gcs_total")
        if gcs_eye is not None and gcs_verbal is not None and gcs_motor is not None:
            computed_gcs = gcs_eye + gcs_verbal + gcs_motor
            if gcs_total is not None and gcs_total != computed_gcs:
                raise ValidationError(
                    {"gcs_total": [f"gcs_total must equal eye+verbal+motor ({computed_gcs})."]}
                )
            gcs_total = computed_gcs

        sbp = validated_data.get("systolic_bp_mmhg")
        dbp = validated_data.get("diastolic_bp_mmhg")
        map_val = validated_data.get("mean_arterial_pressure")
        if map_val is None and sbp is not None and dbp is not None:
            map_val = (sbp + 2 * dbp) // 3

        nursing_assessment = None
        has_vitals = any(
            validated_data.get(k) is not None
            for k in (
                "temperature_c",
                "heart_rate_bpm",
                "respiratory_rate",
                "systolic_bp_mmhg",
                "diastolic_bp_mmhg",
                "spo2_percent",
                "pain_score",
            )
        )

        entry_num, _, _ = allocate_sequence_number(
            "ICU_FLOWSHEET", default_prefix="ICUF", default_padding=6
        )
        entry = IcuFlowsheetEntry(
            entry_number=entry_num,
            icu_stay=stay,
            admission=stay.admission,
            patient=stay.patient,
            encounter=stay.encounter,
            bed=stay.current_bed,
            recorded_at=rec_at,
            shift_label=(validated_data.get("shift_label") or "").strip(),
            temperature_c=validated_data.get("temperature_c"),
            heart_rate_bpm=validated_data.get("heart_rate_bpm"),
            respiratory_rate=validated_data.get("respiratory_rate"),
            systolic_bp_mmhg=sbp,
            diastolic_bp_mmhg=dbp,
            mean_arterial_pressure=map_val,
            spo2_percent=validated_data.get("spo2_percent"),
            cvp_cmh2o=validated_data.get("cvp_cmh2o"),
            gcs_eye=gcs_eye,
            gcs_verbal=gcs_verbal,
            gcs_motor=gcs_motor,
            gcs_total=gcs_total,
            rass_score=validated_data.get("rass_score"),
            pain_score=validated_data.get("pain_score"),
            pupil_reactivity=(validated_data.get("pupil_reactivity") or "").strip(),
            oxygen_delivery_mode=validated_data.get("oxygen_delivery_mode", "room_air"),
            fio2_percent=validated_data.get("fio2_percent"),
            peep_cmh2o=validated_data.get("peep_cmh2o"),
            tidal_volume_ml=validated_data.get("tidal_volume_ml"),
            ventilator_mode=(validated_data.get("ventilator_mode") or "").strip(),
            hourly_urine_output_ml=validated_data.get("hourly_urine_output_ml"),
            blood_glucose_mg_dl=validated_data.get("blood_glucose_mg_dl"),
            lactate_mmol_l=validated_data.get("lactate_mmol_l"),
            vasopressor_support_summary=(
                validated_data.get("vasopressor_support_summary") or ""
            ).strip(),
            nursing_observations=(validated_data.get("nursing_observations") or "").strip(),
            clinical_alert_raised=bool(validated_data.get("clinical_alert_raised", False)),
            recorded_by=ctx.user,
        )

        breaches = _evaluate_configured_icu_thresholds(entry, now)
        alert_raised = entry.clinical_alert_raised or bool(breaches)
        escalation_summary = (
            "; ".join(b["description"] for b in breaches)
            if breaches
            else ("ICU clinical alert raised" if alert_raised else "")
        )

        if validated_data.get("sync_to_nursing", True) and has_vitals:
            nur_num, _, _ = allocate_sequence_number(
                "NURSING_ASSESSMENT", default_prefix="NUR", default_padding=6
            )
            nursing_assessment = NursingAssessment.objects.create(
                assessment_number=nur_num,
                encounter=stay.encounter,
                admission=stay.admission,
                care_context=CareSetting.ICU,
                patient=stay.patient,
                department=stay.department,
                assigned_doctor=stay.attending_intensivist,
                recorded_by=ctx.user,
                completed_by=ctx.user,
                assessment_type=AssessmentType.ICU_MONITORING,
                status=NursingAssessmentStatus.COMPLETED,
                temperature_c=validated_data.get("temperature_c"),
                pulse_bpm=validated_data.get("heart_rate_bpm"),
                respiratory_rate=validated_data.get("respiratory_rate"),
                systolic_bp_mmhg=sbp,
                diastolic_bp_mmhg=dbp,
                spo2_percent=validated_data.get("spo2_percent"),
                pain_score=validated_data.get("pain_score"),
                observations=(validated_data.get("nursing_observations") or "").strip(),
                escalation_flag=alert_raised,
                escalation_note=escalation_summary,
                recorded_at=rec_at,
                completed_at=now,
            )

        entry.nursing_assessment = nursing_assessment
        entry.clinical_alert_raised = alert_raised
        entry.save()

        if alert_raised:
            esc_num, _, _ = allocate_sequence_number(
                "ICU_ESCALATION", default_prefix="ICUE", default_padding=6
            )
            esc_reason = (
                f"Configured threshold breach ({entry.entry_number}): "
                + "; ".join(f"{b['rule']}={b['observed']} (limit {b['threshold']})" for b in breaches)
                if breaches
                else f"ICU bedside alert raised during flowsheet {entry.entry_number}: "
                + (entry.nursing_observations or "Clinician review requested")
            )
            esc = IcuEscalationEvent.objects.create(
                escalation_number=esc_num,
                icu_stay=stay,
                admission=stay.admission,
                patient=stay.patient,
                flowsheet_entry=entry,
                trigger_source=(
                    IcuEscalationTriggerSource.CONFIGURED_THRESHOLD
                    if breaches
                    else IcuEscalationTriggerSource.NURSING_ALERT
                ),
                severity=IcuEscalationSeverity.CRITICAL if breaches else IcuEscalationSeverity.URGENT,
                status=IcuEscalationStatus.OPEN,
                reason=esc_reason,
                triggered_rules=breaches,
                policy_config_key="icu.escalation_policy" if breaches else "",
                raised_by=ctx.user,
                raised_at=now,
            )
            _try_notify_icu_event(
                workspace_slug="icu",
                event_type="icu.escalation_raised",
                event_key=f"icu-esc-{esc.id}",
                title=f"ICU Escalation {esc.escalation_number} ({stay.stay_number})",
                message=esc.reason[:380],
                resource_type="icu_escalation",
                resource_id=esc.id,
                department_id=stay.department_id,
                correlation_id=corr_id,
                created_by=ctx.user,
                priority=NotificationPriority.URGENT,
            )
            transaction.on_commit(
                lambda e_id=esc.id, e_st=esc.status, d_id=stay.department_id: (
                    _safe_emit_icu_realtime(
                        workspace_slug="icu",
                        event_type="icu.escalation.updated",
                        resource_type="icu_escalation",
                        resource_id=e_id,
                        version=1,
                        status_value=e_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="icu.flowsheet_recorded",
            module_code="FR-ICU",
            resource_type="IcuFlowsheetEntry",
            resource_id=entry.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "entry_number": entry.entry_number,
                "icu_stay_id": str(stay.id),
                "clinical_alert_raised": entry.clinical_alert_raised,
            },
        )
        transaction.on_commit(
            lambda f_id=entry.id, f_al=entry.clinical_alert_raised, d_id=stay.department_id: (
                _safe_emit_icu_realtime(
                    workspace_slug="icu",
                    event_type="icu.flowsheet.recorded",
                    resource_type="icu_flowsheet",
                    resource_id=f_id,
                    version=1,
                    status_value="alert_raised" if f_al else "recorded",
                    department_id=d_id,
                    correlation_id=corr_id,
                    occurred_at=now,
                )
            )
        )
        return IcuFlowsheetEntrySerializer(entry).data


def record_icu_device_reading(
    request, stay_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import IcuDeviceMonitoringRecordSerializer

    ctx, preview = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "device_reading", PermissionAction.CREATE)],
    )
    if ctx.role_code not in ("R-01", "R-03", "R-04"):
        raise PermissionDenied("Only clinical ICU staff may record bedside device readings.")

    now = timezone.now()
    entry_mode = validated_data.get("entry_mode", IcuDeviceEntryMode.MANUAL_APPROVED_FIELDS)
    vendor = (validated_data.get("device_vendor") or "").strip()
    config_key_used = ""

    if entry_mode == IcuDeviceEntryMode.AUTOMATED_VENDOR_FEED:
        cfg = (
            SystemConfiguration.objects.filter(
                config_key="icu.device_integration_policy",
                effective_from__lte=now,
            )
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=now))
            .first()
        )
        approved = False
        if cfg and isinstance(cfg.config_value, dict):
            approved_vendors = [
                str(v).strip().lower() for v in cfg.config_value.get("approved_vendors", [])
            ]
            if (
                cfg.config_value.get("vendor_spec_approved") is True
                and vendor
                and vendor.lower() in approved_vendors
            ):
                approved = True
                config_key_used = cfg.config_key
        if not approved:
            raise NextCareApiError(
                code="DEVICE_VENDOR_SPEC_NOT_APPROVED",
                message="Automated vendor device feeds require approved vendor specification in SystemConfiguration 'icu.device_integration_policy'. Use 'manual_approved_fields' instead.",
                status_code=409,
            )

    with transaction.atomic():
        stay = (
            IcuStay.objects.select_for_update(of=("self",))
            .filter(id=preview.id, hospital=ctx.hospital)
            .first()
        )
        if stay.status in TERMINAL_ICU_STAY_STATUSES:
            raise NextCareApiError(
                code="ICU_STAY_NOT_ACTIVE",
                message=f"Cannot record device reading for {stay.status} ICU stay.",
                status_code=409,
            )
        flow_entry = None
        if validated_data.get("flowsheet_entry_id"):
            flow_entry = IcuFlowsheetEntry.objects.filter(
                id=validated_data["flowsheet_entry_id"], icu_stay=stay
            ).first()
            if flow_entry is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Linked flowsheet entry was not found for this ICU stay.",
                    status_code=404,
                )

        dev_num, _, _ = allocate_sequence_number(
            "ICU_DEVICE_READING", default_prefix="ICUD", default_padding=6
        )
        rec = IcuDeviceMonitoringRecord.objects.create(
            reading_number=dev_num,
            icu_stay=stay,
            flowsheet_entry=flow_entry,
            device_type=validated_data.get("device_type", IcuDeviceType.VENTILATOR),
            device_identifier=validated_data["device_identifier"].strip(),
            device_vendor=vendor,
            entry_mode=entry_mode,
            vendor_spec_config_key=config_key_used,
            recorded_at=validated_data.get("recorded_at") or now,
            ventilator_mode=(validated_data.get("ventilator_mode") or "").strip(),
            fio2_percent=validated_data.get("fio2_percent"),
            peep_cmh2o=validated_data.get("peep_cmh2o"),
            tidal_volume_ml=validated_data.get("tidal_volume_ml"),
            respiratory_rate_set=validated_data.get("respiratory_rate_set"),
            minute_ventilation_l_min=validated_data.get("minute_ventilation_l_min"),
            peak_airway_pressure_cmh2o=validated_data.get("peak_airway_pressure_cmh2o"),
            parameters=validated_data.get("parameters") or {},
            alarm_state=(validated_data.get("alarm_state") or "").strip(),
            notes=(validated_data.get("notes") or "").strip(),
            recorded_by=ctx.user,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="icu.device_reading_recorded",
            module_code="FR-ICU",
            resource_type="IcuDeviceMonitoringRecord",
            resource_id=rec.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "reading_number": rec.reading_number,
                "device_type": rec.device_type,
                "entry_mode": rec.entry_mode,
            },
        )
        return IcuDeviceMonitoringRecordSerializer(rec).data


def create_icu_clinical_note(
    request, stay_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import IcuClinicalNoteSerializer

    ctx, preview = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "note", PermissionAction.CREATE)],
    )
    if ctx.role_code not in ("R-01", "R-03", "R-04"):
        raise PermissionDenied("Only authorized ICU clinicians may document ICU clinical notes.")

    summary = validated_data["clinical_summary"].strip()
    assessment = validated_data["assessment"].strip()
    if not summary or not assessment:
        raise ValidationError({"assessment": ["clinical_summary and assessment are required."]})

    now = timezone.now()
    rec_at = validated_data.get("recorded_at") or now
    with transaction.atomic():
        stay = (
            IcuStay.objects.select_for_update(of=("self",))
            .select_related("admission", "patient", "encounter")
            .filter(id=preview.id, hospital=ctx.hospital)
            .first()
        )
        if stay.status in TERMINAL_ICU_STAY_STATUSES:
            raise NextCareApiError(
                code="ICU_STAY_NOT_ACTIVE",
                message=f"Cannot add ICU clinical note to {stay.status} stay.",
                status_code=409,
            )

        ipd_note_num, _, _ = allocate_sequence_number(
            "IPD_PROGRESS_NOTE", default_prefix="IPDN", default_padding=6
        )
        emr_note = None
        if django_apps.is_installed("apps.emr"):
            from apps.emr.models import (
                ClinicalNote,
                ClinicalNoteVersion,
                NoteStatus,
                NoteType,
                NoteVersionApprovalStatus,
            )

            emr_note = ClinicalNote.objects.create(
                encounter=stay.encounter,
                patient=stay.patient,
                note_type=NoteType.PROGRESS,
                note_status=NoteStatus.FINAL,
                current_version=1,
                created_by=ctx.user,
                finalized_by=ctx.user,
                finalized_at=now,
            )
            ClinicalNoteVersion.objects.create(
                clinical_note=emr_note,
                version_number=1,
                content={
                    "source": "FR-ICU",
                    "icu_stay_number": stay.stay_number,
                    "note_type": validated_data.get("note_type", IcuNoteType.ICU_ROUNDS),
                    "clinical_summary": summary,
                    "assessment": assessment,
                    "care_plan_notes": (validated_data.get("care_plan_notes") or "").strip(),
                    "handoff_instructions": (validated_data.get("handoff_instructions") or "").strip(),
                },
                author=ctx.user,
                recorded_at=rec_at,
                approval_status=NoteVersionApprovalStatus.FINAL,
            )

        ipd_note = AdmissionProgressNote.objects.create(
            note_number=ipd_note_num,
            admission=stay.admission,
            patient=stay.patient,
            encounter=stay.encounter,
            note_type=IpdProgressNoteType.ICU_NOTE,
            recorded_at=rec_at,
            subjective=summary,
            objective=(validated_data.get("handoff_instructions") or "").strip(),
            assessment=assessment,
            plan=(validated_data.get("care_plan_notes") or "").strip(),
            author=ctx.user,
            author_role_code=ctx.role_code,
            emr_clinical_note=emr_note,
            is_finalized=True,
        )

        icu_note_num, _, _ = allocate_sequence_number(
            "ICU_NOTE", default_prefix="ICUN", default_padding=6
        )
        icu_note = IcuClinicalNote.objects.create(
            note_number=icu_note_num,
            icu_stay=stay,
            admission=stay.admission,
            patient=stay.patient,
            encounter=stay.encounter,
            note_type=validated_data.get("note_type", IcuNoteType.ICU_ROUNDS),
            recorded_at=rec_at,
            clinical_summary=summary,
            assessment=assessment,
            care_plan_notes=(validated_data.get("care_plan_notes") or "").strip(),
            handoff_instructions=(validated_data.get("handoff_instructions") or "").strip(),
            ipd_progress_note=ipd_note,
            emr_clinical_note=emr_note,
            author=ctx.user,
            author_role_code=ctx.role_code,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="icu.note_created",
            module_code="FR-ICU",
            resource_type="IcuClinicalNote",
            resource_id=icu_note.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "note_number": icu_note.note_number,
                "ipd_progress_note_id": str(ipd_note.id),
                "emr_clinical_note_id": str(emr_note.id) if emr_note else None,
            },
        )
        return IcuClinicalNoteSerializer(icu_note).data


def raise_icu_escalation(
    request, stay_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import IcuEscalationEventSerializer

    ctx, preview = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "escalation", PermissionAction.CREATE)],
    )
    if ctx.role_code not in ("R-01", "R-03", "R-04"):
        raise PermissionDenied("Only authorized ICU clinicians or nurses may raise escalations.")

    reason = validated_data["reason"].strip()
    if not reason:
        raise ValidationError({"reason": ["Escalation reason is required."]})

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        stay = (
            IcuStay.objects.select_for_update(of=("self",))
            .filter(id=preview.id, hospital=ctx.hospital)
            .first()
        )
        if stay.status in TERMINAL_ICU_STAY_STATUSES:
            raise NextCareApiError(
                code="ICU_STAY_NOT_ACTIVE",
                message=f"Cannot raise escalation for {stay.status} ICU stay.",
                status_code=409,
            )
        flow_entry = None
        if validated_data.get("flowsheet_entry_id"):
            flow_entry = IcuFlowsheetEntry.objects.filter(
                id=validated_data["flowsheet_entry_id"], icu_stay=stay
            ).first()
            if flow_entry is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Linked flowsheet entry was not found.",
                    status_code=404,
                )
        esc_num, _, _ = allocate_sequence_number(
            "ICU_ESCALATION", default_prefix="ICUE", default_padding=6
        )
        esc = IcuEscalationEvent.objects.create(
            escalation_number=esc_num,
            icu_stay=stay,
            admission=stay.admission,
            patient=stay.patient,
            flowsheet_entry=flow_entry,
            trigger_source=IcuEscalationTriggerSource.MANUAL_CLINICIAN,
            severity=validated_data.get("severity", IcuEscalationSeverity.URGENT),
            status=IcuEscalationStatus.OPEN,
            reason=reason,
            raised_by=ctx.user,
            raised_at=now,
        )
        _emit_icu_outbox(
            event_type="icu.escalation_changed.v1",
            aggregate_type="IcuEscalationEvent",
            aggregate_id=esc.id,
            payload={
                "event_id": str(uuid.uuid4()),
                "event_action": "raised",
                "escalation_id": str(esc.id),
                "icu_stay_id": str(stay.id),
                "severity": esc.severity,
                "status": esc.status,
                "occurred_at": now.isoformat(),
            },
            correlation_id=corr_id,
            occurred_at=now,
        )
        _try_notify_icu_event(
            workspace_slug="icu",
            event_type="icu.escalation_raised",
            event_key=f"icu-esc-{esc.id}",
            title=f"ICU Escalation {esc.escalation_number} ({esc.severity})",
            message=reason[:380],
            resource_type="icu_escalation",
            resource_id=esc.id,
            department_id=stay.department_id,
            correlation_id=corr_id,
            created_by=ctx.user,
            priority=NotificationPriority.URGENT,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="icu.escalation_created",
            module_code="FR-ICU",
            resource_type="IcuEscalationEvent",
            resource_id=esc.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"severity": esc.severity, "status": esc.status},
        )
        transaction.on_commit(
            lambda e_id=esc.id, e_st=esc.status, d_id=stay.department_id: (
                _safe_emit_icu_realtime(
                    workspace_slug="icu",
                    event_type="icu.escalation.updated",
                    resource_type="icu_escalation",
                    resource_id=e_id,
                    version=1,
                    status_value=e_st,
                    department_id=d_id,
                    correlation_id=corr_id,
                    occurred_at=now,
                )
            )
        )
        return IcuEscalationEventSerializer(esc).data


def decide_icu_escalation(
    request,
    escalation_id_raw: str,
    *,
    action: str,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    from .serializers import IcuEscalationEventSerializer

    esc_id = _parse_uuid_or_404(escalation_id_raw, "IcuEscalationEvent")
    preview = (
        IcuEscalationEvent.objects.select_related("icu_stay")
        .filter(id=esc_id)
        .first()
    )
    if preview is None:
        resolve_icu_actor_context(
            request,
            required_permissions=[("FR-ICU", "escalation", PermissionAction.APPROVE)],
            audit_resource_type="IcuEscalationEvent",
            audit_resource_id=esc_id,
        )
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="ICU escalation was not found.", status_code=404
        )
    ctx = resolve_icu_actor_context(
        request,
        required_permissions=[("FR-ICU", "escalation", PermissionAction.APPROVE)],
        target_department_id=preview.icu_stay.department_id,
        audit_resource_type="IcuEscalationEvent",
        audit_resource_id=esc_id,
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied(
            "Only authorized doctors/intensivists (R-03) or administration (R-01) may acknowledge or resolve ICU escalations."
        )

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        esc = (
            IcuEscalationEvent.objects.select_for_update(of=("self",))
            .select_related("icu_stay")
            .filter(id=esc_id, icu_stay__hospital=ctx.hospital)
            .first()
        )
        if action == "acknowledge":
            if esc.status != IcuEscalationStatus.OPEN:
                raise NextCareApiError(
                    code="INVALID_ESCALATION_STATE",
                    message=f"Escalation {esc.escalation_number} is already '{esc.status}'.",
                    status_code=409,
                )
            esc.status = IcuEscalationStatus.ACKNOWLEDGED
            esc.acknowledged_by = ctx.user
            esc.acknowledged_at = now
            esc.acknowledgement_note = (validated_data.get("acknowledgement_note") or "").strip()
            audit_action = "icu.escalation_acknowledged"
        elif action == "resolve":
            if esc.status == IcuEscalationStatus.RESOLVED:
                raise NextCareApiError(
                    code="INVALID_ESCALATION_STATE",
                    message=f"Escalation {esc.escalation_number} is already resolved.",
                    status_code=409,
                )
            note = validated_data["resolution_note"].strip()
            if not note:
                raise ValidationError({"resolution_note": ["resolution_note is required."]})
            if esc.acknowledged_by is None:
                esc.acknowledged_by = ctx.user
                esc.acknowledged_at = now
            esc.status = IcuEscalationStatus.RESOLVED
            esc.resolved_by = ctx.user
            esc.resolved_at = now
            esc.resolution_note = note
            audit_action = "icu.escalation_resolved"
        else:
            raise ValidationError({"action": ["Unsupported escalation action."]})

        esc.save()
        _emit_icu_outbox(
            event_type="icu.escalation_changed.v1",
            aggregate_type="IcuEscalationEvent",
            aggregate_id=esc.id,
            payload={
                "event_id": str(uuid.uuid4()),
                "event_action": action,
                "escalation_id": str(esc.id),
                "icu_stay_id": str(esc.icu_stay_id),
                "severity": esc.severity,
                "status": esc.status,
                "occurred_at": now.isoformat(),
            },
            correlation_id=corr_id,
            occurred_at=now,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action=audit_action,
            module_code="FR-ICU",
            resource_type="IcuEscalationEvent",
            resource_id=esc.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"status": esc.status},
        )
        transaction.on_commit(
            lambda e_id=esc.id, e_st=esc.status, d_id=esc.icu_stay.department_id: (
                _safe_emit_icu_realtime(
                    workspace_slug="icu",
                    event_type="icu.escalation.updated",
                    resource_type="icu_escalation",
                    resource_id=e_id,
                    version=2 if action == "acknowledge" else 3,
                    status_value=e_st,
                    department_id=d_id,
                    correlation_id=corr_id,
                    occurred_at=now,
                )
            )
        )
        return IcuEscalationEventSerializer(esc).data


def transfer_icu_stay(
    request,
    stay_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    from .serializers import IcuStayDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    ctx, preview = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "stay", PermissionAction.TRANSFER)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors (R-03) or administration (R-01) may transfer ICU patients.")

    transfer_mode = validated_data["transfer_mode"]
    to_bed_id = validated_data["to_bed_id"]
    reason = validated_data["reason"].strip()
    if not reason:
        raise ValidationError({"reason": ["Transfer reason is required."]})

    lease = acquire_idempotency_lease(
        scope=f"FR-ICU:transfer:{preview.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "stay_id": str(preview.id),
                "transfer_mode": transfer_mode,
                "to_bed_id": str(to_bed_id),
                "reason": reason,
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            stay = (
                IcuStay.objects.select_for_update(of=("self",))
                .select_related("admission", "patient", "encounter", "department", "current_bed")
                .filter(id=preview.id, hospital=ctx.hospital)
                .first()
            )
            if stay.status in TERMINAL_ICU_STAY_STATUSES:
                raise NextCareApiError(
                    code="ICU_STAY_NOT_ACTIVE",
                    message=f"ICU stay {stay.stay_number} is '{stay.status}' and cannot be transferred.",
                    status_code=409,
                )
            adm = Admission.objects.select_for_update(of=("self",)).get(id=stay.admission_id)
            require_specialty_bed_match(adm, stay)
            to_bed = (
                Bed.objects.select_related("ward", "ward__department", "room")
                .filter(id=to_bed_id, hospital=ctx.hospital)
                .first()
            )
            if to_bed is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND", message="Destination bed was not found.", status_code=404
                )

            if transfer_mode == "icu_bed_transfer":
                _validate_icu_bed(to_bed)
                if not ctx.is_hospital_scoped and ctx.department_id != to_bed.ward.department_id:
                    raise PermissionDenied("Cannot transfer to an ICU bed in another department.")
                if stay.current_bed_id is None:
                    new_bed, new_alloc = allocate_bed_for_admission(
                        hospital_id=ctx.hospital.id,
                        bed_id=to_bed.id,
                        patient=stay.patient,
                        admission_id=adm.id,
                        encounter=stay.encounter,
                        actor_user=ctx.user,
                        isolation_precaution=bool(
                            validated_data.get("isolation_precaution")
                            if validated_data.get("isolation_precaution") is not None
                            else stay.isolation_required
                        ),
                        notes=reason,
                        correlation_id=corr_id,
                    )
                else:
                    _fb, new_bed, new_alloc = transfer_bed_for_admission(
                        hospital_id=ctx.hospital.id,
                        from_bed_id=stay.current_bed_id,
                        to_bed_id=to_bed.id,
                        admission_id=adm.id,
                        patient=stay.patient,
                        actor_user=ctx.user,
                        reason=reason,
                        isolation_precaution=validated_data.get("isolation_precaution"),
                        notes=validated_data.get("handoff_summary", ""),
                        correlation_id=corr_id,
                    )
                sync_admission_bed_from_icu_contract(
                    request=request,
                    admission=adm,
                    new_bed=new_bed,
                    new_allocation=new_alloc,
                    event_action="bed_transferred",
                    reason=f"Within-ICU bed transfer: {reason}",
                    actor_user=ctx.user,
                    actor_role_code=ctx.role_code,
                    correlation_id=corr_id,
                )
                stay.current_bed = new_bed
                stay.active_bed_allocation = new_alloc
                stay.department = new_bed.ward.department
                stay.bed_exception_approved = False
                stay.bed_exception_reason = ""
                if validated_data.get("isolation_precaution") is not None:
                    stay.isolation_required = bool(validated_data["isolation_precaution"])
                audit_action = "icu.bed_transferred"
                event_action = "icu_bed_transferred"
            else:
                if to_bed.ward.ward_type not in STEP_DOWN_WARD_TYPES:
                    raise NextCareApiError(
                        code="INVALID_STEP_DOWN_WARD",
                        message=f"Destination bed {to_bed.bed_code} (ward type '{to_bed.ward.ward_type}') is not an inpatient step-down ward.",
                        status_code=409,
                    )
                if stay.current_bed_id is None:
                    new_bed, new_alloc = allocate_bed_for_admission(
                        hospital_id=ctx.hospital.id,
                        bed_id=to_bed.id,
                        patient=stay.patient,
                        admission_id=adm.id,
                        encounter=stay.encounter,
                        actor_user=ctx.user,
                        isolation_precaution=bool(
                            validated_data.get("isolation_precaution")
                            if validated_data.get("isolation_precaution") is not None
                            else stay.isolation_required
                        ),
                        notes=f"ICU step-down to {to_bed.bed_code}: {reason}",
                        correlation_id=corr_id,
                    )
                else:
                    _fb, new_bed, new_alloc = transfer_bed_for_admission(
                        hospital_id=ctx.hospital.id,
                        from_bed_id=stay.current_bed_id,
                        to_bed_id=to_bed.id,
                        admission_id=adm.id,
                        patient=stay.patient,
                        actor_user=ctx.user,
                        reason=f"ICU Step-Down to {to_bed.bed_code}: {reason}",
                        isolation_precaution=validated_data.get("isolation_precaution"),
                        notes=validated_data.get("handoff_summary", ""),
                        correlation_id=corr_id,
                    )
                sync_admission_bed_from_icu_contract(
                    request=request,
                    admission=adm,
                    new_bed=new_bed,
                    new_allocation=new_alloc,
                    event_action="step_down_from_icu",
                    reason=f"ICU step-down to {new_bed.ward.name}: {reason}",
                    actor_user=ctx.user,
                    actor_role_code=ctx.role_code,
                    correlation_id=corr_id,
                )
                handoff_text = (validated_data.get("handoff_summary") or "").strip() or reason
                ipd_note_num, _, _ = allocate_sequence_number(
                    "IPD_PROGRESS_NOTE", default_prefix="IPDN", default_padding=6
                )
                emr_note = None
                if django_apps.is_installed("apps.emr"):
                    from apps.emr.models import (
                        ClinicalNote,
                        ClinicalNoteVersion,
                        NoteStatus,
                        NoteType,
                        NoteVersionApprovalStatus,
                    )

                    emr_note = ClinicalNote.objects.create(
                        encounter=stay.encounter,
                        patient=stay.patient,
                        note_type=NoteType.PROGRESS,
                        note_status=NoteStatus.FINAL,
                        current_version=1,
                        created_by=ctx.user,
                        finalized_by=ctx.user,
                        finalized_at=now,
                    )
                    ClinicalNoteVersion.objects.create(
                        clinical_note=emr_note,
                        version_number=1,
                        content={
                            "source": "FR-ICU",
                            "icu_stay_number": stay.stay_number,
                            "note_type": IcuNoteType.TRANSFER_HANDOFF,
                            "step_down_ward": new_bed.ward.name,
                            "step_down_bed": new_bed.bed_code,
                            "handoff_summary": handoff_text,
                        },
                        author=ctx.user,
                        recorded_at=now,
                        approval_status=NoteVersionApprovalStatus.FINAL,
                    )
                ipd_note = AdmissionProgressNote.objects.create(
                    note_number=ipd_note_num,
                    admission=adm,
                    patient=stay.patient,
                    encounter=stay.encounter,
                    note_type=IpdProgressNoteType.ICU_NOTE,
                    recorded_at=now,
                    subjective=f"ICU Step-Down Transfer to {new_bed.bed_code}",
                    assessment=reason,
                    plan=handoff_text,
                    author=ctx.user,
                    author_role_code=ctx.role_code,
                    emr_clinical_note=emr_note,
                    is_finalized=True,
                )
                icu_note_num, _, _ = allocate_sequence_number(
                    "ICU_NOTE", default_prefix="ICUN", default_padding=6
                )
                IcuClinicalNote.objects.create(
                    note_number=icu_note_num,
                    icu_stay=stay,
                    admission=adm,
                    patient=stay.patient,
                    encounter=stay.encounter,
                    note_type=IcuNoteType.TRANSFER_HANDOFF,
                    recorded_at=now,
                    clinical_summary=f"Step-down transfer to {new_bed.ward.name} / {new_bed.bed_code}",
                    assessment=reason,
                    handoff_instructions=handoff_text,
                    ipd_progress_note=ipd_note,
                    emr_clinical_note=emr_note,
                    author=ctx.user,
                    author_role_code=ctx.role_code,
                )
                stay.status = IcuStayStatus.TRANSFERRED_TO_WARD
                stay.current_bed = None
                stay.active_bed_allocation = None
                stay.step_down_bed = new_bed
                stay.discharged_at = now
                stay.discharged_by = ctx.user
                stay.outcome_notes = handoff_text
                audit_action = "icu.step_down_transferred"
                event_action = "step_down_transferred"

            stay.version += 1
            stay.updated_by = ctx.user
            stay.save()

            _emit_icu_outbox(
                event_type="icu.stay_changed.v1",
                aggregate_type="IcuStay",
                aggregate_id=stay.id,
                payload={
                    "event_id": str(uuid.uuid4()),
                    "event_action": event_action,
                    "icu_stay_id": str(stay.id),
                    "stay_number": stay.stay_number,
                    "admission_id": str(adm.id),
                    "patient_id": str(stay.patient_id),
                    "department_id": str(stay.department_id),
                    "bed_id": str(new_bed.id),
                    "status": stay.status,
                    "occurred_at": now.isoformat(),
                },
                correlation_id=corr_id,
                occurred_at=now,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action=audit_action,
                module_code="FR-ICU",
                resource_type="IcuStay",
                resource_id=stay.id,
                outcome=AuditOutcome.SUCCESS,
                reason=reason,
                after_snapshot={
                    "status": stay.status,
                    "to_bed_id": str(new_bed.id),
                    "to_bed_code": new_bed.bed_code,
                },
            )
            for ws in ("icu", "ipd", "nursing"):
                _try_notify_icu_event(
                    workspace_slug=ws,
                    event_type="icu.stay_transferred",
                    event_key=f"icu-trf-{stay.id}-v{stay.version}-{ws}",
                    title=f"ICU Transfer ({stay.stay_number})",
                    message=f"{event_action}: patient moved to {new_bed.bed_code} ({new_bed.ward.name}).",
                    resource_type="icu_stay",
                    resource_id=stay.id,
                    department_id=stay.department_id,
                    correlation_id=corr_id,
                    created_by=ctx.user,
                )
            transaction.on_commit(
                lambda s_id=stay.id, s_ver=stay.version, s_st=stay.status, d_id=stay.department_id: (
                    _safe_emit_icu_realtime(
                        workspace_slug="icu",
                        event_type="icu.stay.updated",
                        resource_type="icu_stay",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _stay_prefetched_qs(ctx.hospital.id).get(id=stay.id)
            body = IcuStayDetailSerializer(loaded).data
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


def discharge_icu_stay(
    request,
    stay_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    from .serializers import IcuStayDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    ctx, preview = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "stay", PermissionAction.RELEASE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors (R-03) or administration (R-01) may discharge from ICU.")

    lease = acquire_idempotency_lease(
        scope=f"FR-ICU:discharge:{preview.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "stay_id": str(preview.id),
                "outcome_status": validated_data["outcome_status"],
                "discharge_type": validated_data["discharge_type"],
                "final_diagnosis": validated_data["final_diagnosis"].strip(),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            stay = (
                IcuStay.objects.select_for_update(of=("self",))
                .select_related("admission", "patient", "encounter", "department")
                .filter(id=preview.id, hospital=ctx.hospital)
                .first()
            )
            if stay.status in TERMINAL_ICU_STAY_STATUSES:
                raise NextCareApiError(
                    code="ICU_STAY_NOT_ACTIVE",
                    message=f"ICU stay {stay.stay_number} is already '{stay.status}'.",
                    status_code=409,
                )
            adm = (
                Admission.objects.select_for_update(of=("self",))
                .select_related("patient", "encounter", "department")
                .get(id=stay.admission_id)
            )
            require_specialty_bed_match(adm, stay)
            complete_ipd_discharge_from_icu_contract(
                request=request,
                admission=adm,
                discharge_type=validated_data["discharge_type"],
                final_diagnosis=validated_data["final_diagnosis"].strip(),
                hospital_course=validated_data["hospital_course"].strip(),
                procedures_performed=(validated_data.get("procedures_performed") or "").strip(),
                discharge_medications_note=(
                    validated_data.get("discharge_medications_note") or ""
                ).strip(),
                follow_up_instructions=(validated_data.get("follow_up_instructions") or "").strip(),
                follow_up_date=validated_data.get("follow_up_date"),
                condition_at_discharge=(
                    validated_data.get("condition_at_discharge") or "Discharged from ICU"
                ).strip(),
                discharge_notes=(validated_data.get("outcome_notes") or "").strip(),
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                correlation_id=corr_id,
            )

            stay.status = validated_data["outcome_status"]
            stay.discharged_at = now
            stay.discharged_by = ctx.user
            stay.outcome_notes = (validated_data.get("outcome_notes") or "").strip()
            stay.current_bed = None
            stay.active_bed_allocation = None
            stay.version += 1
            stay.updated_by = ctx.user
            stay.save()

            _emit_icu_outbox(
                event_type="icu.stay_changed.v1",
                aggregate_type="IcuStay",
                aggregate_id=stay.id,
                payload={
                    "event_id": str(uuid.uuid4()),
                    "event_action": "discharged",
                    "icu_stay_id": str(stay.id),
                    "stay_number": stay.stay_number,
                    "admission_id": str(adm.id),
                    "patient_id": str(stay.patient_id),
                    "department_id": str(stay.department_id),
                    "status": stay.status,
                    "occurred_at": now.isoformat(),
                },
                correlation_id=corr_id,
                occurred_at=now,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="icu.discharged",
                module_code="FR-ICU",
                resource_type="IcuStay",
                resource_id=stay.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "stay_number": stay.stay_number,
                    "status": stay.status,
                    "admission_id": str(adm.id),
                },
            )
            transaction.on_commit(
                lambda s_id=stay.id, s_ver=stay.version, s_st=stay.status, d_id=stay.department_id: (
                    _safe_emit_icu_realtime(
                        workspace_slug="icu",
                        event_type="icu.stay.updated",
                        resource_type="icu_stay",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _stay_prefetched_qs(ctx.hospital.id).get(id=stay.id)
            body = IcuStayDetailSerializer(loaded).data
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


def get_icu_stay_nursing_summary(request, stay_id_raw: str) -> dict[str, Any]:
    _ctx, stay = get_authorized_icu_stay(
        request,
        stay_id_raw,
        required_permissions=[("FR-ICU", "stay", PermissionAction.VIEW)],
    )
    nursing = get_admission_nursing_summary(admission_id=stay.admission_id)
    counts = {
        "flowsheet_count": stay.flowsheet_entries.count(),
        "device_reading_count": stay.device_readings.count(),
        "clinical_note_count": stay.clinical_notes.count(),
        "open_escalation_count": stay.escalations.filter(
            status__in=[IcuEscalationStatus.OPEN, IcuEscalationStatus.ACKNOWLEDGED]
        ).count(),
    }
    return {
        "icu_stay_id": str(stay.id),
        "stay_number": stay.stay_number,
        "status": stay.status,
        "acuity_level": stay.acuity_level,
        "nursing_summary": nursing,
        "icu_metrics": counts,
    }


def get_icu_worklist_counts(request) -> dict[str, Any]:
    qs = list_icu_stays_queryset(request)
    agg = qs.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status__in=list(ACTIVE_ICU_STAY_STATUSES))),
        ventilator_dependent=Count(
            "id", filter=Q(status__in=list(ACTIVE_ICU_STAY_STATUSES), ventilator_dependent=True)
        ),
        isolation=Count(
            "id", filter=Q(status__in=list(ACTIVE_ICU_STAY_STATUSES), isolation_required=True)
        ),
    )
    open_escalations = IcuEscalationEvent.objects.filter(
        icu_stay__in=qs,
        status__in=[IcuEscalationStatus.OPEN, IcuEscalationStatus.ACKNOWLEDGED],
    ).count()
    agg["open_escalations"] = open_escalations
    return agg
