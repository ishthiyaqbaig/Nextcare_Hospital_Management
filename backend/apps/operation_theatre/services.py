import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from django.apps import apps as django_apps
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.administration.models import Department, HospitalProfile, ServiceCatalog
from apps.administration.services import allocate_sequence_number, resolve_active_tariff
from apps.appointments.models import DoctorProfile, DoctorSchedule, VisitType
from apps.audit.models import AuditOutcome
from apps.billing.services import validate_charge_requested_payload
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import (
    acquire_idempotency_lease,
    complete_idempotency_lease,
    compute_request_sha256,
    execute_idempotent_operation,
    release_failed_idempotency_lease,
    validate_idempotency_key,
)
from apps.common.realtime import emit_workspace_event, validate_realtime_envelope
from apps.emr.models import (
    AllergyStatus,
    ClinicalNote,
    ClinicalNoteVersion,
    NoteStatus,
    NoteType,
    NoteVersionApprovalStatus,
    PatientAllergy,
)
from apps.iam.models import (
    PermissionAction,
    RolePermission,
    ScopeType,
    User,
    WorkspaceGrant,
)
from apps.iam.services import active_grants_for_user, has_scoped_permission
from apps.integration.models import IntegrationOutbox
from apps.integration.services import schedule_outbox_dispatch
from apps.ipd.contracts import (
    post_external_inpatient_charge,
    validate_admission_for_specialty_handoff,
)
from apps.ipd.models import (
    AdmissionProgressNote,
    InpatientOrder,
    IpdChargeType,
    IpdProgressNoteType,
)
from apps.notifications.models import Notification, NotificationPriority
from apps.opd.models import (
    ConsultationServiceSnapshotStatus,
    Encounter,
    EncounterStatus,
)
from apps.patients.models import ConsentStatus, IdentityStatus, Patient, PatientConsent

from .contracts import (
    consume_ot_inventory_contract,
    validate_cssd_sterile_batch_contract,
)
from .models import (
    ACTIVE_OT_SLOT_STATUSES,
    TERMINAL_OT_STATUSES,
    OtAnaesthesiaRecord,
    OtBillingTrace,
    OtConsumableUsage,
    OtOperativeNote,
    OtPostopRecovery,
    OtPreopAssessment,
    OtRoom,
    OtRoomStatus,
    OtSafetyChecklist,
    OtSterileBatchValidation,
    OtSurgery,
    OtSurgeryStatus,
    OtTeamMember,
    PostopDisposition,
    PreopFitnessStatus,
    SterileBatchValidationStatus,
)

logger = logging.getLogger("nextcare.ot")

HOSPITAL_SCOPED_OT_ROLES = frozenset({"R-01", "R-02", "R-10", "R-15"})
CLINICAL_DECISION_ROLES = frozenset({"R-01", "R-03"})
CLINICAL_STAFF_ROLES = frozenset({"R-01", "R-03", "R-04"})


@dataclass(frozen=True)
class OtActorContext:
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


def resolve_ot_actor_context(
    request,
    *,
    required_permissions: list[tuple[str, str, str]] | None = None,
    target_department_id: uuid.UUID | None = None,
    audit_resource_type: str = "OtSurgery",
    audit_resource_id: uuid.UUID | None = None,
) -> OtActorContext:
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

    is_hospital_scoped = role_code in HOSPITAL_SCOPED_OT_ROLES or RolePermission.objects.filter(
        role_id=grant.user_role.role_id,
        scope_type=ScopeType.HOSPITAL,
        permission__module_code="FR-OT",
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
                module_code="FR-OT",
                resource_type=audit_resource_type,
                resource_id=audit_resource_id,
                outcome=AuditOutcome.DENIED,
                reason="missing_ot_permission_or_scope",
            )
            raise PermissionDenied("Required FR-OT permission or department scope is not granted.")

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
            module_code="FR-OT",
            resource_type=audit_resource_type,
            resource_id=audit_resource_id,
            outcome=AuditOutcome.DENIED,
            reason="department_scope_mismatch",
        )
        raise PermissionDenied("Target OT resource belongs to another department.")

    return OtActorContext(
        user=user,
        grant=grant,
        role_code=role_code,
        hospital=hospital,
        department_id=dept.id if dept else None,
        is_hospital_scoped=is_hospital_scoped,
    )


def _safe_emit_ot_realtime(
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
        emit_workspace_event(f"workspace_{workspace_slug}", envelope)
    except Exception as exc:
        logger.warning("OT realtime dispatch skipped after non-fatal error: %s", exc)


def _try_notify_ot_event(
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
        logger.exception(
            "OT notification recipient resolution failed for event_type=%s",
            event_type,
        )
        return

    for uid in recipient_ids:
        try:
            with transaction.atomic():
                Notification.objects.get_or_create(
                    recipient_user_id=uid,
                    event_key=event_key[:180],
                    defaults={
                        "event_type": event_type,
                        "module_code": "FR-OT",
                        "resource_type": resource_type,
                        "resource_id": resource_id,
                        "workspace_slug": workspace_slug,
                        "department_id": department_id,
                        "title": title[:160],
                        "message": message[:400],
                        "priority": priority,
                        "action_path": "/operation-theatre",
                        "correlation_id": correlation_id,
                        "created_by": created_by,
                    },
                )
        except Exception:
            logger.exception("OT notification write failed for recipient_id=%s", uid)


def _emit_ot_outbox(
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


def list_ot_rooms_queryset(request):
    ctx = resolve_ot_actor_context(
        request,
        required_permissions=[("FR-OT", "room", PermissionAction.VIEW)],
        audit_resource_type="OtRoom",
    )
    qs = OtRoom.objects.select_related("department", "last_cleaned_by").filter(hospital=ctx.hospital)
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)
    status_val = (request.query_params.get("status") or "").strip()
    if status_val:
        qs = qs.filter(status=status_val)
    room_type = (request.query_params.get("room_type") or "").strip()
    if room_type:
        qs = qs.filter(room_type=room_type)
    active_raw = (request.query_params.get("is_active") or "").strip().lower()
    if active_raw in ("true", "false"):
        qs = qs.filter(is_active=(active_raw == "true"))
    return qs.order_by("room_code")


def create_ot_room(request, validated_data: dict[str, Any]) -> dict[str, Any]:
    from .serializers import OtRoomSerializer

    dept_id = validated_data.get("department_id")
    ctx = resolve_ot_actor_context(
        request,
        required_permissions=[("FR-OT", "room", PermissionAction.CONFIGURE)],
        target_department_id=dept_id,
        audit_resource_type="OtRoom",
    )
    if ctx.role_code != "R-01":
        raise PermissionDenied("Only Hospital Administrator (R-01) may configure OT rooms.")

    target_dept_id = dept_id or ctx.department_id
    if target_dept_id is None:
        dept = Department.objects.filter(
            hospital=ctx.hospital, is_active=True, is_clinical=True
        ).order_by("code").first()
    else:
        dept = Department.objects.filter(
            id=target_dept_id, hospital=ctx.hospital, is_active=True, is_clinical=True
        ).first()
    if dept is None:
        raise NextCareApiError(
            code="INVALID_DEPARTMENT",
            message="Target OT department must be active and clinical.",
            status_code=400,
        )

    code = validated_data["room_code"].strip().upper()
    name = validated_data["name"].strip()
    if not code or not name:
        raise ValidationError({"room_code": ["room_code and name are required."]})

    with transaction.atomic():
        if OtRoom.objects.filter(hospital=ctx.hospital, room_code=code).exists():
            raise NextCareApiError(
                code="DUPLICATE_OT_ROOM",
                message=f"OT room '{code}' already exists in this hospital.",
                status_code=409,
            )
        room = OtRoom.objects.create(
            hospital=ctx.hospital,
            department=dept,
            room_code=code,
            name=name,
            room_type=validated_data["room_type"],
            floor_label=(validated_data.get("floor_label") or "").strip(),
            sterile_zone_certified=bool(validated_data.get("sterile_zone_certified", True)),
            status=OtRoomStatus.AVAILABLE,
            created_by=ctx.user,
            updated_by=ctx.user,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.room_created",
            module_code="FR-OT",
            resource_type="OtRoom",
            resource_id=room.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"room_code": room.room_code, "room_type": room.room_type},
        )
        return OtRoomSerializer(room).data


def update_ot_room(request, room_id_raw: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    from .serializers import OtRoomSerializer

    room_id = _parse_uuid_or_404(room_id_raw, "OtRoom")
    preview = OtRoom.objects.only("id", "department_id").filter(id=room_id).first()
    if preview is None:
        resolve_ot_actor_context(
            request,
            required_permissions=[("FR-OT", "room", PermissionAction.CONFIGURE)],
            audit_resource_type="OtRoom",
            audit_resource_id=room_id,
        )
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="OT room was not found.", status_code=404
        )
    ctx = resolve_ot_actor_context(
        request,
        required_permissions=[("FR-OT", "room", PermissionAction.CONFIGURE)],
        target_department_id=preview.department_id,
        audit_resource_type="OtRoom",
        audit_resource_id=room_id,
    )
    if ctx.role_code not in ("R-01", "R-04"):
        raise PermissionDenied("Only Administration or OT Nursing may update OT room status.")
    with transaction.atomic():
        room = OtRoom.objects.select_for_update(of=("self",)).get(id=room_id, hospital=ctx.hospital)
        if ctx.role_code != "R-01" and any(
            k in validated_data for k in ("name", "room_type", "floor_label", "is_active", "sterile_zone_certified")
        ):
            raise PermissionDenied("Only R-01 may change OT room configuration attributes.")
        for field in ("name", "room_type", "floor_label", "sterile_zone_certified", "status", "status_reason", "is_active"):
            if field in validated_data:
                setattr(room, field, validated_data[field])
        if validated_data.get("status") == OtRoomStatus.AVAILABLE:
            room.last_cleaned_at = timezone.now()
            room.last_cleaned_by = ctx.user
        room.version += 1
        room.updated_by = ctx.user
        room.save()
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.room_updated",
            module_code="FR-OT",
            resource_type="OtRoom",
            resource_id=room.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"status": room.status, "is_active": room.is_active},
        )
        return OtRoomSerializer(room).data


def mark_ot_room_cleaned(request, room_id_raw: str) -> dict[str, Any]:
    from .serializers import OtRoomSerializer

    room_id = _parse_uuid_or_404(room_id_raw, "OtRoom")
    preview = OtRoom.objects.only("id", "department_id").filter(id=room_id).first()
    if preview is None:
        resolve_ot_actor_context(
            request,
            required_permissions=[("FR-OT", "room", PermissionAction.UPDATE)],
            audit_resource_type="OtRoom",
            audit_resource_id=room_id,
        )
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="OT room was not found.", status_code=404
        )
    ctx = resolve_ot_actor_context(
        request,
        required_permissions=[("FR-OT", "room", PermissionAction.UPDATE)],
        target_department_id=preview.department_id,
        audit_resource_type="OtRoom",
        audit_resource_id=room_id,
    )
    if ctx.role_code not in ("R-01", "R-04"):
        raise PermissionDenied("Only Administration (R-01) or Nursing (R-04) may certify OT room cleaning.")

    now = timezone.now()
    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    with transaction.atomic():
        room = OtRoom.objects.select_for_update(of=("self",)).get(id=room_id, hospital=ctx.hospital)
        if room.status == OtRoomStatus.IN_USE:
            raise NextCareApiError(
                code="OT_ROOM_IN_USE",
                message=f"OT room {room.room_code} currently has an active procedure in progress.",
                status_code=409,
            )
        room.status = OtRoomStatus.AVAILABLE
        room.status_reason = ""
        room.last_cleaned_at = now
        room.last_cleaned_by = ctx.user
        room.version += 1
        room.updated_by = ctx.user
        room.save()
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.room_cleaned",
            module_code="FR-OT",
            resource_type="OtRoom",
            resource_id=room.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"status": room.status},
        )
        transaction.on_commit(
            lambda r_id=room.id, r_ver=room.version, r_st=room.status, d_id=room.department_id: (
                _safe_emit_ot_realtime(
                    workspace_slug="operation-theatre",
                    event_type="ot.room.updated",
                    resource_type="ot_room",
                    resource_id=r_id,
                    version=r_ver,
                    status_value=r_st,
                    department_id=d_id,
                    correlation_id=corr_id,
                    occurred_at=now,
                )
            )
        )
        return OtRoomSerializer(room).data


def check_ot_availability(request) -> dict[str, Any]:
    ctx = resolve_ot_actor_context(
        request,
        required_permissions=[("FR-OT", "surgery", PermissionAction.VIEW)],
        audit_resource_type="OtRoom",
    )
    from django.utils.dateparse import parse_datetime

    start_raw = request.query_params.get("start_at")
    end_raw = request.query_params.get("end_at")
    if not start_raw or not end_raw:
        raise ValidationError({"start_at": ["start_at and end_at ISO datetimes are required."]})
    start_at = parse_datetime(start_raw)
    end_at = parse_datetime(end_raw)
    if start_at is None or end_at is None or end_at <= start_at:
        raise ValidationError({"end_at": ["Valid start_at and end_at (> start_at) are required."]})

    room_id_raw = request.query_params.get("ot_room_id")
    doctor_id_raw = request.query_params.get("doctor_id")
    room_conflicts = []
    if room_id_raw:
        room_uuid = _parse_uuid_or_404(room_id_raw, "OtRoom")
        room_conflicts = [
            {
                "surgery_id": str(s.id),
                "surgery_number": s.surgery_number,
                "scheduled_start_at": s.scheduled_start_at.isoformat(),
                "scheduled_end_at": s.scheduled_end_at.isoformat(),
                "status": s.status,
            }
            for s in OtSurgery.objects.filter(
                hospital=ctx.hospital,
                ot_room_id=room_uuid,
                status__in=list(ACTIVE_OT_SLOT_STATUSES),
                scheduled_start_at__lt=end_at,
                scheduled_end_at__gt=start_at,
            )
        ]

    surgeon_conflicts = []
    opd_schedules = []
    if doctor_id_raw:
        doc_uuid = _parse_uuid_or_404(doctor_id_raw, "DoctorProfile")
        surgeon_conflicts = [
            {
                "surgery_id": str(s.id),
                "surgery_number": s.surgery_number,
                "ot_room_code": s.ot_room.room_code,
                "scheduled_start_at": s.scheduled_start_at.isoformat(),
                "scheduled_end_at": s.scheduled_end_at.isoformat(),
            }
            for s in OtSurgery.objects.select_related("ot_room").filter(
                hospital=ctx.hospital,
                status__in=list(ACTIVE_OT_SLOT_STATUSES),
                scheduled_start_at__lt=end_at,
                scheduled_end_at__gt=start_at,
            ).filter(Q(primary_surgeon_id=doc_uuid) | Q(anaesthetist_id=doc_uuid))
        ]
        opd_schedules = [
            {
                "weekday": sch.weekday,
                "start_time": sch.start_time.isoformat(),
                "end_time": sch.end_time.isoformat(),
            }
            for sch in DoctorSchedule.objects.filter(doctor_id=doc_uuid, is_active=True)
        ]

    return {
        "start_at": start_at.isoformat(),
        "end_at": end_at.isoformat(),
        "room_available": len(room_conflicts) == 0,
        "room_conflicts": room_conflicts,
        "surgeon_available": len(surgeon_conflicts) == 0,
        "surgeon_conflicts": surgeon_conflicts,
        "opd_schedules": opd_schedules,
    }


def _surgery_prefetched_qs(hospital_id: uuid.UUID):
    return (
        OtSurgery.objects.select_related(
            "hospital",
            "patient",
            "admission",
            "encounter",
            "inpatient_order",
            "department",
            "ot_room",
            "primary_surgeon",
            "primary_surgeon__user",
            "anaesthetist",
            "anaesthetist__user",
            "service",
            "verified_consent",
            "preop_assessment",
            "preop_assessment__assessed_by",
            "safety_checklist",
            "anaesthesia_record",
            "anaesthesia_record__anaesthetist__user",
            "operative_note",
            "operative_note__authored_by",
            "postop_recovery",
        )
        .prefetch_related(
            "team_members",
            "team_members__user",
            "sterile_validations",
            "sterile_validations__validated_by",
            "consumable_usages",
            "billing_traces",
            "billing_traces__service",
        )
        .filter(hospital_id=hospital_id)
    )


def list_ot_surgeries_queryset(request):
    ctx = resolve_ot_actor_context(
        request,
        required_permissions=[("FR-OT", "surgery", PermissionAction.VIEW)],
        audit_resource_type="OtSurgery",
    )
    qs = _surgery_prefetched_qs(ctx.hospital.id)
    if not ctx.is_hospital_scoped and ctx.department_id is not None:
        qs = qs.filter(department_id=ctx.department_id)

    params = request.query_params
    status_val = (params.get("status") or "").strip()
    if status_val == "active":
        qs = qs.filter(status__in=[*ACTIVE_OT_SLOT_STATUSES, OtSurgeryStatus.RECOVERY])
    elif status_val:
        qs = qs.filter(status=status_val)

    urgency = (params.get("urgency") or "").strip()
    if urgency:
        qs = qs.filter(urgency=urgency)

    room_id = (params.get("ot_room_id") or "").strip()
    if room_id:
        qs = qs.filter(ot_room_id=_parse_uuid_or_404(room_id, "OtRoom"))

    surgeon_id = (params.get("surgeon_id") or "").strip()
    if surgeon_id:
        qs = qs.filter(primary_surgeon_id=_parse_uuid_or_404(surgeon_id, "DoctorProfile"))

    dept_id = (params.get("department_id") or "").strip()
    if dept_id:
        parsed_dept = _parse_uuid_or_404(dept_id, "Department")
        if not ctx.is_hospital_scoped and parsed_dept != ctx.department_id:
            raise PermissionDenied("Cannot query OT cases for another department.")
        qs = qs.filter(department_id=parsed_dept)

    from django.utils.dateparse import parse_date

    date_from = (params.get("date_from") or "").strip()
    if date_from and parse_date(date_from):
        qs = qs.filter(scheduled_start_at__date__gte=parse_date(date_from))
    date_to = (params.get("date_to") or "").strip()
    if date_to and parse_date(date_to):
        qs = qs.filter(scheduled_start_at__date__lte=parse_date(date_to))

    search = (params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(surgery_number__icontains=search)
            | Q(patient__uhid__icontains=search)
            | Q(patient__first_name__icontains=search)
            | Q(patient__last_name__icontains=search)
            | Q(procedure_name__icontains=search)
            | Q(ot_room__room_code__icontains=search)
        )
    return qs.order_by("scheduled_start_at", "-created_at")


def get_authorized_ot_surgery(
    request,
    surgery_id_raw: str,
    *,
    required_permissions: list[tuple[str, str, str]],
) -> tuple[OtActorContext, OtSurgery]:
    surgery_id = _parse_uuid_or_404(surgery_id_raw, "OtSurgery")
    preview = OtSurgery.objects.only("id", "department_id").filter(id=surgery_id).first()
    if preview is None:
        resolve_ot_actor_context(
            request,
            required_permissions=required_permissions,
            audit_resource_type="OtSurgery",
            audit_resource_id=surgery_id,
        )
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="OT surgery case was not found.", status_code=404
        )
    ctx = resolve_ot_actor_context(
        request,
        required_permissions=required_permissions,
        target_department_id=preview.department_id,
        audit_resource_type="OtSurgery",
        audit_resource_id=surgery_id,
    )
    surgery = _surgery_prefetched_qs(ctx.hospital.id).filter(id=surgery_id).first()
    if surgery is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="OT surgery case was not found.", status_code=404
        )
    return ctx, surgery


def _validate_slot_conflicts(
    *,
    hospital_id: uuid.UUID,
    ot_room_id: uuid.UUID,
    primary_surgeon_id: uuid.UUID,
    anaesthetist_id: uuid.UUID | None,
    start_at: datetime,
    end_at: datetime,
    exclude_surgery_id: uuid.UUID | None = None,
) -> None:
    base_qs = OtSurgery.objects.filter(
        hospital_id=hospital_id,
        status__in=list(ACTIVE_OT_SLOT_STATUSES),
        scheduled_start_at__lt=end_at,
        scheduled_end_at__gt=start_at,
    )
    if exclude_surgery_id is not None:
        base_qs = base_qs.exclude(id=exclude_surgery_id)

    if base_qs.filter(ot_room_id=ot_room_id).exists():
        raise NextCareApiError(
            code="OT_ROOM_TIME_CONFLICT",
            message="Selected OT room is already booked for an overlapping surgical window.",
            status_code=409,
        )
    if base_qs.filter(primary_surgeon_id=primary_surgeon_id).exists():
        raise NextCareApiError(
            code="OT_SURGEON_TIME_CONFLICT",
            message="Primary surgeon is already scheduled in an overlapping surgical window.",
            status_code=409,
        )
    if anaesthetist_id is not None and base_qs.filter(anaesthetist_id=anaesthetist_id).exists():
        raise NextCareApiError(
            code="OT_ANAESTHETIST_TIME_CONFLICT",
            message="Assigned anaesthetist is already scheduled in an overlapping surgical window.",
            status_code=409,
        )


def schedule_surgery(
    request, validated_data: dict[str, Any], *, raw_idempotency_key: str | None
) -> tuple[int, dict[str, Any]]:
    from .serializers import OtSurgeryDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    start_at = validated_data["scheduled_start_at"]
    end_at = validated_data["scheduled_end_at"]
    if end_at <= start_at:
        raise ValidationError({"scheduled_end_at": ["scheduled_end_at must be after scheduled_start_at."]})

    ot_room_id = validated_data["ot_room_id"]
    preview_room = OtRoom.objects.only("department_id").filter(id=ot_room_id).first()
    preview_dept_id = validated_data.get("department_id") or (
        preview_room.department_id if preview_room else None
    )

    ctx = resolve_ot_actor_context(
        request,
        required_permissions=[("FR-OT", "surgery", PermissionAction.CREATE)],
        target_department_id=preview_dept_id,
        audit_resource_type="OtSurgery",
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors/surgeons (R-03) or administration (R-01) may schedule OT surgeries.")

    lease = acquire_idempotency_lease(
        scope=f"FR-OT:schedule:{ctx.hospital.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "patient_id": str(validated_data.get("patient_id") or ""),
                "admission_id": str(validated_data.get("admission_id") or ""),
                "ot_room_id": str(ot_room_id),
                "primary_surgeon_id": str(validated_data["primary_surgeon_id"]),
                "procedure_name": validated_data["procedure_name"].strip(),
                "start": start_at.isoformat(),
                "end": end_at.isoformat(),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            ot_room = (
                OtRoom.objects.select_for_update(of=("self",))
                .select_related("department")
                .filter(id=ot_room_id, hospital=ctx.hospital)
                .first()
            )
            if ot_room is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND", message="OT room was not found.", status_code=404
                )
            if not ot_room.is_active or ot_room.status == OtRoomStatus.OUT_OF_SERVICE:
                raise NextCareApiError(
                    code="OT_ROOM_UNAVAILABLE",
                    message=f"OT room {ot_room.room_code} is inactive or out of service.",
                    status_code=409,
                )
            if not ctx.is_hospital_scoped and ctx.department_id != ot_room.department_id:
                raise PermissionDenied("Cannot schedule into another department's OT room.")

            target_dept = ot_room.department
            surgeon = (
                DoctorProfile.objects.select_for_update(of=("self",))
                .select_related("user")
                .filter(
                    id=validated_data["primary_surgeon_id"],
                    department__hospital=ctx.hospital,
                    user__is_active=True,
                )
                .first()
            )
            if surgeon is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Primary surgeon DoctorProfile was not found or inactive.",
                    status_code=404,
                )

            anaesthetist = None
            if validated_data.get("anaesthetist_id"):
                anaesthetist = (
                    DoctorProfile.objects.select_related("user")
                    .filter(
                        id=validated_data["anaesthetist_id"],
                        department__hospital=ctx.hospital,
                        user__is_active=True,
                    )
                    .first()
                )
                if anaesthetist is None:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Anaesthetist DoctorProfile was not found or inactive.",
                        status_code=404,
                    )

            admission = None
            encounter = None
            patient = None
            inpatient_order = None

            if validated_data.get("admission_id"):
                admission = validate_admission_for_specialty_handoff(
                    admission_id=validated_data["admission_id"], hospital_id=ctx.hospital.id
                )
                patient = admission.patient
                encounter = admission.encounter
            elif validated_data.get("encounter_id"):
                encounter = Encounter.objects.select_related("patient").filter(
                    id=validated_data["encounter_id"], patient__hospital=ctx.hospital
                ).first()
                if encounter is None:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Encounter was not found.",
                        status_code=404,
                    )
                patient = encounter.patient
            elif validated_data.get("patient_id"):
                patient = Patient.objects.filter(
                    id=validated_data["patient_id"], hospital=ctx.hospital
                ).first()
                if patient is None:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Patient was not found.",
                        status_code=404,
                    )
            else:
                raise ValidationError(
                    {"patient_id": ["Provide admission_id, encounter_id, or patient_id."]}
                )

            if (
                patient.identity_status == IdentityStatus.MERGED
                or patient.merged_into_patient_id is not None
            ):
                raise NextCareApiError(
                    code="PATIENT_MERGED",
                    message="Cannot schedule surgery for a merged patient identity.",
                    status_code=409,
                )

            if validated_data.get("inpatient_order_id"):
                inpatient_order = InpatientOrder.objects.filter(
                    id=validated_data["inpatient_order_id"], patient=patient
                ).first()
                if inpatient_order is None:
                    raise NextCareApiError(
                        code="RESOURCE_NOT_FOUND",
                        message="Linked InpatientOrder was not found for this patient.",
                        status_code=404,
                    )

            if encounter is None:
                enc_num, _, _ = allocate_sequence_number(
                    "ENCOUNTER", default_prefix="ENC", default_padding=6
                )
                encounter = Encounter.objects.create(
                    encounter_number=enc_num,
                    patient=patient,
                    department=target_dept,
                    doctor=surgeon,
                    consultation_service=None,
                    consultation_service_code=None,
                    consultation_service_name=None,
                    consultation_service_snapshot_status=ConsultationServiceSnapshotStatus.UNCONFIGURED,
                    consultation_service_snapshot_at=now,
                    visit_type=VisitType.NEW,
                    status=EncounterStatus.IN_PROGRESS,
                    reason=validated_data["preop_diagnosis"].strip()[:300],
                    started_at=now,
                    created_by=ctx.user,
                )

            service_obj = None
            svc_code = (validated_data.get("service_code") or "").strip()
            if svc_code:
                service_obj = ServiceCatalog.objects.filter(
                    service_code=svc_code, is_active=True
                ).first()
                if service_obj is None:
                    raise NextCareApiError(
                        code="SERVICE_NOT_CONFIGURED",
                        message=f"ServiceCatalog '{svc_code}' is missing or inactive.",
                        status_code=422,
                    )

            _validate_slot_conflicts(
                hospital_id=ctx.hospital.id,
                ot_room_id=ot_room.id,
                primary_surgeon_id=surgeon.id,
                anaesthetist_id=anaesthetist.id if anaesthetist else None,
                start_at=start_at,
                end_at=end_at,
            )

            surg_num, _, _ = allocate_sequence_number(
                "OT_SURGERY", default_prefix="OT", default_padding=6
            )
            try:
                with transaction.atomic():
                    surgery = OtSurgery.objects.create(
                        surgery_number=surg_num,
                        hospital=ctx.hospital,
                        patient=patient,
                        admission=admission,
                        encounter=encounter,
                        inpatient_order=inpatient_order,
                        department=target_dept,
                        ot_room=ot_room,
                        primary_surgeon=surgeon,
                        anaesthetist=anaesthetist,
                        service=service_obj,
                        procedure_name=validated_data["procedure_name"].strip(),
                        procedure_code=(validated_data.get("procedure_code") or "").strip(),
                        urgency=validated_data["urgency"],
                        laterality=validated_data["laterality"],
                        preop_diagnosis=validated_data["preop_diagnosis"].strip(),
                        scheduled_start_at=start_at,
                        scheduled_end_at=end_at,
                        status=OtSurgeryStatus.SCHEDULED,
                        notes=(validated_data.get("notes") or "").strip(),
                        created_by=ctx.user,
                        updated_by=ctx.user,
                    )
            except IntegrityError as exc:
                raise NextCareApiError(
                    code="OT_SCHEDULE_CONFLICT",
                    message="Selected OT room or primary surgeon has an overlapping active surgery slot.",
                    status_code=409,
                ) from exc

            OtTeamMember.objects.create(
                surgery=surgery,
                role_in_ot="primary_surgeon",
                doctor_profile=surgeon,
                user=surgeon.user,
                assigned_by=ctx.user,
                notes="Primary surgeon",
            )
            if anaesthetist is not None:
                OtTeamMember.objects.create(
                    surgery=surgery,
                    role_in_ot="anaesthetist",
                    doctor_profile=anaesthetist,
                    user=anaesthetist.user,
                    assigned_by=ctx.user,
                    notes="Assigned anaesthetist",
                )
            for member in validated_data.get("team_members") or []:
                doc_prof = None
                member_user = None
                if member.get("doctor_profile_id"):
                    doc_prof = DoctorProfile.objects.select_related("user").filter(
                        id=member["doctor_profile_id"],
                        department__hospital=ctx.hospital,
                        user__is_active=True,
                    ).first()
                    if doc_prof is None:
                        raise NextCareApiError(
                            code="RESOURCE_NOT_FOUND",
                            message="Assigned team DoctorProfile was not found.",
                            status_code=404,
                        )
                    member_user = doc_prof.user
                elif member.get("user_id"):
                    member_user = User.objects.filter(id=member["user_id"], is_active=True).first()
                    if member_user is None:
                        raise NextCareApiError(
                            code="RESOURCE_NOT_FOUND",
                            message="Assigned team user was not found.",
                            status_code=404,
                        )
                else:
                    raise ValidationError({"team_members": ["Each team member requires doctor_profile_id or user_id."]})

                OtTeamMember.objects.get_or_create(
                    surgery=surgery,
                    user=member_user,
                    role_in_ot=member["role_in_ot"],
                    is_active=True,
                    defaults={
                        "doctor_profile": doc_prof,
                        "assigned_by": ctx.user,
                        "notes": (member.get("notes") or "").strip(),
                    },
                )

            _emit_ot_outbox(
                event_type="ot.surgery_changed.v1",
                aggregate_type="OtSurgery",
                aggregate_id=surgery.id,
                payload={
                    "event_id": str(uuid.uuid4()),
                    "event_action": "scheduled",
                    "surgery_id": str(surgery.id),
                    "surgery_number": surgery.surgery_number,
                    "patient_id": str(patient.id),
                    "ot_room_id": str(ot_room.id),
                    "department_id": str(target_dept.id),
                    "status": surgery.status,
                    "occurred_at": now.isoformat(),
                },
                correlation_id=corr_id,
                occurred_at=now,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="ot.surgery_scheduled",
                module_code="FR-OT",
                resource_type="OtSurgery",
                resource_id=surgery.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "surgery_number": surgery.surgery_number,
                    "ot_room_code": ot_room.room_code,
                    "scheduled_start_at": start_at.isoformat(),
                },
            )
            for ws in ("operation-theatre", "nursing", "ipd"):
                _try_notify_ot_event(
                    workspace_slug=ws,
                    event_type="ot.surgery_scheduled",
                    event_key=f"ot-sched-{surgery.id}-{ws}",
                    title=f"OT Case {surgery.surgery_number} Scheduled",
                    message=f"{surgery.procedure_name} booked in {ot_room.room_code} ({surgery.urgency}).",
                    resource_type="ot_surgery",
                    resource_id=surgery.id,
                    department_id=target_dept.id,
                    correlation_id=corr_id,
                    created_by=ctx.user,
                )
            transaction.on_commit(
                lambda s_id=surgery.id, s_ver=surgery.version, s_st=surgery.status, d_id=target_dept.id: (
                    _safe_emit_ot_realtime(
                        workspace_slug="operation-theatre",
                        event_type="ot.surgery.updated",
                        resource_type="ot_surgery",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _surgery_prefetched_qs(ctx.hospital.id).get(id=surgery.id)
            body = OtSurgeryDetailSerializer(loaded).data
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


def _try_advance_preop_ready(surgery: OtSurgery) -> None:
    if (
        surgery.status == OtSurgeryStatus.SCHEDULED
        and surgery.consent_verified
        and surgery.preop_assessment_completed
        and surgery.cssd_sterile_verified
        and surgery.who_checklist_completed
    ):
        surgery.status = OtSurgeryStatus.PREOP_READY


def verify_surgical_consent(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtSurgeryDetailSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "consent", PermissionAction.APPROVE)],
    )
    if ctx.role_code not in CLINICAL_STAFF_ROLES:
        raise PermissionDenied("Only authorized clinical staff may verify surgical consent.")

    now = timezone.now()
    with transaction.atomic():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status in TERMINAL_OT_STATUSES:
            raise NextCareApiError(
                code="SURGERY_NOT_ACTIVE",
                message=f"Surgery {surgery.surgery_number} is already '{surgery.status}'.",
                status_code=409,
            )

        consent_id = validated_data.get("consent_id")
        if consent_id is not None:
            consent = PatientConsent.objects.filter(
                id=consent_id, patient_id=surgery.patient_id
            ).first()
            if consent is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND",
                    message="Referenced PatientConsent was not found for this patient.",
                    status_code=404,
                )
        else:
            ctype = validated_data.get("consent_type", "surgical_procedure").strip()
            consent = (
                PatientConsent.objects.filter(
                    patient_id=surgery.patient_id, consent_type=ctype
                )
                .order_by("-captured_at")
                .first()
            )
            if consent is None:
                raise NextCareApiError(
                    code="CONSENT_NOT_CAPTURED",
                    message=f"No '{ctype}' PatientConsent record exists for this patient.",
                    status_code=409,
                )

        if (
            consent.consent_status != ConsentStatus.GRANTED
            or consent.withdrawn_at is not None
            or (consent.valid_until is not None and consent.valid_until <= now)
        ):
            raise NextCareApiError(
                code="CONSENT_NOT_VALID",
                message=f"PatientConsent {consent.id} is '{consent.consent_status}', withdrawn, or expired.",
                status_code=409,
            )

        surgery.verified_consent = consent
        surgery.consent_verified = True
        surgery.consent_verified_at = now
        surgery.consent_verified_by = ctx.user
        _try_advance_preop_ready(surgery)
        surgery.version += 1
        surgery.updated_by = ctx.user
        surgery.save()

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.consent_verified",
            module_code="FR-OT",
            resource_type="OtSurgery",
            resource_id=surgery.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"consent_id": str(consent.id), "consent_type": consent.consent_type},
        )
    loaded = _surgery_prefetched_qs(ctx.hospital.id).get(id=surgery.id)
    return OtSurgeryDetailSerializer(loaded).data


def record_preop_assessment(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtPreopAssessmentSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "preop", PermissionAction.CREATE)],
    )
    if ctx.role_code not in CLINICAL_STAFF_ROLES:
        raise PermissionDenied("Only authorized clinicians/nurses may record pre-op assessment.")

    now = timezone.now()
    with transaction.atomic():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status in (*TERMINAL_OT_STATUSES, OtSurgeryStatus.IN_THEATRE, OtSurgeryStatus.RECOVERY):
            raise NextCareApiError(
                code="INVALID_SURGERY_STATE",
                message=f"Pre-op assessment cannot be altered in '{surgery.status}' state.",
                status_code=409,
            )

        allergies = [
            {"substance": a.substance, "severity": a.severity, "reaction": a.reaction}
            for a in PatientAllergy.objects.filter(
                patient_id=surgery.patient_id, status=AllergyStatus.ACTIVE
            )
        ]

        existing = OtPreopAssessment.objects.filter(surgery=surgery).first()
        if existing is None:
            assess_num, _, _ = allocate_sequence_number(
                "OT_PREOP", default_prefix="OTPRE", default_padding=6
            )
            assessment = OtPreopAssessment.objects.create(
                assessment_number=assess_num,
                surgery=surgery,
                patient=surgery.patient,
                asa_class=validated_data["asa_class"],
                is_emergency_asa=bool(validated_data.get("is_emergency_asa", False)),
                npo_status_confirmed=bool(validated_data["npo_status_confirmed"]),
                npo_hours=validated_data.get("npo_hours"),
                airway_assessment=(validated_data.get("airway_assessment") or "").strip(),
                allergy_review_confirmed=bool(validated_data["allergy_review_confirmed"]),
                active_allergy_snapshot=allergies,
                baseline_vitals=validated_data.get("baseline_vitals") or {},
                fitness_status=validated_data["fitness_status"],
                clinical_notes=(validated_data.get("clinical_notes") or "").strip(),
                assessed_by=ctx.user,
                assessed_at=now,
            )
        else:
            for field in (
                "asa_class",
                "is_emergency_asa",
                "npo_status_confirmed",
                "npo_hours",
                "airway_assessment",
                "allergy_review_confirmed",
                "baseline_vitals",
                "fitness_status",
                "clinical_notes",
            ):
                setattr(existing, field, validated_data.get(field, getattr(existing, field)))
            existing.active_allergy_snapshot = allergies
            existing.assessed_by = ctx.user
            existing.assessed_at = now
            existing.save()
            assessment = existing

        surgery.preop_assessment_completed = (
            assessment.fitness_status != PreopFitnessStatus.UNFIT_DEFERRED
            and assessment.allergy_review_confirmed
        )
        if assessment.fitness_status == PreopFitnessStatus.UNFIT_DEFERRED:
            surgery.status = OtSurgeryStatus.POSTPONED
        else:
            _try_advance_preop_ready(surgery)
        surgery.version += 1
        surgery.updated_by = ctx.user
        surgery.save()

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.preop_assessment_recorded",
            module_code="FR-OT",
            resource_type="OtPreopAssessment",
            resource_id=assessment.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"fitness_status": assessment.fitness_status, "asa_class": assessment.asa_class},
        )
        return OtPreopAssessmentSerializer(assessment).data


def verify_sterile_batch_for_surgery(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtSterileBatchValidationSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "sterile_batch", PermissionAction.APPROVE)],
    )
    if ctx.role_code not in CLINICAL_STAFF_ROLES:
        raise PermissionDenied("Only authorized clinical OT staff may verify sterile batches.")

    now = timezone.now()
    batch_num = validated_data["batch_number"].strip()
    pack_code = validated_data["instrument_pack_code"].strip()
    if not batch_num or not pack_code:
        raise ValidationError({"batch_number": ["batch_number and instrument_pack_code are required."]})

    with transaction.atomic():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status in TERMINAL_OT_STATUSES:
            raise NextCareApiError(
                code="SURGERY_NOT_ACTIVE",
                message=f"Surgery {surgery.surgery_number} is '{surgery.status}'.",
                status_code=409,
            )

        res = validate_cssd_sterile_batch_contract(
            hospital_id=ctx.hospital.id,
            batch_number=batch_num,
            instrument_pack_code=pack_code,
            now=now,
        )
        val_num, _, _ = allocate_sequence_number(
            "OT_STERILE_CHECK", default_prefix="OTCSS", default_padding=6
        )
        rec = OtSterileBatchValidation.objects.create(
            validation_number=val_num,
            surgery=surgery,
            batch_number=batch_num,
            instrument_pack_code=pack_code,
            validation_status=res.status,
            contract_source=res.contract_source,
            sterilized_at=res.sterilized_at,
            expires_at=res.expires_at,
            validation_details=res.details,
            validated_by=ctx.user,
            validated_at=now,
        )
        surgery.cssd_sterile_verified = res.status == SterileBatchValidationStatus.VERIFIED
        _try_advance_preop_ready(surgery)
        surgery.version += 1
        surgery.updated_by = ctx.user
        surgery.save()

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.cssd_sterile_verified",
            module_code="FR-OT",
            resource_type="OtSterileBatchValidation",
            resource_id=rec.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"batch_number": batch_num, "status": rec.validation_status},
        )
        return OtSterileBatchValidationSerializer(rec).data


def update_safety_checklist(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtSafetyChecklistSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "checklist", PermissionAction.UPDATE)],
    )
    if ctx.role_code not in CLINICAL_STAFF_ROLES:
        raise PermissionDenied("Only authorized OT clinicians/nurses may record WHO checklist phases.")

    phase = validated_data["phase"]
    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status in TERMINAL_OT_STATUSES:
            raise NextCareApiError(
                code="SURGERY_NOT_ACTIVE",
                message=f"Surgery {surgery.surgery_number} is '{surgery.status}'.",
                status_code=409,
            )

        checklist, _ = OtSafetyChecklist.objects.select_for_update(of=("self",)).get_or_create(
            surgery=surgery
        )

        if phase == "sign_in":
            if not surgery.consent_verified:
                raise NextCareApiError(
                    code="CONSENT_VERIFICATION_REQUIRED",
                    message="Patient consent must be verified before completing WHO Sign-In.",
                    status_code=409,
                )
            flags = (
                validated_data.get("identity_site_confirmed"),
                validated_data.get("consent_confirmed"),
                validated_data.get("allergy_airway_checked"),
                validated_data.get("anaesthesia_safety_checked"),
            )
            if not all(flags):
                raise ValidationError(
                    {"phase": ["All four WHO Sign-In checks must be confirmed True."]}
                )
            checklist.sign_in_identity_site_confirmed = True
            checklist.sign_in_consent_confirmed = True
            checklist.sign_in_allergy_airway_checked = True
            checklist.sign_in_anaesthesia_safety_checked = True
            checklist.sign_in_completed = True
            checklist.sign_in_by = ctx.user
            checklist.sign_in_at = now
        elif phase == "time_out":
            if not checklist.sign_in_completed:
                raise NextCareApiError(
                    code="WHO_SIGN_IN_REQUIRED",
                    message="WHO Sign-In must be completed before Time-Out.",
                    status_code=409,
                )
            flags = (
                validated_data.get("team_introduced"),
                validated_data.get("procedure_site_confirmed"),
                validated_data.get("antibiotic_prophylaxis_confirmed"),
                validated_data.get("critical_events_reviewed"),
            )
            if not all(flags):
                raise ValidationError(
                    {"phase": ["All four WHO Time-Out checks must be confirmed True."]}
                )
            sterile_id = validated_data.get("sterile_validation_id")
            if sterile_id:
                sterile_obj = OtSterileBatchValidation.objects.filter(
                    id=sterile_id,
                    surgery=surgery,
                    validation_status=SterileBatchValidationStatus.VERIFIED,
                ).first()
            else:
                sterile_obj = (
                    OtSterileBatchValidation.objects.filter(
                        surgery=surgery,
                        validation_status=SterileBatchValidationStatus.VERIFIED,
                    )
                    .order_by("-validated_at")
                    .first()
                )
            if sterile_obj is None:
                raise NextCareApiError(
                    code="STERILE_BATCH_VERIFICATION_REQUIRED",
                    message="A verified CSSD sterile instrument batch validation is required for WHO Time-Out.",
                    status_code=409,
                )
            checklist.time_out_team_introduced = True
            checklist.time_out_procedure_site_confirmed = True
            checklist.time_out_antibiotic_prophylaxis_confirmed = True
            checklist.time_out_critical_events_reviewed = True
            checklist.time_out_sterile_batch_verified = sterile_obj
            checklist.time_out_completed = True
            checklist.time_out_by = ctx.user
            checklist.time_out_at = now
        else:
            if not checklist.time_out_completed or surgery.status != OtSurgeryStatus.IN_THEATRE:
                raise NextCareApiError(
                    code="SURGERY_NOT_IN_THEATRE",
                    message="WHO Sign-Out requires completed Time-Out and an active in-theatre procedure.",
                    status_code=409,
                )
            flags = (
                validated_data.get("procedure_recorded"),
                validated_data.get("counts_reconciled"),
                validated_data.get("specimens_labelled"),
            )
            if not all(flags):
                raise ValidationError(
                    {"phase": ["procedure_recorded, counts_reconciled, and specimens_labelled must all be True for Sign-Out."]}
                )
            checklist.sign_out_procedure_recorded = True
            checklist.sign_out_counts_reconciled = True
            checklist.sign_out_specimens_labelled = True
            checklist.sign_out_equipment_issues_notes = (
                validated_data.get("equipment_issues_notes") or ""
            ).strip()
            checklist.sign_out_completed = True
            checklist.sign_out_by = ctx.user
            checklist.sign_out_at = now

        if validated_data.get("notes"):
            checklist.notes = validated_data["notes"].strip()
        checklist.save()

        surgery.who_checklist_completed = (
            checklist.sign_in_completed and checklist.time_out_completed
        )
        _try_advance_preop_ready(surgery)
        surgery.version += 1
        surgery.updated_by = ctx.user
        surgery.save()

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action=f"ot.checklist_{phase}",
            module_code="FR-OT",
            resource_type="OtSafetyChecklist",
            resource_id=checklist.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"phase": phase, "surgery_id": str(surgery.id)},
        )
        transaction.on_commit(
            lambda c_id=checklist.id, s_ver=surgery.version, d_id=surgery.department_id: (
                _safe_emit_ot_realtime(
                    workspace_slug="operation-theatre",
                    event_type="ot.checklist.updated",
                    resource_type="ot_safety_checklist",
                    resource_id=c_id,
                    version=s_ver,
                    status_value=phase,
                    department_id=d_id,
                    correlation_id=corr_id,
                    occurred_at=now,
                )
            )
        )
        return OtSafetyChecklistSerializer(checklist).data


def start_surgery(
    request, surgery_id_raw: str, *, raw_idempotency_key: str | None
) -> tuple[int, dict[str, Any]]:
    from .serializers import OtSurgeryDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "surgery", PermissionAction.UPDATE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors/surgeons (R-03) or administration (R-01) may start surgery.")

    lease = acquire_idempotency_lease(
        scope=f"FR-OT:start:{preview.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256({"surgery_id": str(preview.id), "action": "start"}),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            surgery = (
                OtSurgery.objects.select_for_update(of=("self",))
                .select_related("ot_room", "preop_assessment", "safety_checklist")
                .filter(id=preview.id, hospital=ctx.hospital)
                .first()
            )
            if surgery.status not in (OtSurgeryStatus.SCHEDULED, OtSurgeryStatus.PREOP_READY):
                raise NextCareApiError(
                    code="INVALID_SURGERY_STATE",
                    message=f"Surgery {surgery.surgery_number} cannot start from '{surgery.status}'.",
                    status_code=409,
                )
            room = OtRoom.objects.select_for_update(of=("self",)).get(id=surgery.ot_room_id)
            if not room.is_active or not room.sterile_zone_certified or room.status != OtRoomStatus.AVAILABLE:
                raise NextCareApiError(
                    code="OT_ROOM_NOT_READY",
                    message=f"OT room {room.room_code} must be active, sterile-certified, and available (current '{room.status}').",
                    status_code=409,
                )

            if not surgery.consent_verified:
                raise NextCareApiError(
                    code="CONSENT_VERIFICATION_REQUIRED",
                    message="Verified PatientConsent is mandatory before entering theatre.",
                    status_code=409,
                )
            preop = getattr(surgery, "preop_assessment", None)
            if (
                not surgery.preop_assessment_completed
                or preop is None
                or preop.fitness_status == PreopFitnessStatus.UNFIT_DEFERRED
            ):
                raise NextCareApiError(
                    code="PREOP_FIT_ASSESSMENT_REQUIRED",
                    message="Completed pre-operative fitness assessment is mandatory before entering theatre.",
                    status_code=409,
                )
            if not surgery.cssd_sterile_verified or not OtSterileBatchValidation.objects.filter(
                surgery=surgery, validation_status=SterileBatchValidationStatus.VERIFIED
            ).exists():
                raise NextCareApiError(
                    code="STERILE_BATCH_VERIFICATION_REQUIRED",
                    message="Verified CSSD sterile instrument batch is mandatory before entering theatre.",
                    status_code=409,
                )
            checklist = getattr(surgery, "safety_checklist", None)
            if checklist is None or not checklist.sign_in_completed or not checklist.time_out_completed:
                raise NextCareApiError(
                    code="WHO_CHECKLIST_REQUIRED",
                    message="WHO Surgical Safety Checklist (Sign-In and Time-Out) must be completed before starting surgery.",
                    status_code=409,
                )

            room.status = OtRoomStatus.IN_USE
            room.version += 1
            room.updated_by = ctx.user
            room.save()

            surgery.status = OtSurgeryStatus.IN_THEATRE
            surgery.actual_start_at = now
            surgery.version += 1
            surgery.updated_by = ctx.user
            surgery.save()

            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="ot.surgery_started",
                module_code="FR-OT",
                resource_type="OtSurgery",
                resource_id=surgery.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={"status": surgery.status, "ot_room_code": room.room_code},
            )
            transaction.on_commit(
                lambda s_id=surgery.id, s_ver=surgery.version, s_st=surgery.status, d_id=surgery.department_id: (
                    _safe_emit_ot_realtime(
                        workspace_slug="operation-theatre",
                        event_type="ot.surgery.updated",
                        resource_type="ot_surgery",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _surgery_prefetched_qs(ctx.hospital.id).get(id=surgery.id)
            body = OtSurgeryDetailSerializer(loaded).data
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


def record_anaesthesia(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtAnaesthesiaRecordSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "anaesthesia", PermissionAction.CREATE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors/anaesthetists (R-03) or administration (R-01) may record anaesthesia.")

    with transaction.atomic():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status in TERMINAL_OT_STATUSES or surgery.status == OtSurgeryStatus.CANCELLED:
            raise NextCareApiError(
                code="SURGERY_NOT_ACTIVE",
                message=f"Cannot record anaesthesia for '{surgery.status}' surgery.",
                status_code=409,
            )

        ana_id = validated_data.get("anaesthetist_id")
        if ana_id:
            anaesthetist = DoctorProfile.objects.filter(
                id=ana_id, department__hospital=ctx.hospital, user__is_active=True
            ).first()
        elif surgery.anaesthetist_id:
            anaesthetist = surgery.anaesthetist
        else:
            anaesthetist = (
                DoctorProfile.objects.filter(
                    user=ctx.user, department__hospital=ctx.hospital
                ).first()
                or surgery.primary_surgeon
            )
        if anaesthetist is None:
            raise ValidationError({"anaesthetist_id": ["Valid anaesthetist DoctorProfile is required."]})

        existing = OtAnaesthesiaRecord.objects.filter(surgery=surgery).first()
        if existing is None:
            rec_num, _, _ = allocate_sequence_number(
                "OT_ANAESTHESIA", default_prefix="OTAN", default_padding=6
            )
            rec = OtAnaesthesiaRecord.objects.create(
                record_number=rec_num,
                surgery=surgery,
                anaesthetist=anaesthetist,
                anaesthesia_type=validated_data["anaesthesia_type"],
                induction_at=validated_data.get("induction_at"),
                emergence_at=validated_data.get("emergence_at"),
                airway_device=(validated_data.get("airway_device") or "").strip(),
                monitoring_summary=(validated_data.get("monitoring_summary") or "").strip(),
                medications_administered=validated_data.get("medications_administered") or [],
                iv_fluids_ml=validated_data.get("iv_fluids_ml"),
                estimated_blood_loss_ml=validated_data.get("estimated_blood_loss_ml"),
                complications=(validated_data.get("complications") or "").strip(),
                recorded_by=ctx.user,
            )
        else:
            existing.anaesthetist = anaesthetist
            for field in (
                "anaesthesia_type",
                "induction_at",
                "emergence_at",
                "airway_device",
                "monitoring_summary",
                "medications_administered",
                "iv_fluids_ml",
                "estimated_blood_loss_ml",
                "complications",
            ):
                if field in validated_data:
                    setattr(existing, field, validated_data[field])
            existing.recorded_by = ctx.user
            existing.save()
            rec = existing

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.anaesthesia_recorded",
            module_code="FR-OT",
            resource_type="OtAnaesthesiaRecord",
            resource_id=rec.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"anaesthesia_type": rec.anaesthesia_type},
        )
        return OtAnaesthesiaRecordSerializer(rec).data


def create_operative_note(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtOperativeNoteSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "operative_note", PermissionAction.CREATE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized surgeons/doctors (R-03) or administration (R-01) may author operative notes.")

    proc = validated_data["procedure_performed"].strip()
    findings = validated_data["operative_findings"].strip()
    if not proc or not findings:
        raise ValidationError({"procedure_performed": ["procedure_performed and operative_findings are required."]})

    now = timezone.now()
    with transaction.atomic():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status in (OtSurgeryStatus.SCHEDULED, OtSurgeryStatus.CANCELLED, OtSurgeryStatus.POSTPONED):
            raise NextCareApiError(
                code="INVALID_SURGERY_STATE",
                message=f"Operative note requires surgery in theatre, recovery, or completed state (current '{surgery.status}').",
                status_code=409,
            )
        if OtOperativeNote.objects.filter(surgery=surgery).exists():
            raise NextCareApiError(
                code="OPERATIVE_NOTE_ALREADY_FINALIZED",
                message="Operative note is already finalized for this surgery.",
                status_code=409,
            )

        surgeon = surgery.primary_surgeon
        if validated_data.get("surgeon_id"):
            found_doc = DoctorProfile.objects.filter(
                id=validated_data["surgeon_id"], department__hospital=ctx.hospital, user__is_active=True
            ).first()
            if found_doc is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND", message="Surgeon DoctorProfile not found.", status_code=404
                )
            surgeon = found_doc

        op_num, _, _ = allocate_sequence_number(
            "OT_OPERATIVE_NOTE", default_prefix="OTOP", default_padding=6
        )
        preop_dx = (validated_data.get("preop_diagnosis") or surgery.preop_diagnosis).strip()
        postop_dx = validated_data["postop_diagnosis"].strip()

        emr_note = ClinicalNote.objects.create(
            encounter=surgery.encounter,
            patient=surgery.patient,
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
                "source": "FR-OT",
                "surgery_number": surgery.surgery_number,
                "note_number": op_num,
                "preop_diagnosis": preop_dx,
                "postop_diagnosis": postop_dx,
                "procedure_performed": proc,
                "operative_findings": findings,
                "implants_used": (validated_data.get("implants_used") or "").strip(),
                "specimens_collected": (validated_data.get("specimens_collected") or "").strip(),
                "postop_orders": (validated_data.get("postop_orders") or "").strip(),
            },
            author=ctx.user,
            recorded_at=now,
            approval_status=NoteVersionApprovalStatus.FINAL,
        )

        ipd_note = None
        if surgery.admission_id is not None:
            ipd_num, _, _ = allocate_sequence_number(
                "IPD_PROGRESS_NOTE", default_prefix="IPDN", default_padding=6
            )
            ipd_note = AdmissionProgressNote.objects.create(
                note_number=ipd_num,
                admission=surgery.admission,
                patient=surgery.patient,
                encounter=surgery.encounter,
                note_type=IpdProgressNoteType.PROCEDURE_NOTE,
                recorded_at=now,
                subjective=f"Operative Note {op_num} ({surgery.surgery_number})",
                objective=findings,
                assessment=postop_dx,
                plan=(validated_data.get("postop_orders") or "").strip(),
                author=ctx.user,
                author_role_code=ctx.role_code,
                emr_clinical_note=emr_note,
                is_finalized=True,
            )

        op_note = OtOperativeNote.objects.create(
            note_number=op_num,
            surgery=surgery,
            surgeon=surgeon,
            preop_diagnosis=preop_dx[:300],
            postop_diagnosis=postop_dx[:300],
            procedure_performed=proc,
            operative_findings=findings,
            implants_used=(validated_data.get("implants_used") or "").strip(),
            specimens_collected=(validated_data.get("specimens_collected") or "").strip(),
            blood_loss_ml=validated_data.get("blood_loss_ml"),
            complications=(validated_data.get("complications") or "").strip(),
            postop_orders=(validated_data.get("postop_orders") or "").strip(),
            emr_clinical_note=emr_note,
            ipd_progress_note=ipd_note,
            is_finalized=True,
            authored_by=ctx.user,
            recorded_at=now,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.operative_note_created",
            module_code="FR-OT",
            resource_type="OtOperativeNote",
            resource_id=op_note.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"note_number": op_note.note_number, "emr_clinical_note_id": str(emr_note.id)},
        )
        return OtOperativeNoteSerializer(op_note).data


def _emit_ot_charge_internal(
    *,
    surgery: OtSurgery,
    service_code: str,
    charge_key: str,
    quantity: Decimal,
    description: str,
    actor_user,
    correlation_id: uuid.UUID,
    now: datetime,
) -> OtBillingTrace:
    clean_key = charge_key.strip().lower()
    if OtBillingTrace.objects.filter(surgery=surgery, charge_key=clean_key).exists():
        raise NextCareApiError(
            code="DUPLICATE_OT_CHARGE",
            message=f"OT charge '{clean_key}' has already been posted on {surgery.surgery_number}.",
            status_code=409,
        )

    svc = ServiceCatalog.objects.filter(service_code=service_code, is_active=True).first()
    if svc is None:
        raise NextCareApiError(
            code="SERVICE_NOT_CONFIGURED",
            message=f"ServiceCatalog '{service_code}' is missing or inactive.",
            status_code=422,
        )

    if surgery.admission_id is not None:
        ipd_chg = post_external_inpatient_charge(
            admission_id=surgery.admission_id,
            service_code=svc.service_code,
            charge_key=clean_key,
            quantity=quantity,
            description=description,
            actor_user=actor_user,
            charge_type=IpdChargeType.PROCEDURE,
            correlation_id=correlation_id,
        )
        outbox_event_id = ipd_chg.outbox_event_id
    else:
        resolve_active_tariff(
            service_code=svc.service_code, payer_category="SELF_PAY", at=now
        )
        event_id = uuid.uuid4()
        raw_payload = {
            "event_id": str(event_id),
            "source_module": "FR-OT",
            "source_record_id": str(surgery.id),
            "charge_key": clean_key,
            "patient_id": str(surgery.patient_id),
            "encounter_id": str(surgery.encounter_id),
            "admission_id": None,
            "service_code": svc.service_code,
            "description": description.strip()[:240],
            "quantity": format(quantity.quantize(Decimal("0.001")), "f"),
            "unit_price": None,
            "discount_amount": "0.00",
            "tax_code": None,
            "performed_at": now.isoformat(),
            "ordered_by_user_id": str(actor_user.id),
            "approved_by_user_id": None,
            "idempotency_key": f"ot-chg-{surgery.id}-{clean_key}"[:120],
            "correlation_id": str(correlation_id),
        }
        validate_charge_requested_payload(raw_payload)
        outbox = IntegrationOutbox.objects.create(
            event_id=event_id,
            event_type="billing.charge_requested.v1",
            aggregate_type="OtSurgery",
            aggregate_id=surgery.id,
            payload=raw_payload,
            occurred_at=now,
            available_at=now,
            correlation_id=correlation_id,
        )
        transaction.on_commit(lambda oid=outbox.id: schedule_outbox_dispatch(oid))
        outbox_event_id = event_id

    return OtBillingTrace.objects.create(
        surgery=surgery,
        charge_key=clean_key,
        service=svc,
        quantity=quantity.quantize(Decimal("0.001")),
        description=description[:240],
        outbox_event_id=outbox_event_id,
        ordered_by=actor_user,
    )


def consume_ot_consumable(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtConsumableUsageSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "consumable", PermissionAction.CREATE)],
    )
    if ctx.role_code not in CLINICAL_STAFF_ROLES:
        raise PermissionDenied("Only clinical OT staff may record surgical consumables.")

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    qty = Decimal(str(validated_data["quantity"]))

    def consume():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status not in (OtSurgeryStatus.IN_THEATRE, OtSurgeryStatus.RECOVERY):
            raise NextCareApiError(
                code="INVALID_SURGERY_STATE",
                message=f"Consumables may only be recorded during theatre or recovery (current '{surgery.status}').",
                status_code=409,
            )

        inv_res = consume_ot_inventory_contract(
            hospital_id=ctx.hospital.id,
            surgery_id=surgery.id,
            item_code=validated_data["item_code"],
            lot_number=validated_data["lot_number"],
            quantity=qty,
            actor_user_id=ctx.user.id,
            correlation_id=corr_id,
            now=now,
        )

        usage_num, _, _ = allocate_sequence_number(
            "OT_CONSUMABLE", default_prefix="OTCON", default_padding=6
        )
        svc_code = (validated_data.get("service_code") or "").strip()
        billing_trace = None
        if svc_code:
            billing_trace = _emit_ot_charge_internal(
                surgery=surgery,
                service_code=svc_code,
                charge_key=f"ot-con-{usage_num.lower()}",
                quantity=qty,
                description=(validated_data.get("description") or inv_res.item_name).strip(),
                actor_user=ctx.user,
                correlation_id=corr_id,
                now=now,
            )

        usage = OtConsumableUsage.objects.create(
            usage_number=usage_num,
            surgery=surgery,
            item_code=validated_data["item_code"].strip(),
            item_name=inv_res.item_name,
            lot_number=validated_data["lot_number"].strip(),
            quantity=qty.quantize(Decimal("0.001")),
            unit_of_measure=inv_res.unit_of_measure,
            contract_source=inv_res.contract_source,
            contract_reference=inv_res.contract_reference,
            service=billing_trace.service if billing_trace else None,
            billing_outbox_event_id=billing_trace.outbox_event_id if billing_trace else None,
            recorded_by=ctx.user,
            recorded_at=now,
        )
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.consumable_recorded",
            module_code="FR-OT",
            resource_type="OtConsumableUsage",
            resource_id=usage.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "item_code": usage.item_code,
                "lot_number": usage.lot_number,
                "quantity": str(usage.quantity),
            },
        )
        return 201, {"usage_id": str(usage.id)}

    _, result, _ = execute_idempotent_operation(
        scope=f"FR-OT:consumable:{preview.id}",
        actor_user=ctx.user,
        raw_idempotency_key=request.headers.get("Idempotency-Key"),
        payload=validated_data,
        work_fn=consume,
    )
    usage = OtConsumableUsage.objects.get(pk=result["usage_id"], surgery=preview)
    return OtConsumableUsageSerializer(usage).data


def post_ot_charge(
    request,
    surgery_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    from .serializers import OtBillingTraceSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "charge", PermissionAction.CREATE)],
    )
    if ctx.role_code not in ("R-01", "R-03", "R-10"):
        raise PermissionDenied("Only R-01, R-03, or R-10 may post OT billing charges.")

    lease = acquire_idempotency_lease(
        scope=f"FR-OT:charge:{preview.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "surgery_id": str(preview.id),
                "service_code": validated_data["service_code"],
                "charge_key": validated_data["charge_key"].strip().lower(),
                "quantity": str(validated_data["quantity"]),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
                id=preview.id, hospital=ctx.hospital
            )
            if surgery.status == OtSurgeryStatus.CANCELLED:
                raise NextCareApiError(
                    code="SURGERY_CANCELLED",
                    message="Cannot post billing charge on a cancelled surgery.",
                    status_code=409,
                )
            trace = _emit_ot_charge_internal(
                surgery=surgery,
                service_code=validated_data["service_code"].strip(),
                charge_key=validated_data["charge_key"],
                quantity=Decimal(str(validated_data["quantity"])),
                description=validated_data["description"].strip(),
                actor_user=ctx.user,
                correlation_id=corr_id,
                now=now,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="ot.charge_posted",
                module_code="FR-OT",
                resource_type="OtBillingTrace",
                resource_id=trace.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "service_code": trace.service.service_code,
                    "charge_key": trace.charge_key,
                },
            )
            body = OtBillingTraceSerializer(trace).data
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


def complete_surgery(
    request,
    surgery_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    from .serializers import OtSurgeryDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "surgery", PermissionAction.UPDATE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors/surgeons (R-03) or administration (R-01) may complete OT procedure.")

    lease = acquire_idempotency_lease(
        scope=f"FR-OT:complete:{preview.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "surgery_id": str(preview.id),
                "service_code": validated_data.get("service_code", ""),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            surgery = (
                OtSurgery.objects.select_for_update(of=("self",))
                .select_related("ot_room", "safety_checklist", "service")
                .filter(id=preview.id, hospital=ctx.hospital)
                .first()
            )
            if surgery.status != OtSurgeryStatus.IN_THEATRE:
                raise NextCareApiError(
                    code="INVALID_SURGERY_STATE",
                    message=f"Surgery {surgery.surgery_number} must be in_theatre to complete (current '{surgery.status}').",
                    status_code=409,
                )
            checklist = getattr(surgery, "safety_checklist", None)
            if (
                checklist is None
                or not checklist.sign_out_completed
                or not checklist.sign_out_counts_reconciled
            ):
                raise NextCareApiError(
                    code="WHO_SIGN_OUT_REQUIRED",
                    message="WHO Surgical Safety Checklist Sign-Out with reconciled counts is mandatory before completing procedure.",
                    status_code=409,
                )

            svc_code = (validated_data.get("service_code") or "").strip() or (
                surgery.service.service_code if surgery.service else ""
            )
            if svc_code:
                _emit_ot_charge_internal(
                    surgery=surgery,
                    service_code=svc_code,
                    charge_key=f"ot-proc-{surgery.surgery_number.lower()}",
                    quantity=Decimal("1.000"),
                    description=f"OT Surgery {surgery.surgery_number}: {surgery.procedure_name}",
                    actor_user=ctx.user,
                    correlation_id=corr_id,
                    now=now,
                )

            room = OtRoom.objects.select_for_update(of=("self",)).get(id=surgery.ot_room_id)
            room.status = OtRoomStatus.CLEANING_REQUIRED
            room.status_reason = f"Turnover cleaning required after {surgery.surgery_number}"
            room.version += 1
            room.updated_by = ctx.user
            room.save()

            rec_num, _, _ = allocate_sequence_number(
                "OT_RECOVERY", default_prefix="OTREC", default_padding=6
            )
            OtPostopRecovery.objects.get_or_create(
                surgery=surgery,
                defaults={
                    "recovery_number": rec_num,
                    "admitted_to_pacu_at": now,
                    "recovery_notes": (validated_data.get("notes") or "").strip(),
                    "recorded_by": ctx.user,
                },
            )

            surgery.status = OtSurgeryStatus.RECOVERY
            surgery.actual_end_at = now
            surgery.version += 1
            surgery.updated_by = ctx.user
            surgery.save()

            _emit_ot_outbox(
                event_type="ot.surgery_changed.v1",
                aggregate_type="OtSurgery",
                aggregate_id=surgery.id,
                payload={
                    "event_id": str(uuid.uuid4()),
                    "event_action": "entered_recovery",
                    "surgery_id": str(surgery.id),
                    "surgery_number": surgery.surgery_number,
                    "patient_id": str(surgery.patient_id),
                    "ot_room_id": str(room.id),
                    "department_id": str(surgery.department_id),
                    "status": surgery.status,
                    "occurred_at": now.isoformat(),
                },
                correlation_id=corr_id,
                occurred_at=now,
            )
            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="ot.surgery_completed_to_recovery",
                module_code="FR-OT",
                resource_type="OtSurgery",
                resource_id=surgery.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={"status": surgery.status, "ot_room_status": room.status},
            )
            transaction.on_commit(
                lambda s_id=surgery.id, s_ver=surgery.version, s_st=surgery.status, d_id=surgery.department_id: (
                    _safe_emit_ot_realtime(
                        workspace_slug="operation-theatre",
                        event_type="ot.surgery.updated",
                        resource_type="ot_surgery",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _surgery_prefetched_qs(ctx.hospital.id).get(id=surgery.id)
            body = OtSurgeryDetailSerializer(loaded).data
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


def record_postop_recovery(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtPostopRecoverySerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "recovery", PermissionAction.UPDATE)],
    )
    if ctx.role_code not in CLINICAL_STAFF_ROLES:
        raise PermissionDenied("Only authorized OT clinicians/nurses may record PACU recovery.")

    with transaction.atomic():
        surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
            id=preview.id, hospital=ctx.hospital
        )
        if surgery.status != OtSurgeryStatus.RECOVERY:
            raise NextCareApiError(
                code="INVALID_SURGERY_STATE",
                message=f"Surgery must be in recovery state (current '{surgery.status}').",
                status_code=409,
            )
        rec = OtPostopRecovery.objects.filter(surgery=surgery).first()
        if rec is None:
            rec_num, _, _ = allocate_sequence_number(
                "OT_RECOVERY", default_prefix="OTREC", default_padding=6
            )
            rec = OtPostopRecovery(
                recovery_number=rec_num,
                surgery=surgery,
                recorded_by=ctx.user,
            )
        for field in (
            "aldrete_score",
            "pain_score",
            "vital_signs_snapshot",
            "bleeding_checked",
            "nausea_vomiting_controlled",
            "recovery_notes",
        ):
            if field in validated_data:
                setattr(rec, field, validated_data[field])
        rec.recorded_by = ctx.user
        rec.save()

        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.recovery_updated",
            module_code="FR-OT",
            resource_type="OtPostopRecovery",
            resource_id=rec.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"aldrete_score": rec.aldrete_score},
        )
        return OtPostopRecoverySerializer(rec).data


def _resolve_icu_postop_handoff_contract():
    """Return callable FR-ICU post-op transfer contract when explicitly provided, else None."""
    if not django_apps.is_installed("apps.icu"):
        return None
    from apps.icu import contracts as icu_contracts  # type: ignore

    fn = getattr(icu_contracts, "admit_from_ot_recovery_contract", None)
    return fn if callable(fn) else None


def discharge_from_recovery(
    request, surgery_id_raw: str, validated_data: dict[str, Any]
) -> dict[str, Any]:
    from .serializers import OtSurgeryDetailSerializer

    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "recovery", PermissionAction.RELEASE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors (R-03) or administration (R-01) may discharge patient from PACU.")

    disposition = validated_data["disposition"]
    icu_handoff_fn = None
    if disposition == PostopDisposition.HIGH_ACUITY_DEFERRED_ICU:
        icu_handoff_fn = _resolve_icu_postop_handoff_contract()
        if icu_handoff_fn is None:
            raise NextCareApiError(
                code="ICU_HANDOFF_DEFERRED",
                message=(
                    "Automated FR-ICU postoperative transfer handoff contract is unavailable; "
                    "perform an explicit FR-ICU admission with verified ICU bed allocation."
                ),
                status_code=424,
            )

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        surgery = (
            OtSurgery.objects.select_for_update(of=("self",))
            .select_related("admission", "patient", "encounter")
            .get(id=preview.id, hospital=ctx.hospital)
        )
        if surgery.status != OtSurgeryStatus.RECOVERY:
            raise NextCareApiError(
                code="INVALID_SURGERY_STATE",
                message=f"Surgery must be in recovery state to discharge from PACU (current '{surgery.status}').",
                status_code=409,
            )
        rec = OtPostopRecovery.objects.select_for_update(of=("self",)).filter(surgery=surgery).first()
        if rec is None:
            rec_num, _, _ = allocate_sequence_number(
                "OT_RECOVERY", default_prefix="OTREC", default_padding=6
            )
            rec = OtPostopRecovery(
                recovery_number=rec_num, surgery=surgery, recorded_by=ctx.user
            )
        if "aldrete_score" in validated_data and validated_data["aldrete_score"] is not None:
            rec.aldrete_score = validated_data["aldrete_score"]
        if validated_data.get("recovery_notes"):
            rec.recovery_notes = validated_data["recovery_notes"].strip()
        rec.disposition = disposition
        rec.discharged_from_pacu_at = now
        rec.discharged_by = ctx.user
        rec.save()

        icu_stay_id = None
        if icu_handoff_fn is not None:
            if surgery.admission_id is None:
                raise NextCareApiError(
                    code="ADMISSION_REQUIRED_FOR_ICU_HANDOFF",
                    message="An active IPD admission is required for postoperative ICU transfer handoff.",
                    status_code=409,
                )
            handoff_res = icu_handoff_fn(
                request=request,
                surgery=surgery,
                recovery=rec,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                correlation_id=corr_id,
            )
            if isinstance(handoff_res, dict):
                icu_stay_id = handoff_res.get("icu_stay_id")
                handoff_adm_id = handoff_res.get("admission_id")
                has_valid_bed = bool(handoff_res.get("bed_id")) or bool(
                    handoff_res.get("bed_exception_approved")
                )
            else:
                icu_stay_id = getattr(handoff_res, "id", None)
                handoff_adm_id = getattr(handoff_res, "admission_id", None)
                has_valid_bed = bool(getattr(handoff_res, "current_bed_id", None)) or bool(
                    getattr(handoff_res, "bed_exception_approved", False)
                )
            if (
                not icu_stay_id
                or not has_valid_bed
                or (handoff_adm_id is not None and str(handoff_adm_id) != str(surgery.admission_id))
            ):
                raise NextCareApiError(
                    code="ICU_HANDOFF_DEFERRED",
                    message="FR-ICU postoperative handoff did not produce an active ICU stay with verified bed allocation.",
                    status_code=424,
                )

        if surgery.admission_id is not None:
            ipd_num, _, _ = allocate_sequence_number(
                "IPD_PROGRESS_NOTE", default_prefix="IPDN", default_padding=6
            )
            AdmissionProgressNote.objects.create(
                note_number=ipd_num,
                admission=surgery.admission,
                patient=surgery.patient,
                encounter=surgery.encounter,
                note_type=IpdProgressNoteType.PROCEDURE_NOTE,
                recorded_at=now,
                subjective=f"PACU Discharge {rec.recovery_number} ({surgery.surgery_number})",
                assessment=f"PACU disposition: {disposition}",
                plan=rec.recovery_notes or "Continue post-op ward monitoring",
                author=ctx.user,
                author_role_code=ctx.role_code,
                is_finalized=True,
            )

        surgery.status = OtSurgeryStatus.COMPLETED
        surgery.version += 1
        surgery.updated_by = ctx.user
        surgery.save()

        snapshot: dict[str, Any] = {"status": surgery.status, "disposition": disposition}
        if icu_stay_id is not None:
            snapshot["icu_stay_id"] = str(icu_stay_id)
        record_audit_event(
            request=request,
            actor_user=ctx.user,
            actor_role_code=ctx.role_code,
            action="ot.recovery_discharged",
            module_code="FR-OT",
            resource_type="OtSurgery",
            resource_id=surgery.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot=snapshot,
        )
    loaded = _surgery_prefetched_qs(ctx.hospital.id).get(id=surgery.id)
    return OtSurgeryDetailSerializer(loaded).data


def cancel_surgery(
    request,
    surgery_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    from .serializers import OtSurgeryDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "surgery", PermissionAction.CANCEL)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors (R-03) or administration (R-01) may cancel OT surgery.")

    reason = validated_data["reason"].strip()
    if not reason:
        raise ValidationError({"reason": ["Cancellation reason is required."]})

    lease = acquire_idempotency_lease(
        scope=f"FR-OT:cancel:{preview.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256({"surgery_id": str(preview.id), "reason": reason}),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
                id=preview.id, hospital=ctx.hospital
            )
            if surgery.status not in (
                OtSurgeryStatus.SCHEDULED,
                OtSurgeryStatus.PREOP_READY,
                OtSurgeryStatus.POSTPONED,
            ):
                raise NextCareApiError(
                    code="CANNOT_CANCEL_ACTIVE_OR_COMPLETED_SURGERY",
                    message=f"Surgery {surgery.surgery_number} cannot be cancelled in '{surgery.status}' state.",
                    status_code=409,
                )
            surgery.status = OtSurgeryStatus.CANCELLED
            surgery.cancellation_reason = reason
            surgery.cancelled_at = now
            surgery.cancelled_by = ctx.user
            surgery.version += 1
            surgery.updated_by = ctx.user
            surgery.save()

            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="ot.surgery_cancelled",
                module_code="FR-OT",
                resource_type="OtSurgery",
                resource_id=surgery.id,
                outcome=AuditOutcome.SUCCESS,
                reason=reason,
                after_snapshot={"status": surgery.status},
            )
            transaction.on_commit(
                lambda s_id=surgery.id, s_ver=surgery.version, s_st=surgery.status, d_id=surgery.department_id: (
                    _safe_emit_ot_realtime(
                        workspace_slug="operation-theatre",
                        event_type="ot.surgery.updated",
                        resource_type="ot_surgery",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _surgery_prefetched_qs(ctx.hospital.id).get(id=surgery.id)
            body = OtSurgeryDetailSerializer(loaded).data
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


def reschedule_surgery(
    request,
    surgery_id_raw: str,
    validated_data: dict[str, Any],
    *,
    raw_idempotency_key: str | None,
) -> tuple[int, dict[str, Any]]:
    from .serializers import OtSurgeryDetailSerializer

    idempotency_key = validate_idempotency_key(raw_idempotency_key)
    ctx, preview = get_authorized_ot_surgery(
        request,
        surgery_id_raw,
        required_permissions=[("FR-OT", "surgery", PermissionAction.UPDATE)],
    )
    if ctx.role_code not in CLINICAL_DECISION_ROLES:
        raise PermissionDenied("Only authorized doctors (R-03) or administration (R-01) may reschedule OT surgery.")

    start_at = validated_data["scheduled_start_at"]
    end_at = validated_data["scheduled_end_at"]
    if end_at <= start_at:
        raise ValidationError({"scheduled_end_at": ["scheduled_end_at must be after scheduled_start_at."]})

    lease = acquire_idempotency_lease(
        scope=f"FR-OT:reschedule:{preview.id}",
        actor_user=ctx.user,
        idempotency_key=idempotency_key,
        request_sha256=compute_request_sha256(
            {
                "surgery_id": str(preview.id),
                "ot_room_id": str(validated_data.get("ot_room_id") or preview.ot_room_id),
                "start": start_at.isoformat(),
                "end": end_at.isoformat(),
            }
        ),
    )
    if lease.outcome == "replay":
        return 200, lease.cached_body or {}

    corr_id = getattr(request, "request_id", None) or uuid.uuid4()
    now = timezone.now()
    try:
        with transaction.atomic():
            surgery = OtSurgery.objects.select_for_update(of=("self",)).get(
                id=preview.id, hospital=ctx.hospital
            )
            if surgery.status not in (
                OtSurgeryStatus.SCHEDULED,
                OtSurgeryStatus.PREOP_READY,
                OtSurgeryStatus.POSTPONED,
            ):
                raise NextCareApiError(
                    code="CANNOT_RESCHEDULE_SURGERY",
                    message=f"Surgery {surgery.surgery_number} cannot be rescheduled in '{surgery.status}' state.",
                    status_code=409,
                )

            target_room_id = validated_data.get("ot_room_id") or surgery.ot_room_id
            ot_room = OtRoom.objects.select_for_update(of=("self",)).filter(
                id=target_room_id, hospital=ctx.hospital
            ).first()
            if ot_room is None:
                raise NextCareApiError(
                    code="RESOURCE_NOT_FOUND", message="OT room not found.", status_code=404
                )
            if not ot_room.is_active or ot_room.status == OtRoomStatus.OUT_OF_SERVICE:
                raise NextCareApiError(
                    code="OT_ROOM_UNAVAILABLE",
                    message=f"OT room {ot_room.room_code} is unavailable.",
                    status_code=409,
                )

            _validate_slot_conflicts(
                hospital_id=ctx.hospital.id,
                ot_room_id=ot_room.id,
                primary_surgeon_id=surgery.primary_surgeon_id,
                anaesthetist_id=surgery.anaesthetist_id,
                start_at=start_at,
                end_at=end_at,
                exclude_surgery_id=surgery.id,
            )
            try:
                with transaction.atomic():
                    surgery.ot_room = ot_room
                    surgery.department = ot_room.department
                    surgery.scheduled_start_at = start_at
                    surgery.scheduled_end_at = end_at
                    if surgery.status == OtSurgeryStatus.POSTPONED:
                        surgery.status = OtSurgeryStatus.SCHEDULED
                        _try_advance_preop_ready(surgery)
                    surgery.version += 1
                    surgery.updated_by = ctx.user
                    surgery.save()
            except IntegrityError as exc:
                raise NextCareApiError(
                    code="OT_SCHEDULE_CONFLICT",
                    message="New OT slot overlaps an active surgical booking.",
                    status_code=409,
                ) from exc

            record_audit_event(
                request=request,
                actor_user=ctx.user,
                actor_role_code=ctx.role_code,
                action="ot.surgery_rescheduled",
                module_code="FR-OT",
                resource_type="OtSurgery",
                resource_id=surgery.id,
                outcome=AuditOutcome.SUCCESS,
                reason=(validated_data.get("reason") or "").strip(),
                after_snapshot={
                    "ot_room_code": ot_room.room_code,
                    "scheduled_start_at": start_at.isoformat(),
                },
            )
            transaction.on_commit(
                lambda s_id=surgery.id, s_ver=surgery.version, s_st=surgery.status, d_id=surgery.department_id: (
                    _safe_emit_ot_realtime(
                        workspace_slug="operation-theatre",
                        event_type="ot.surgery.updated",
                        resource_type="ot_surgery",
                        resource_id=s_id,
                        version=s_ver,
                        status_value=s_st,
                        department_id=d_id,
                        correlation_id=corr_id,
                        occurred_at=now,
                    )
                )
            )
            loaded = _surgery_prefetched_qs(ctx.hospital.id).get(id=surgery.id)
            body = OtSurgeryDetailSerializer(loaded).data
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
