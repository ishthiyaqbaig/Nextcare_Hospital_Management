import uuid
from datetime import timedelta
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.administration.services import allocate_sequence_number
from apps.attendance.models import ShiftAssignment, ShiftAssignmentStatus
from apps.common.audit import record_audit_event
from apps.hr.models import Employee

from .models import (
    AreaType,
    BedCleaningStatus,
    CleaningCategory,
    CleaningChecklist,
    CleaningChecklistItem,
    CleaningSchedule,
    CleaningTask,
    CleaningTaskStatusHistory,
    HousekeepingIncident,
    IncidentStatus,
    LaundryBatch,
    LaundryBatchStatus,
    LinenCollection,
    LinenDamageLossRecord,
    LinenDistribution,
    LinenItem,
    LinenLossType,
    ScheduleFrequency,
    TaskSource,
    TaskStatus,
)

ALLOWED_TASK_TRANSITIONS: dict[str, set[str]] = {
    TaskStatus.PENDING: {TaskStatus.ASSIGNED, TaskStatus.CANCELLED},
    TaskStatus.ASSIGNED: {
        TaskStatus.ACCEPTED,
        TaskStatus.IN_PROGRESS,
        TaskStatus.ASSIGNED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.ACCEPTED: {TaskStatus.IN_PROGRESS, TaskStatus.ASSIGNED, TaskStatus.CANCELLED},
    TaskStatus.IN_PROGRESS: {
        TaskStatus.COMPLETED,
        TaskStatus.VERIFICATION_PENDING,
        TaskStatus.CANCELLED,
    },
    TaskStatus.COMPLETED: {
        TaskStatus.VERIFICATION_PENDING,
        TaskStatus.VERIFIED,
        TaskStatus.REJECTED,
    },
    TaskStatus.VERIFICATION_PENDING: {TaskStatus.VERIFIED, TaskStatus.REJECTED},
    TaskStatus.REJECTED: {TaskStatus.REOPENED, TaskStatus.ASSIGNED, TaskStatus.CANCELLED},
    TaskStatus.REOPENED: {
        TaskStatus.ASSIGNED,
        TaskStatus.IN_PROGRESS,
        TaskStatus.CANCELLED,
    },
    TaskStatus.VERIFIED: set(),
    TaskStatus.CANCELLED: set(),
}

ALLOWED_BATCH_TRANSITIONS: dict[str, set[str]] = {
    LaundryBatchStatus.COLLECTED: {LaundryBatchStatus.RECEIVED, LaundryBatchStatus.REJECTED},
    LaundryBatchStatus.RECEIVED: {LaundryBatchStatus.SORTING, LaundryBatchStatus.REJECTED},
    LaundryBatchStatus.SORTING: {LaundryBatchStatus.WASHING, LaundryBatchStatus.REJECTED},
    LaundryBatchStatus.WASHING: {LaundryBatchStatus.DRYING, LaundryBatchStatus.REJECTED},
    LaundryBatchStatus.DRYING: {LaundryBatchStatus.INSPECTION, LaundryBatchStatus.REJECTED},
    LaundryBatchStatus.INSPECTION: {
        LaundryBatchStatus.READY_FOR_DISTRIBUTION,
        LaundryBatchStatus.REJECTED,
    },
    LaundryBatchStatus.READY_FOR_DISTRIBUTION: {LaundryBatchStatus.DISPATCHED},
    LaundryBatchStatus.DISPATCHED: set(),
    LaundryBatchStatus.REJECTED: set(),
}


def _full_clean_drf(instance) -> None:
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        raise ValidationError(detail) from exc


def _assert_active_employee(employee: Employee | None) -> None:
    if employee is not None and (not employee.is_active or employee.separation_date is not None):
        raise ValidationError({"assigned_employee": "Assigned employee must be active."})


def _employee_has_active_shift(employee: Employee, on_dt) -> bool:
    on_date = on_dt.date() if hasattr(on_dt, "date") else on_dt
    return (
        ShiftAssignment.objects.filter(
            employee=employee,
            status=ShiftAssignmentStatus.ACTIVE,
            is_active=True,
            effective_from__lte=on_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=on_date))
        .exists()
    )


def create_cleaning_category(*, request, validated_data: dict) -> CleaningCategory:
    actor = request.user
    with transaction.atomic():
        cat = CleaningCategory(**validated_data, created_by_id=actor.id, updated_by_id=actor.id)
        _full_clean_drf(cat)
        cat.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.category.created",
            module_code="FR-HSK",
            resource_type="CleaningCategory",
            resource_id=cat.id,
            after_snapshot={"code": cat.code, "name": cat.name},
        )
    return cat


def create_checklist_with_items(
    *, request, validated_data: dict, items_data: list[dict]
) -> CleaningChecklist:
    actor = request.user
    with transaction.atomic():
        checklist = CleaningChecklist(
            **validated_data, created_by_id=actor.id, updated_by_id=actor.id
        )
        _full_clean_drf(checklist)
        checklist.save()
        for idx, item in enumerate(items_data, start=1):
            ci = CleaningChecklistItem(
                checklist=checklist,
                sequence=item.get("sequence", idx),
                description=item["description"],
                is_mandatory=item.get("is_mandatory", True),
                requires_verification=item.get("requires_verification", True),
                created_by_id=actor.id,
                updated_by_id=actor.id,
            )
            _full_clean_drf(ci)
            ci.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.checklist.created",
            module_code="FR-HSK",
            resource_type="CleaningChecklist",
            resource_id=checklist.id,
            after_snapshot={"code": checklist.code, "items_count": len(items_data)},
        )
    return checklist


def create_cleaning_schedule(*, request, validated_data: dict) -> CleaningSchedule:
    actor = request.user
    with transaction.atomic():
        _assert_active_employee(validated_data.get("default_assignee"))
        sched = CleaningSchedule(**validated_data, created_by_id=actor.id, updated_by_id=actor.id)
        _full_clean_drf(sched)
        sched.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.schedule.created",
            module_code="FR-HSK",
            resource_type="CleaningSchedule",
            resource_id=sched.id,
            after_snapshot={"title": sched.title, "frequency": sched.frequency},
        )
    return sched


def create_cleaning_task(*, request, validated_data: dict) -> tuple[CleaningTask, bool]:
    """Create a cleaning task, deduplicating external discharge/transfer events via source_event_id."""
    actor = request.user
    source_event_id = (validated_data.get("source_event_id") or "").strip()
    if source_event_id:
        existing = CleaningTask.objects.filter(source_event_id=source_event_id).first()
        if existing is not None:
            return existing, False

    with transaction.atomic():
        if source_event_id:
            existing = (
                CleaningTask.objects.select_for_update()
                .filter(source_event_id=source_event_id)
                .first()
            )
            if existing is not None:
                return existing, False

        _assert_active_employee(validated_data.get("assigned_employee"))
        task_code, _, _ = allocate_sequence_number(
            "HSK_TASK", default_prefix="HSK", default_padding=5
        )
        checklist = validated_data.get("checklist")
        snapshot: list[dict[str, Any]] = []
        if checklist is not None:
            for item in checklist.items.filter(is_active=True).order_by("sequence"):
                snapshot.append(
                    {
                        "item_id": str(item.id),
                        "sequence": item.sequence,
                        "description": item.description,
                        "is_mandatory": item.is_mandatory,
                        "completed": False,
                        "remarks": "",
                    }
                )

        area_type = validated_data.get("area_type", AreaType.WARD)
        source = validated_data.get("source", TaskSource.MANUAL)
        assigned_emp = validated_data.get("assigned_employee")
        initial_status = TaskStatus.ASSIGNED if assigned_emp else TaskStatus.PENDING
        bed_status = (
            BedCleaningStatus.CLEANING_REQUESTED
            if (
                validated_data.get("external_bed_id")
                or area_type in {AreaType.BED, AreaType.ROOM}
                or source in {TaskSource.DISCHARGE, TaskSource.TRANSFER}
            )
            else BedCleaningStatus.NOT_APPLICABLE
        )

        task = CleaningTask(
            task_code=task_code,
            status=initial_status,
            bed_readiness_status=bed_status,
            checklist_snapshot=snapshot,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(task)
        task.save()

        CleaningTaskStatusHistory.objects.create(
            task=task,
            from_status="",
            to_status=initial_status,
            changed_by_id=actor.id,
            assigned_to=assigned_emp,
            remarks=f"Task created ({source})",
        )

        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.task.created",
            module_code="FR-HSK",
            resource_type="CleaningTask",
            resource_id=task.id,
            after_snapshot={
                "task_code": task.task_code,
                "status": task.status,
                "source": task.source,
                "bed_readiness_status": task.bed_readiness_status,
            },
        )
    return task, True


def assign_cleaning_task(
    *,
    request,
    task: CleaningTask,
    assigned_employee: Employee | None = None,
    assigned_team: str = "",
    priority: str | None = None,
    remarks: str = "",
) -> CleaningTask:
    actor = request.user
    with transaction.atomic():
        locked = CleaningTask.objects.select_for_update().get(id=task.id)
        if locked.status in {TaskStatus.VERIFIED, TaskStatus.CANCELLED}:
            raise ValidationError({"status": "Cannot assign a verified or cancelled task."})
        _assert_active_employee(assigned_employee)

        prev_status = locked.status
        if assigned_employee is not None:
            locked.assigned_employee = assigned_employee
        if assigned_team:
            locked.assigned_team = assigned_team
        if priority:
            locked.priority = priority
        if locked.status in {TaskStatus.PENDING, TaskStatus.REOPENED, TaskStatus.REJECTED}:
            locked.status = TaskStatus.ASSIGNED
        if locked.bed_readiness_status == BedCleaningStatus.CLEANING_REQUESTED:
            locked.bed_readiness_status = BedCleaningStatus.CLEANING_PENDING
        locked.updated_by_id = actor.id
        locked.save()

        shift_ok = (
            _employee_has_active_shift(assigned_employee, locked.scheduled_at)
            if assigned_employee
            else None
        )
        CleaningTaskStatusHistory.objects.create(
            task=locked,
            from_status=prev_status,
            to_status=locked.status,
            changed_by_id=actor.id,
            assigned_to=assigned_employee,
            remarks=remarks or (
                "Assigned (active shift verified)" if shift_ok else "Assigned"
            ),
        )
        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.task.assigned",
            module_code="FR-HSK",
            resource_type="CleaningTask",
            resource_id=locked.id,
            after_snapshot={
                "assigned_employee_id": str(assigned_employee.id) if assigned_employee else None,
                "status": locked.status,
            },
        )
    return locked


def transition_cleaning_task(
    *,
    request,
    task: CleaningTask,
    to_status: str,
    checklist_updates: list[dict] | None = None,
    remarks: str = "",
    rejection_reason: str = "",
) -> CleaningTask:
    actor = request.user
    now = timezone.now()
    with transaction.atomic():
        locked = (
            CleaningTask.objects.select_for_update(of=("self",))
            .select_related("category")
            .get(id=task.id)
        )
        prev_status = locked.status
        allowed = ALLOWED_TASK_TRANSITIONS.get(prev_status, set())
        if to_status not in allowed:
            raise ValidationError(
                {"status": f"Invalid task transition from '{prev_status}' to '{to_status}'."}
            )

        if checklist_updates is not None:
            by_id = {str(u.get("item_id")): u for u in checklist_updates if u.get("item_id")}
            updated_snap = []
            for entry in locked.checklist_snapshot:
                upd = by_id.get(str(entry.get("item_id")))
                if upd:
                    entry = {
                        **entry,
                        "completed": bool(upd.get("completed", entry.get("completed"))),
                        "remarks": upd.get("remarks", entry.get("remarks", "")),
                    }
                updated_snap.append(entry)
            locked.checklist_snapshot = updated_snap

        if to_status == TaskStatus.IN_PROGRESS and locked.started_at is None:
            locked.started_at = now
            if locked.bed_readiness_status != BedCleaningStatus.NOT_APPLICABLE:
                locked.bed_readiness_status = BedCleaningStatus.CLEANING_IN_PROGRESS
        elif to_status in {TaskStatus.COMPLETED, TaskStatus.VERIFICATION_PENDING}:
            for item in locked.checklist_snapshot:
                if item.get("is_mandatory") and not item.get("completed"):
                    raise ValidationError(
                        {"checklist_snapshot": "All mandatory checklist items must be completed."}
                    )
            locked.completed_at = now
            if remarks:
                locked.completion_remarks = remarks
            if locked.bed_readiness_status != BedCleaningStatus.NOT_APPLICABLE:
                locked.bed_readiness_status = BedCleaningStatus.CLEANING_COMPLETED
        elif to_status == TaskStatus.VERIFIED:
            for item in locked.checklist_snapshot:
                if item.get("is_mandatory") and not item.get("completed"):
                    raise ValidationError(
                        {"checklist_snapshot": "Cannot verify task with incomplete mandatory items."}
                    )
            locked.verified_at = now
            locked.verified_by_id = actor.id
            if remarks:
                locked.verification_remarks = remarks
            if locked.bed_readiness_status != BedCleaningStatus.NOT_APPLICABLE:
                locked.bed_readiness_status = BedCleaningStatus.CLEANING_VERIFIED
        elif to_status == TaskStatus.REJECTED:
            if not rejection_reason.strip():
                raise ValidationError({"rejection_reason": "Rejection reason is required."})
            locked.rejection_reason = rejection_reason.strip()
            if locked.bed_readiness_status != BedCleaningStatus.NOT_APPLICABLE:
                locked.bed_readiness_status = BedCleaningStatus.CLEANING_PENDING

        locked.status = to_status
        locked.updated_by_id = actor.id
        locked.save()

        CleaningTaskStatusHistory.objects.create(
            task=locked,
            from_status=prev_status,
            to_status=to_status,
            changed_by_id=actor.id,
            remarks=rejection_reason or remarks or f"Status changed to {to_status}",
        )
        record_audit_event(
            request=request,
            actor_user=actor,
            action=f"hsk.task.{to_status}",
            module_code="FR-HSK",
            resource_type="CleaningTask",
            resource_id=locked.id,
            before_snapshot={"status": prev_status},
            after_snapshot={
                "status": locked.status,
                "bed_readiness_status": locked.bed_readiness_status,
            },
        )
        if (
            to_status == TaskStatus.VERIFIED
            and locked.external_bed_id is not None
            and locked.bed_readiness_status == BedCleaningStatus.CLEANING_VERIFIED
        ):
            from apps.beds.contracts import (
                consume_housekeeping_cleaning_completed_event,
            )

            event_id = uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"hsk-bed-cleaning-verified:{locked.id}:{locked.verified_at.isoformat()}",
            )
            handoff = consume_housekeeping_cleaning_completed_event(
                payload={
                    "event_id": str(event_id),
                    "event_type": "hsk.bed_cleaning_completed.v1",
                    "source_module": "FR-HSK",
                    "cleaning_task_id": str(locked.id),
                    "bed_id": str(locked.external_bed_id),
                    "cleaning_request_event_id": locked.source_event_id,
                    "verified_at": locked.verified_at.isoformat(),
                },
                actor_user=actor,
            )
            if handoff.get("outcome") != "processed":
                raise ValidationError(
                    {"bed_handoff": handoff.get("reason", "Bed cleaning handoff was rejected.")}
                )
    return locked


def create_incident(*, request, validated_data: dict) -> HousekeepingIncident:
    actor = request.user
    with transaction.atomic():
        code, _, _ = allocate_sequence_number(
            "HSK_INCIDENT", default_prefix="HSKI", default_padding=5
        )
        inc = HousekeepingIncident(
            incident_code=code,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(inc)
        inc.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.incident.created",
            module_code="FR-HSK",
            resource_type="HousekeepingIncident",
            resource_id=inc.id,
            after_snapshot={"incident_code": inc.incident_code, "priority": inc.priority},
        )
    return inc


def update_incident(
    *, request, incident: HousekeepingIncident, validated_data: dict
) -> HousekeepingIncident:
    actor = request.user
    with transaction.atomic():
        locked = HousekeepingIncident.objects.select_for_update().get(id=incident.id)
        before = {"status": locked.status}
        for key, value in validated_data.items():
            setattr(locked, key, value)
        if locked.status in {IncidentStatus.RESOLVED, IncidentStatus.CLOSED} and not locked.resolved_at:
            locked.resolved_at = timezone.now()
        locked.updated_by_id = actor.id
        _full_clean_drf(locked)
        locked.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.incident.updated",
            module_code="FR-HSK",
            resource_type="HousekeepingIncident",
            resource_id=locked.id,
            before_snapshot=before,
            after_snapshot={"status": locked.status},
        )
    return locked


def create_linen_item(*, request, validated_data: dict) -> LinenItem:
    actor = request.user
    with transaction.atomic():
        item = LinenItem(**validated_data, created_by_id=actor.id, updated_by_id=actor.id)
        _full_clean_drf(item)
        item.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.linen_item.created",
            module_code="FR-HSK",
            resource_type="LinenItem",
            resource_id=item.id,
            after_snapshot={"code": item.code, "name": item.name},
        )
    return item


def record_linen_collection(
    *, request, validated_data: dict, create_batch: bool = True
) -> tuple[LinenCollection, LaundryBatch | None]:
    actor = request.user
    with transaction.atomic():
        linen_item = LinenItem.objects.select_for_update().get(id=validated_data["linen_item"].id)
        col_code, _, _ = allocate_sequence_number(
            "HSK_LINEN_COL", default_prefix="LCOL", default_padding=5
        )
        col = LinenCollection(
            collection_code=col_code,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(col)
        col.save()

        linen_item.in_laundry_stock += col.quantity
        linen_item.updated_by_id = actor.id
        linen_item.save(update_fields=["in_laundry_stock", "updated_by_id", "updated_at"])

        batch = None
        if create_batch:
            batch_code, _, _ = allocate_sequence_number(
                "HSK_BATCH", default_prefix="LBAT", default_padding=5
            )
            batch = LaundryBatch.objects.create(
                batch_code=batch_code,
                linen_item=linen_item,
                collection=col,
                received_quantity=col.quantity,
                status=LaundryBatchStatus.RECEIVED,
                responsible_employee=col.collected_by,
                created_by_id=actor.id,
                updated_by_id=actor.id,
            )

        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.linen.collected",
            module_code="FR-HSK",
            resource_type="LinenCollection",
            resource_id=col.id,
            after_snapshot={
                "collection_code": col.collection_code,
                "quantity": col.quantity,
                "batch_id": str(batch.id) if batch else None,
            },
        )
    return col, batch


def advance_laundry_batch(
    *,
    request,
    batch: LaundryBatch,
    to_status: str,
    clean_quantity: int | None = None,
    rejected_quantity: int | None = None,
    damaged_quantity: int | None = None,
    remarks: str = "",
) -> LaundryBatch:
    actor = request.user
    with transaction.atomic():
        locked = LaundryBatch.objects.select_for_update().get(id=batch.id)
        linen_item = LinenItem.objects.select_for_update().get(id=locked.linen_item_id)
        prev_status = locked.status
        if to_status not in ALLOWED_BATCH_TRANSITIONS.get(prev_status, set()):
            raise ValidationError(
                {"status": f"Invalid batch transition from '{prev_status}' to '{to_status}'."}
            )

        if clean_quantity is not None:
            locked.clean_quantity = clean_quantity
        if rejected_quantity is not None:
            locked.rejected_quantity = rejected_quantity
        if damaged_quantity is not None:
            locked.damaged_quantity = damaged_quantity
        if remarks:
            locked.remarks = remarks

        if to_status == LaundryBatchStatus.READY_FOR_DISTRIBUTION:
            total_accounted = (
                locked.clean_quantity + locked.rejected_quantity + locked.damaged_quantity
            )
            if total_accounted != locked.received_quantity:
                raise ValidationError(
                    {
                        "clean_quantity": (
                            f"Reconciliation mismatch: clean ({locked.clean_quantity}) + "
                            f"rejected ({locked.rejected_quantity}) + damaged ({locked.damaged_quantity}) "
                            f"must equal received ({locked.received_quantity})."
                        )
                    }
                )
            locked.processed_quantity = locked.received_quantity
            linen_item.in_laundry_stock = max(
                0, linen_item.in_laundry_stock - locked.received_quantity
            )
            linen_item.clean_stock += locked.clean_quantity
            linen_item.damaged_stock += locked.damaged_quantity
            linen_item.updated_by_id = actor.id
            linen_item.save(
                update_fields=["in_laundry_stock", "clean_stock", "damaged_stock", "updated_by_id", "updated_at"]
            )

        locked.status = to_status
        locked.updated_by_id = actor.id
        _full_clean_drf(locked)
        locked.save()

        record_audit_event(
            request=request,
            actor_user=actor,
            action=f"hsk.laundry_batch.{to_status}",
            module_code="FR-HSK",
            resource_type="LaundryBatch",
            resource_id=locked.id,
            before_snapshot={"status": prev_status},
            after_snapshot={
                "status": locked.status,
                "clean_quantity": locked.clean_quantity,
                "damaged_quantity": locked.damaged_quantity,
            },
        )
    return locked


def distribute_linen(*, request, validated_data: dict) -> LinenDistribution:
    actor = request.user
    with transaction.atomic():
        linen_item = LinenItem.objects.select_for_update().get(id=validated_data["linen_item"].id)
        qty = validated_data["quantity"]
        if linen_item.clean_stock < qty:
            raise ValidationError(
                {
                    "quantity": (
                        f"Insufficient clean linen stock ({linen_item.clean_stock} available, "
                        f"{qty} requested)."
                    )
                }
            )

        batch = validated_data.get("batch")
        if batch is not None:
            locked_batch = LaundryBatch.objects.select_for_update().get(id=batch.id)
            available_in_batch = locked_batch.clean_quantity - locked_batch.dispatched_quantity
            if available_in_batch < qty:
                raise ValidationError(
                    {"quantity": f"Batch only has {available_in_batch} clean units remaining."}
                )
            locked_batch.dispatched_quantity += qty
            if locked_batch.dispatched_quantity == locked_batch.clean_quantity:
                locked_batch.status = LaundryBatchStatus.DISPATCHED
            locked_batch.updated_by_id = actor.id
            locked_batch.save()

        linen_item.clean_stock -= qty
        linen_item.updated_by_id = actor.id
        linen_item.save(update_fields=["clean_stock", "updated_by_id", "updated_at"])

        dist_code, _, _ = allocate_sequence_number(
            "HSK_DIST", default_prefix="LDIS", default_padding=5
        )
        dist = LinenDistribution(
            distribution_code=dist_code,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(dist)
        dist.save()

        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.linen.distributed",
            module_code="FR-HSK",
            resource_type="LinenDistribution",
            resource_id=dist.id,
            after_snapshot={
                "distribution_code": dist.distribution_code,
                "quantity": qty,
                "department_id": str(dist.department_id),
            },
        )
    return dist


def record_linen_damage_loss(*, request, validated_data: dict) -> LinenDamageLossRecord:
    actor = request.user
    with transaction.atomic():
        linen_item = LinenItem.objects.select_for_update().get(id=validated_data["linen_item"].id)
        qty = validated_data["quantity"]
        rec = LinenDamageLossRecord(
            **validated_data,
            approved_by_id=actor.id,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(rec)
        rec.save()

        if rec.record_type in {LinenLossType.DAMAGED, LinenLossType.UNUSABLE, LinenLossType.CONDEMNED}:
            linen_item.damaged_stock += qty
        if rec.record_type == LinenLossType.MISSING:
            linen_item.total_stock = max(0, linen_item.total_stock - qty)
        linen_item.updated_by_id = actor.id
        linen_item.save(update_fields=["damaged_stock", "total_stock", "updated_by_id", "updated_at"])

        record_audit_event(
            request=request,
            actor_user=actor,
            action="hsk.linen.damage_loss_recorded",
            module_code="FR-HSK",
            resource_type="LinenDamageLossRecord",
            resource_id=rec.id,
            after_snapshot={"record_type": rec.record_type, "quantity": qty},
        )
    return rec


def run_due_schedules(*, request) -> list[CleaningTask]:
    """Generate tasks for any active CleaningSchedule due on or before today."""
    today = timezone.localdate()
    due_schedules = CleaningSchedule.objects.select_related(
        "category", "department", "default_assignee"
    ).filter(is_active=True, next_run_date__lte=today)

    created_tasks: list[CleaningTask] = []
    for sched in due_schedules:
        scheduled_dt = timezone.make_aware(
            timezone.datetime.combine(sched.next_run_date, sched.scheduled_time)
        )
        event_key = f"sched:{sched.id}:{sched.next_run_date.isoformat()}"
        task, created = create_cleaning_task(
            request=request,
            validated_data={
                "category": sched.category,
                "department": sched.department,
                "area_type": sched.area_type,
                "location_label": sched.location_label,
                "source": TaskSource.SCHEDULED,
                "source_event_id": event_key,
                "assigned_employee": sched.default_assignee,
                "assigned_team": sched.assigned_team,
                "scheduled_at": scheduled_dt,
                "instructions": f"Scheduled task: {sched.title}",
            },
        )
        if created:
            created_tasks.append(task)
        if sched.frequency == ScheduleFrequency.ONCE:
            sched.is_active = False
        elif sched.frequency == ScheduleFrequency.DAILY:
            sched.next_run_date = sched.next_run_date + timedelta(days=1)
        elif sched.frequency == ScheduleFrequency.WEEKLY:
            sched.next_run_date = sched.next_run_date + timedelta(days=7)
        elif sched.frequency == ScheduleFrequency.MONTHLY:
            sched.next_run_date = sched.next_run_date + timedelta(days=30)
        sched.save(update_fields=["is_active", "next_run_date", "updated_at"])
    return created_tasks
