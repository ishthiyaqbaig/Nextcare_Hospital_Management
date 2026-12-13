"""Typed programmatic & event integration contracts for IPD, Nursing, ER, and Housekeeping (FR-HSK)."""

import uuid
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.administration.services import allocate_sequence_number
from apps.common.exceptions import NextCareApiError
from apps.integration.models import InboxStatus, IntegrationInbox, IntegrationOutbox

from .models import (
    ACTIVE_RESERVATION_OR_ALLOCATION_STATUSES,
    AllocationSourceContext,
    Bed,
    BedAllocation,
    BedAllocationStatus,
    BedEventType,
    BedStatus,
    BedTransferHistory,
)


def list_available_beds_for_ward(
    *,
    hospital_id: uuid.UUID,
    ward_id: uuid.UUID | None = None,
    ward_type: str | None = None,
    require_isolation: bool = False,
):
    """Return strictly clean, active, available beds ready for IPD/ER/Nursing consumption."""
    qs = Bed.objects.select_related("ward", "room", "daily_charge_service").filter(
        hospital_id=hospital_id,
        is_active=True,
        room__is_active=True,
        ward__is_active=True,
        is_clean=True,
        status=BedStatus.AVAILABLE,
    )
    if ward_id is not None:
        qs = qs.filter(ward_id=ward_id)
    if ward_type:
        qs = qs.filter(ward__ward_type=ward_type)
    if require_isolation:
        qs = qs.filter(is_isolation_bed=True)
    return qs.order_by("ward__name", "room__room_number", "bed_code")


def allocate_bed_for_admission(
    *,
    hospital_id: uuid.UUID,
    bed_id: uuid.UUID,
    patient,
    admission_id: uuid.UUID | None = None,
    encounter=None,
    admission_recommendation=None,
    actor_user,
    source_context: str | None = None,
    isolation_precaution: bool = False,
    notes: str = "",
    correlation_id: uuid.UUID,
) -> tuple[Bed, BedAllocation]:
    """Atomically allocate (or confirm reservation on) a clean bed inside an active transaction."""
    from .services import (
        _assert_bed_allocatable_clean,
        _emit_bed_outbox_allocation_changed,
        _safe_emit_bed_realtime,
        _try_notify_bed_event,
    )

    now = timezone.now()
    bed = (
        Bed.objects.select_for_update(of=("self",))
        .select_related("ward", "ward__department", "room", "daily_charge_service")
        .filter(id=bed_id, hospital_id=hospital_id)
        .first()
    )
    if bed is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="Selected bed was not found.", status_code=404
        )

    existing_pat = (
        BedAllocation.objects.select_for_update(of=("self",))
        .filter(
            patient=patient,
            allocation_status__in=list(ACTIVE_RESERVATION_OR_ALLOCATION_STATUSES),
        )
        .exclude(bed=bed, allocation_status=BedAllocationStatus.RESERVED)
        .first()
    )
    if existing_pat is not None:
        raise NextCareApiError(
            code="PATIENT_ALREADY_ALLOCATED",
            message=f"Patient already holds bed {existing_pat.bed.bed_code}.",
            status_code=409,
        )

    existing_on_bed = (
        BedAllocation.objects.select_for_update(of=("self",))
        .filter(
            bed=bed,
            allocation_status__in=list(ACTIVE_RESERVATION_OR_ALLOCATION_STATUSES),
        )
        .first()
    )
    if existing_on_bed is not None:
        if (
            existing_on_bed.allocation_status == BedAllocationStatus.RESERVED
            and existing_on_bed.patient_id == patient.id
            and existing_on_bed.admission_id in (None, admission_id)
            and bed.is_clean
        ):
            alloc = existing_on_bed
            prev_status = bed.status
            alloc.allocation_status = BedAllocationStatus.ACTIVE
            alloc.allocated_at = now
            alloc.admission_id = admission_id
            alloc.encounter = encounter or alloc.encounter
            alloc.admission_recommendation = (
                admission_recommendation or alloc.admission_recommendation
            )
            alloc.isolation_precaution = bool(isolation_precaution)
            if notes:
                alloc.notes = notes
            alloc.allocated_by = actor_user
            alloc.save()
        else:
            raise NextCareApiError(
                code="BED_ALREADY_ALLOCATED",
                message=f"Bed {bed.bed_code} already has an active allocation or reservation.",
                status_code=409,
            )
    else:
        _assert_bed_allocatable_clean(bed)
        if bed.status != BedStatus.AVAILABLE:
            raise NextCareApiError(
                code="BED_NOT_ALLOCATABLE",
                message=f"Bed {bed.bed_code} is unavailable (status '{bed.status}').",
                status_code=409,
            )
        alloc_num, _, _ = allocate_sequence_number(
            "BED_ALLOCATION", default_prefix="BED", default_padding=6
        )
        alloc = BedAllocation.objects.create(
            allocation_number=alloc_num,
            hospital_id=hospital_id,
            bed=bed,
            patient=patient,
            admission_id=admission_id,
            admission_recommendation=admission_recommendation,
            encounter=encounter,
            source_context=source_context or AllocationSourceContext.IPD_ADMISSION,
            allocation_status=BedAllocationStatus.ACTIVE,
            allocated_at=now,
            isolation_precaution=bool(isolation_precaution),
            notes=notes,
            allocated_by=actor_user,
            created_by=actor_user,
        )
        prev_status = bed.status

    trf_num, _, _ = allocate_sequence_number(
        "BED_TRANSFER", default_prefix="TRF", default_padding=6
    )
    bed.status = BedStatus.OCCUPIED
    bed.version += 1
    bed.updated_by = actor_user
    bed.save(update_fields=["status", "version", "updated_by", "updated_at"])

    BedTransferHistory.objects.create(
        transfer_number=trf_num,
        hospital_id=hospital_id,
        patient=patient,
        admission_id=admission_id,
        to_allocation=alloc,
        to_bed=bed,
        event_type=BedEventType.ALLOCATED,
        from_status=prev_status,
        to_status=bed.status,
        reason=notes or "IPD Admission bed allocation",
        performed_by=actor_user,
        occurred_at=now,
    )
    _emit_bed_outbox_allocation_changed(
        event_action="allocated",
        allocation=alloc,
        bed=bed,
        from_bed_id=None,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    for target_ws in ("ipd", "nursing"):
        _try_notify_bed_event(
            workspace_slug=target_ws,
            event_type="bed.allocated",
            event_key=f"bed-ipd-alloc-{alloc.id}-v{bed.version}-{target_ws}",
            title=f"Bed {bed.bed_code} allocated",
            message=f"Bed {bed.bed_code} in {bed.ward.name} allocated to IPD admission.",
            resource_type="bed_allocation",
            resource_id=alloc.id,
            department_id=bed.ward.department_id,
            correlation_id=correlation_id,
            created_by=actor_user,
        )
    transaction.on_commit(
        lambda b_id=bed.id, b_ver=bed.version, b_st=bed.status, d_id=bed.ward.department_id: (
            _safe_emit_bed_realtime(
                workspace_slug="ipd",
                event_type="bed.status_changed",
                resource_type="bed",
                resource_id=b_id,
                version=b_ver,
                status_value=b_st,
                department_id=d_id,
                correlation_id=correlation_id,
                occurred_at=now,
            )
        )
    )
    return bed, alloc


def transfer_bed_for_admission(
    *,
    hospital_id: uuid.UUID,
    from_bed_id: uuid.UUID,
    to_bed_id: uuid.UUID,
    admission_id: uuid.UUID,
    patient,
    actor_user,
    reason: str,
    isolation_precaution: bool | None = None,
    notes: str = "",
    correlation_id: uuid.UUID,
) -> tuple[Bed, Bed, BedAllocation]:
    """Atomically transfer an active inpatient from one bed to a clean available bed."""
    from .services import (
        _assert_bed_allocatable_clean,
        _emit_bed_outbox_allocation_changed,
        _emit_bed_outbox_cleaning_requested,
        _safe_emit_bed_realtime,
        _try_notify_bed_event,
    )

    if from_bed_id == to_bed_id:
        raise NextCareApiError(
            code="SAME_BED_TRANSFER",
            message="Source and destination beds must differ.",
            status_code=400,
        )

    now = timezone.now()
    ordered_ids = sorted([from_bed_id, to_bed_id], key=str)
    locked = {
        b.id: b
        for b in Bed.objects.select_for_update(of=("self",))
        .select_related("ward", "ward__department", "room", "daily_charge_service")
        .filter(hospital_id=hospital_id, id__in=ordered_ids)
        .order_by("id")
    }
    from_bed = locked.get(from_bed_id)
    to_bed = locked.get(to_bed_id)
    if from_bed is None or to_bed is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Source or destination bed was not found.",
            status_code=404,
        )

    active_from = (
        BedAllocation.objects.select_for_update(of=("self",))
        .select_related("patient", "encounter", "admission_recommendation")
        .filter(
            bed=from_bed,
            admission_id=admission_id,
            patient=patient,
            allocation_status=BedAllocationStatus.ACTIVE,
        )
        .first()
    )
    if active_from is None or from_bed.status != BedStatus.OCCUPIED:
        raise NextCareApiError(
            code="SOURCE_BED_NOT_OCCUPIED",
            message=f"Bed {from_bed.bed_code} is not actively occupied by this patient.",
            status_code=409,
        )

    _assert_bed_allocatable_clean(to_bed)
    existing_to = (
        BedAllocation.objects.select_for_update(of=("self",))
        .filter(
            bed=to_bed,
            allocation_status__in=list(ACTIVE_RESERVATION_OR_ALLOCATION_STATUSES),
        )
        .first()
    )
    if to_bed.status != BedStatus.AVAILABLE or existing_to is not None:
        raise NextCareApiError(
            code="TARGET_BED_NOT_AVAILABLE",
            message=f"Destination bed {to_bed.bed_code} is unavailable (status '{to_bed.status}').",
            status_code=409,
        )

    active_from.allocation_status = BedAllocationStatus.TRANSFERRED_OUT
    active_from.released_at = now
    active_from.release_reason = f"Transferred to {to_bed.bed_code}: {reason}"
    active_from.released_by = actor_user
    active_from.save()

    from_bed.status = BedStatus.CLEANING_REQUIRED
    from_bed.is_clean = False
    from_bed.status_reason = f"Cleaning required after IPD transfer ({patient.uhid})"
    from_bed.version += 1
    from_bed.updated_by = actor_user
    from_bed.save(
        update_fields=["status", "is_clean", "status_reason", "version", "updated_by", "updated_at"]
    )

    alloc_num, _, _ = allocate_sequence_number(
        "BED_ALLOCATION", default_prefix="BED", default_padding=6
    )
    trf_num, _, _ = allocate_sequence_number(
        "BED_TRANSFER", default_prefix="TRF", default_padding=6
    )
    iso_prec = (
        bool(isolation_precaution)
        if isolation_precaution is not None
        else active_from.isolation_precaution
    )
    new_alloc = BedAllocation.objects.create(
        allocation_number=alloc_num,
        hospital_id=hospital_id,
        bed=to_bed,
        patient=patient,
        admission_id=admission_id,
        admission_recommendation=active_from.admission_recommendation,
        encounter=active_from.encounter,
        source_context=AllocationSourceContext.DIRECT_TRANSFER,
        allocation_status=BedAllocationStatus.ACTIVE,
        allocated_at=now,
        isolation_precaution=iso_prec,
        notes=notes or reason,
        allocated_by=actor_user,
        created_by=actor_user,
    )

    prev_to_status = to_bed.status
    to_bed.status = BedStatus.OCCUPIED
    to_bed.version += 1
    to_bed.updated_by = actor_user
    to_bed.save(update_fields=["status", "version", "updated_by", "updated_at"])

    BedTransferHistory.objects.create(
        transfer_number=trf_num,
        hospital_id=hospital_id,
        patient=patient,
        admission_id=admission_id,
        from_allocation=active_from,
        to_allocation=new_alloc,
        from_bed=from_bed,
        to_bed=to_bed,
        event_type=BedEventType.TRANSFERRED,
        from_status=prev_to_status,
        to_status=to_bed.status,
        reason=reason,
        performed_by=actor_user,
        occurred_at=now,
    )
    _emit_bed_outbox_allocation_changed(
        event_action="transferred",
        allocation=new_alloc,
        bed=to_bed,
        from_bed_id=from_bed.id,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    _emit_bed_outbox_cleaning_requested(
        bed=from_bed,
        trigger_reason="transfer",
        reason_notes=reason,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    for target_ws in ("ipd", "nursing"):
        _try_notify_bed_event(
            workspace_slug=target_ws,
            event_type="bed.cleaning_requested",
            event_key=f"bed-ipd-trf-clean-{from_bed.id}-v{from_bed.version}-{target_ws}",
            title=f"Cleaning required for {from_bed.bed_code}",
            message=f"Patient transferred from {from_bed.bed_code} to {to_bed.bed_code}; cleaning required.",
            resource_type="bed",
            resource_id=from_bed.id,
            department_id=from_bed.ward.department_id,
            correlation_id=correlation_id,
            created_by=actor_user,
        )
    transaction.on_commit(
        lambda fb_id=from_bed.id, fb_ver=from_bed.version, fb_st=from_bed.status, fd_id=from_bed.ward.department_id, tb_id=to_bed.id, tb_ver=to_bed.version, tb_st=to_bed.status, td_id=to_bed.ward.department_id: (
            _safe_emit_bed_realtime(
                workspace_slug="ipd",
                event_type="bed.status_changed",
                resource_type="bed",
                resource_id=fb_id,
                version=fb_ver,
                status_value=fb_st,
                department_id=fd_id,
                correlation_id=correlation_id,
                occurred_at=now,
            ),
            _safe_emit_bed_realtime(
                workspace_slug="ipd",
                event_type="bed.status_changed",
                resource_type="bed",
                resource_id=tb_id,
                version=tb_ver,
                status_value=tb_st,
                department_id=td_id,
                correlation_id=correlation_id,
                occurred_at=now,
            ),
        )
    )
    return from_bed, to_bed, new_alloc


def release_bed_for_discharge(
    *,
    hospital_id: uuid.UUID,
    bed_id: uuid.UUID,
    allocation_id: uuid.UUID,
    admission_id: uuid.UUID | None = None,
    actor_user,
    reason: str,
    correlation_id: uuid.UUID,
) -> tuple[Bed, BedAllocation]:
    """Release an inpatient's occupied bed on discharge into cleaning_required (unclean) state."""
    from .services import (
        _emit_bed_outbox_allocation_changed,
        _emit_bed_outbox_cleaning_requested,
        _safe_emit_bed_realtime,
        _try_notify_bed_event,
    )

    now = timezone.now()
    bed = (
        Bed.objects.select_for_update(of=("self",))
        .select_related("ward", "ward__department", "room", "daily_charge_service")
        .filter(id=bed_id, hospital_id=hospital_id)
        .first()
    )
    if bed is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="Bed was not found.", status_code=404
        )
    alloc = (
        BedAllocation.objects.select_for_update(of=("self",))
        .select_related("patient")
        .filter(
            id=allocation_id, bed=bed, admission_id=admission_id,
            allocation_status=BedAllocationStatus.ACTIVE,
        )
        .first()
    )
    if alloc is None:
        raise NextCareApiError(
            code="NO_ACTIVE_BED_ALLOCATION",
            message=f"Bed {bed.bed_code} has no active allocation to release.",
            status_code=409,
        )

    prev_status = bed.status
    alloc.allocation_status = BedAllocationStatus.RELEASED
    alloc.released_at = now
    alloc.release_reason = reason
    alloc.released_by = actor_user
    alloc.save()

    bed.status = BedStatus.CLEANING_REQUIRED
    bed.is_clean = False
    bed.status_reason = reason[:300] or "Post-discharge cleaning required"
    bed.version += 1
    bed.updated_by = actor_user
    bed.save(
        update_fields=["status", "is_clean", "status_reason", "version", "updated_by", "updated_at"]
    )

    trf_num, _, _ = allocate_sequence_number(
        "BED_TRANSFER", default_prefix="TRF", default_padding=6
    )
    BedTransferHistory.objects.create(
        transfer_number=trf_num,
        hospital_id=hospital_id,
        patient=alloc.patient,
        admission_id=alloc.admission_id,
        from_allocation=alloc,
        from_bed=bed,
        event_type=BedEventType.RELEASED,
        from_status=prev_status,
        to_status=bed.status,
        reason=reason,
        performed_by=actor_user,
        occurred_at=now,
    )
    _emit_bed_outbox_allocation_changed(
        event_action="released",
        allocation=alloc,
        bed=bed,
        from_bed_id=bed.id,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    _emit_bed_outbox_cleaning_requested(
        bed=bed,
        trigger_reason="release",
        reason_notes=reason,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    for target_ws in ("ipd", "nursing"):
        _try_notify_bed_event(
            workspace_slug=target_ws,
            event_type="bed.released",
            event_key=f"bed-ipd-rel-{alloc.id}-v{bed.version}-{target_ws}",
            title=f"Bed {bed.bed_code} released",
            message=f"Bed {bed.bed_code} released on discharge.",
            resource_type="bed",
            resource_id=bed.id,
            department_id=bed.ward.department_id,
            correlation_id=correlation_id,
            created_by=actor_user,
        )
        _try_notify_bed_event(
            workspace_slug=target_ws,
            event_type="bed.cleaning_requested",
            event_key=f"bed-ipd-rel-clean-{alloc.id}-v{bed.version}-{target_ws}",
            title=f"Cleaning required for {bed.bed_code}",
            message=f"Bed {bed.bed_code} released on discharge and marked cleaning_required.",
            resource_type="bed",
            resource_id=bed.id,
            department_id=bed.ward.department_id,
            correlation_id=correlation_id,
            created_by=actor_user,
        )
    transaction.on_commit(
        lambda b_id=bed.id, b_ver=bed.version, b_st=bed.status, d_id=bed.ward.department_id: (
            _safe_emit_bed_realtime(
                workspace_slug="ipd",
                event_type="bed.status_changed",
                resource_type="bed",
                resource_id=b_id,
                version=b_ver,
                status_value=b_st,
                department_id=d_id,
                correlation_id=correlation_id,
                occurred_at=now,
            )
        )
    )
    return bed, alloc


def consume_housekeeping_cleaning_completed_event(
    *, payload: dict[str, Any], actor_user=None
) -> dict[str, Any]:
    """Idempotent IntegrationInbox contract for Developer D FR-HSK (`hsk.bed_cleaning_completed.v1`).

    Marks an unclean bed cleanly `available` + `is_clean=True` only when the bed is
    currently in `cleaning_required` or `cleaning_in_progress`.
    """
    event_id_raw = str(payload.get("event_id") or "").strip()
    bed_id_raw = str(payload.get("bed_id") or "").strip()
    task_id_raw = str(payload.get("cleaning_task_id") or "").strip()
    request_id_raw = str(payload.get("cleaning_request_event_id") or "").strip()
    if (
        not event_id_raw
        or not bed_id_raw
        or not task_id_raw
        or not request_id_raw
        or payload.get("source_module") != "FR-HSK"
        or payload.get("event_type") != "hsk.bed_cleaning_completed.v1"
    ):
        raise ValueError("Payload requires event_id, bed_id, cleaning_task_id, and FR-HSK source.")
    try:
        event_uuid = uuid.UUID(event_id_raw)
        bed_uuid = uuid.UUID(bed_id_raw)
        task_uuid = uuid.UUID(task_id_raw)
        request_uuid = uuid.UUID(request_id_raw)
    except (AttributeError, TypeError, ValueError) as exc:
        raise NextCareApiError(
            code="INVALID_CLEANING_HANDOFF_ID",
            message="Cleaning completion event identifiers must be valid UUIDs.",
            status_code=400,
        ) from exc

    now = timezone.now()
    with transaction.atomic():
        inbox, created = IntegrationInbox.objects.get_or_create(
            event_id=event_uuid,
            consumer_name="beds.housekeeping_cleaning_completed",
            defaults={
                "event_type": "hsk.bed_cleaning_completed.v1",
                "payload": payload,
                "status": InboxStatus.RECEIVED,
            },
        )
        if not created and inbox.status == InboxStatus.PROCESSED:
            if inbox.payload != payload:
                raise ValueError("Event identity was replayed with a different payload.")
            bed = Bed.objects.get(id=bed_uuid)
            return {"outcome": "already_processed", "bed_id": str(bed.id), "status": bed.status}

        bed = Bed.objects.select_for_update(of=("self",)).filter(id=bed_uuid).first()
        if bed is None:
            inbox.status = InboxStatus.REJECTED
            inbox.reason_code = "bed_not_found"
            inbox.failure_reason = f"Bed {bed_uuid} not found."
            inbox.attempt_count += 1
            inbox.last_attempt_at = now
            inbox.save(
                update_fields=[
                    "status",
                    "reason_code",
                    "failure_reason",
                    "attempt_count",
                    "last_attempt_at",
                ]
            )
            return {"outcome": "rejected", "reason": "bed_not_found"}

        if bed.status not in (
            BedStatus.CLEANING_REQUIRED,
            BedStatus.CLEANING_IN_PROGRESS,
        ):
            inbox.status = InboxStatus.REJECTED
            inbox.reason_code = "invalid_bed_state"
            inbox.failure_reason = (
                f"Bed {bed.bed_code} is in '{bed.status}', expected cleaning state."
            )
            inbox.attempt_count += 1
            inbox.last_attempt_at = now
            inbox.save(
                update_fields=[
                    "status",
                    "reason_code",
                    "failure_reason",
                    "attempt_count",
                    "last_attempt_at",
                ]
            )
            return {"outcome": "rejected", "reason": "invalid_bed_state", "status": bed.status}

        current_request_id = bed.cleaning_request_event_id
        if current_request_id is None:
            # Recover a legacy request identity from the persisted outbox event.
            legacy_request = (
                IntegrationOutbox.objects.filter(
                    event_type="bed.cleaning_requested.v1",
                    aggregate_id=bed.id,
                )
                .order_by("-occurred_at", "-id")
                .first()
            )
            if legacy_request is not None:
                raw_id = (legacy_request.payload or {}).get("event_id")
                try:
                    current_request_id = uuid.UUID(str(raw_id))
                except (TypeError, ValueError):
                    current_request_id = None

        from apps.housekeeping.models import BedCleaningStatus, CleaningTask, TaskStatus

        task = (
            CleaningTask.objects.select_for_update()
            .select_related("department")
            .filter(
                id=task_uuid,
                external_bed_id=bed.id,
                source_event_id=str(request_uuid),
            )
            .first()
        )
        if (
            task is None
            or task.status != TaskStatus.VERIFIED
            or task.bed_readiness_status != BedCleaningStatus.CLEANING_VERIFIED
            or task.verified_at is None
            or task.verified_by_id is None
            or task.department.hospital_id != bed.hospital_id
            or (bed.ward_id and task.department_id != bed.ward.department_id)
            or current_request_id != request_uuid
            or actor_user is None
            or task.verified_by_id != actor_user.id
            or payload.get("verified_at") != task.verified_at.isoformat()
        ):
            inbox.status = InboxStatus.REJECTED
            inbox.reason_code = "approved_cleaning_task_required"
            inbox.failure_reason = "A matching, in-scope, approved HSK task and verifier are required."
            inbox.attempt_count += 1
            inbox.last_attempt_at = now
            inbox.save(update_fields=["status", "reason_code", "failure_reason", "attempt_count", "last_attempt_at"])
            return {"outcome": "rejected", "reason": "approved_cleaning_task_required", "status": bed.status}

        prev_status = bed.status
        bed.status = BedStatus.AVAILABLE
        bed.is_clean = True
        bed.last_cleaned_at = now
        if actor_user is not None:
            bed.last_cleaned_by = actor_user
            bed.updated_by = actor_user
        bed.status_reason = ""
        bed.version += 1
        bed.save()

        if actor_user is not None:
            from apps.administration.services import allocate_sequence_number

            trf_num, _, _ = allocate_sequence_number(
                "BED_TRANSFER", default_prefix="TRF", default_padding=6
            )
            BedTransferHistory.objects.create(
                transfer_number=trf_num,
                hospital_id=bed.hospital_id,
                from_bed=bed,
                to_bed=bed,
                event_type=BedEventType.CLEANING_COMPLETED,
                from_status=prev_status,
                to_status=bed.status,
                reason=str(payload.get("notes") or "Housekeeping cleaning verified via FR-HSK"),
                performed_by=actor_user,
                occurred_at=now,
            )

        inbox.status = InboxStatus.PROCESSED
        inbox.processed_at = now
        inbox.attempt_count += 1
        inbox.last_attempt_at = now
        inbox.reason_code = ""
        inbox.failure_reason = ""
        inbox.save(
            update_fields=[
                "status",
                "processed_at",
                "attempt_count",
                "last_attempt_at",
                "reason_code",
                "failure_reason",
            ]
        )
        return {"outcome": "processed", "bed_id": str(bed.id), "status": bed.status}
