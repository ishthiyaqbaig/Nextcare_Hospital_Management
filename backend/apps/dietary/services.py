import csv
from datetime import date
from io import StringIO
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.exceptions import ValidationError as DrfValidationError

from apps.administration.services import allocate_sequence_number
from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.emr.models import AllergyStatus, PatientAllergy

from .models import (
    DietOrder,
    DietOrderHistory,
    DietOrderStatus,
    FoodQualityInspection,
    KitchenBatch,
    KitchenBatchStatus,
    MealAllocation,
    MealAllocationStatus,
    MealSchedule,
    MenuItem,
    PatientDietaryProfile,
    QualityInspectionResult,
)

ALLOWED_BATCH_TRANSITIONS: dict[str, set[str]] = {
    KitchenBatchStatus.PENDING: {KitchenBatchStatus.PLANNED, KitchenBatchStatus.CANCELLED},
    KitchenBatchStatus.PLANNED: {KitchenBatchStatus.PREPARING, KitchenBatchStatus.CANCELLED},
    KitchenBatchStatus.PREPARING: {KitchenBatchStatus.QUALITY_CHECK, KitchenBatchStatus.CANCELLED},
    KitchenBatchStatus.QUALITY_CHECK: {
        KitchenBatchStatus.READY,
        KitchenBatchStatus.REJECTED,
        KitchenBatchStatus.CANCELLED,
    },
    KitchenBatchStatus.REJECTED: {KitchenBatchStatus.PREPARING, KitchenBatchStatus.CANCELLED},
    KitchenBatchStatus.READY: {KitchenBatchStatus.DISPATCHED, KitchenBatchStatus.CANCELLED},
    KitchenBatchStatus.DISPATCHED: {KitchenBatchStatus.DELIVERED},
    KitchenBatchStatus.DELIVERED: set(),
    KitchenBatchStatus.CANCELLED: set(),
}


def full_clean_drf(instance) -> None:
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        if hasattr(exc, "message_dict"):
            raise DrfValidationError(exc.message_dict) from exc
        raise DrfValidationError(exc.messages) from exc


@transaction.atomic
def create_diet_order(
    *, validated_data: dict[str, Any], actor_user=None, request=None
) -> DietOrder:
    patient = validated_data["patient"]
    now = timezone.now()
    actor_id = getattr(actor_user, "id", None)

    # Supersede existing active orders so outdated clinical diet orders never generate future meals
    active_orders = DietOrder.objects.select_for_update().filter(
        patient=patient, status=DietOrderStatus.ACTIVE
    )
    for prev in active_orders:
        prev.status = DietOrderStatus.SUPERSEDED
        prev.end_at = now
        prev.updated_by_id = actor_id
        prev.save(update_fields=["status", "end_at", "updated_by_id", "updated_at"])
        DietOrderHistory.objects.create(
            diet_order=prev,
            previous_status=DietOrderStatus.ACTIVE,
            new_status=DietOrderStatus.SUPERSEDED,
            changed_by_id=actor_id,
            reason="Superseded by new diet order",
        )
        MealAllocation.objects.filter(
            diet_order=prev,
            status=MealAllocationStatus.ALLOCATED,
            service_date__gte=timezone.localdate(),
        ).update(
            status=MealAllocationStatus.CANCELLED,
            exception_reason="Cancelled due to superseded diet order",
            updated_by_id=actor_id,
        )

    order_num, _, _ = allocate_sequence_number("DIE_ORD", default_prefix="DIEO", default_padding=6)
    order = DietOrder(
        **{
            **validated_data,
            "order_number": order_num,
            "ordered_by_user_id": actor_id,
            "created_by_id": actor_id,
            "updated_by_id": actor_id,
        }
    )
    full_clean_drf(order)
    order.save()

    DietOrderHistory.objects.create(
        diet_order=order,
        previous_status="",
        new_status=order.status,
        changed_by_id=actor_id,
        reason="Initial diet order prescribed",
        snapshot={
            "diet_category": order.diet_category.code,
            "priority": order.priority,
            "is_npo": order.diet_category.is_npo,
        },
    )

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="DIET_ORDER_CREATED",
        module_code="FR-DIE",
        resource_type="DietOrder",
        resource_id=str(order.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Created diet order {order_num} ({order.diet_category.code})",
    )
    return order


@transaction.atomic
def discontinue_diet_order(
    *,
    order: DietOrder,
    new_status: str = DietOrderStatus.DISCONTINUED,
    reason: str = "",
    actor_user=None,
    request=None,
) -> DietOrder:
    locked = DietOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
    if locked.status != DietOrderStatus.ACTIVE:
        raise NextCareApiError(
            code="invalid_order_state",
            message="Only active diet orders can be discontinued or cancelled.",
            status_code=409,
        )
    actor_id = getattr(actor_user, "id", None)
    prev_status = locked.status
    locked.status = new_status
    locked.end_at = timezone.now()
    locked.updated_by_id = actor_id
    locked.save(update_fields=["status", "end_at", "updated_by_id", "updated_at"])

    MealAllocation.objects.filter(
        diet_order=locked,
        status=MealAllocationStatus.ALLOCATED,
        service_date__gte=timezone.localdate(),
    ).update(
        status=MealAllocationStatus.CANCELLED,
        exception_reason=reason or f"Diet order {new_status}",
        updated_by_id=actor_id,
    )

    DietOrderHistory.objects.create(
        diet_order=locked,
        previous_status=prev_status,
        new_status=new_status,
        changed_by_id=actor_id,
        reason=reason or f"Order {new_status}",
    )

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="DIET_ORDER_STOPPED",
        module_code="FR-DIE",
        resource_type="DietOrder",
        resource_id=str(locked.id),
        outcome=AuditOutcome.SUCCESS,
        reason=reason or f"Diet order {locked.order_number} marked {new_status}",
    )
    return locked


def _collect_patient_allergens(diet_order: DietOrder) -> set[str]:
    allergens: set[str] = set()
    profile = PatientDietaryProfile.objects.filter(patient=diet_order.patient).first()
    if profile:
        for item in profile.food_allergies or []:
            if str(item).strip():
                allergens.add(str(item).strip().lower())
        for item in profile.food_intolerances or []:
            if str(item).strip():
                allergens.add(str(item).strip().lower())
    # Also check canonical EMR Allergies
    for emr_allergy in PatientAllergy.objects.filter(
        patient=diet_order.patient, status=AllergyStatus.ACTIVE
    ):
        if emr_allergy.substance and emr_allergy.substance.strip():
            allergens.add(emr_allergy.substance.strip().lower())
    return allergens


def allocate_meal_for_patient(
    *,
    diet_order: DietOrder,
    meal_schedule: MealSchedule,
    menu_item: MenuItem,
    batch: KitchenBatch | None = None,
    actor_user=None,
    request=None,
) -> MealAllocation:
    patient_allergens = _collect_patient_allergens(diet_order)
    item_tags = {str(t).strip().lower() for t in (menu_item.allergen_tags or []) if str(t).strip()}
    for ing in menu_item.ingredients or []:
        if isinstance(ing, dict):
            if ing.get("allergen_tag"):
                item_tags.add(str(ing["allergen_tag"]).strip().lower())
            if ing.get("name"):
                item_tags.add(str(ing["name"]).strip().lower())

    conflicts = sorted(
        pa for pa in patient_allergens if any(pa in tag or tag in pa for tag in item_tags)
    )
    if conflicts:
        record_audit_event(
            request=request,
            actor_user=actor_user,
            action="MEAL_ALLOCATION_BLOCKED_ALLERGY",
            module_code="FR-DIE",
            resource_type="MealAllocation",
            resource_id=str(diet_order.id),
            outcome=AuditOutcome.DENIED,
            reason=f"Blocked meal allocation due to patient allergy conflict: {', '.join(conflicts)}",
        )
        raise NextCareApiError(
            code="allergy_conflict",
            message=f"Menu item contains allergen(s) conflicting with patient profile/EMR: {', '.join(conflicts)}.",
            status_code=400,
        )

    with transaction.atomic():
        locked_order = (
            DietOrder.objects.select_for_update(of=("self",))
            .select_related("patient", "diet_category")
            .get(pk=diet_order.pk)
        )
        if locked_order.status != DietOrderStatus.ACTIVE:
            raise NextCareApiError(
                code="inactive_diet_order",
                message="Meals can only be allocated for active diet orders.",
                status_code=409,
            )
        if locked_order.diet_category.is_npo:
            raise NextCareApiError(
                code="npo_restriction",
                message="Patient has an active NPO (Nil by Mouth) order; meal allocation is forbidden.",
                status_code=400,
            )
        if not menu_item.is_available:
            raise NextCareApiError(
                code="menu_item_unavailable",
                message="Selected menu item is currently unavailable.",
                status_code=400,
            )
        if not menu_item.diet_categories.filter(pk=locked_order.diet_category_id).exists():
            raise NextCareApiError(
                code="diet_category_mismatch",
                message=f"Menu item '{menu_item.name}' is not approved for diet category '{locked_order.diet_category.name}'.",
                status_code=400,
            )

        tray_num, _, _ = allocate_sequence_number("DIE_TRAY", default_prefix="TRAY", default_padding=6)
        actor_id = getattr(actor_user, "id", None)
        try:
            alloc = MealAllocation.objects.create(
                tray_number=tray_num,
                patient=locked_order.patient,
                diet_order=locked_order,
                meal_schedule=meal_schedule,
                menu_item=menu_item,
                batch=batch,
                service_date=meal_schedule.service_date,
                meal_slot=meal_schedule.meal_slot,
                ward_label=locked_order.ward_label,
                bed_label=locked_order.bed_label,
                status=MealAllocationStatus.ALLOCATED,
                created_by_id=actor_id,
                updated_by_id=actor_id,
            )
        except IntegrityError as exc:
            raise NextCareApiError(
                code="duplicate_meal_allocation",
                message="An active meal allocation already exists for this patient, date, and meal slot.",
                status_code=409,
            ) from exc

        record_audit_event(
            request=request,
            actor_user=actor_user,
            action="MEAL_ALLOCATED",
            module_code="FR-DIE",
            resource_type="MealAllocation",
            resource_id=str(alloc.id),
            outcome=AuditOutcome.SUCCESS,
            reason=f"Allocated tray {tray_num} for {locked_order.patient.uhid}",
        )
        return alloc


@transaction.atomic
def transition_kitchen_batch(
    *,
    batch: KitchenBatch,
    new_status: str,
    quantity_prepared: int | None = None,
    preparation_notes: str = "",
    actor_user=None,
    request=None,
) -> KitchenBatch:
    locked = KitchenBatch.objects.select_for_update(of=("self",)).get(pk=batch.pk)
    if new_status not in ALLOWED_BATCH_TRANSITIONS.get(locked.status, set()):
        raise NextCareApiError(
            code="invalid_batch_transition",
            message=f"Cannot transition kitchen batch from '{locked.status}' to '{new_status}'.",
            status_code=409,
        )
    if new_status in {KitchenBatchStatus.READY, KitchenBatchStatus.DISPATCHED}:
        latest_insp = locked.inspections.order_by("-inspected_at").first()
        if latest_insp is None or latest_insp.result != QualityInspectionResult.PASS:
            raise NextCareApiError(
                code="quality_check_required",
                message="Batch cannot be marked ready or dispatched without a passing food quality inspection.",
                status_code=400,
            )

    now = timezone.now()
    if new_status == KitchenBatchStatus.PREPARING and locked.started_at is None:
        locked.started_at = now
    if new_status in {KitchenBatchStatus.QUALITY_CHECK, KitchenBatchStatus.READY}:
        locked.completed_at = locked.completed_at or now
    if quantity_prepared is not None:
        locked.quantity_prepared = quantity_prepared
    if preparation_notes:
        locked.preparation_notes = preparation_notes
    locked.status = new_status
    locked.updated_by_id = getattr(actor_user, "id", None)
    locked.save()

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="KITCHEN_BATCH_TRANSITIONED",
        module_code="FR-DIE",
        resource_type="KitchenBatch",
        resource_id=str(locked.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Batch {locked.batch_number} moved to {new_status}",
    )
    return locked


@transaction.atomic
def record_quality_inspection(
    *, validated_data: dict[str, Any], actor_user=None, request=None
) -> FoodQualityInspection:
    batch = KitchenBatch.objects.select_for_update(of=("self",)).get(
        pk=validated_data["batch"].pk
    )
    insp_num, _, _ = allocate_sequence_number("DIE_QC", default_prefix="DIEQC", default_padding=6)
    actor_id = getattr(actor_user, "id", None)
    insp = FoodQualityInspection.objects.create(
        **{
            **validated_data,
            "inspection_number": insp_num,
            "inspector_id": actor_id,
            "inspected_at": validated_data.get("inspected_at") or timezone.now(),
            "created_by_id": actor_id,
            "updated_by_id": actor_id,
        }
    )

    if insp.result == QualityInspectionResult.PASS and batch.status == KitchenBatchStatus.QUALITY_CHECK:
        batch.status = KitchenBatchStatus.READY
        batch.save(update_fields=["status", "updated_at"])
    elif insp.result == QualityInspectionResult.FAIL and batch.status in {
        KitchenBatchStatus.QUALITY_CHECK,
        KitchenBatchStatus.READY,
    }:
        batch.status = KitchenBatchStatus.REJECTED
        batch.save(update_fields=["status", "updated_at"])

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="FOOD_QUALITY_INSPECTED",
        module_code="FR-DIE",
        resource_type="FoodQualityInspection",
        resource_id=str(insp.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Quality inspection {insp_num} on {batch.batch_number}: {insp.result}",
    )
    return insp


@transaction.atomic
def dispatch_meal_allocation(
    *, allocation: MealAllocation, actor_user=None, request=None
) -> MealAllocation:
    locked = (
        MealAllocation.objects.select_for_update(of=("self",))
        .select_related("diet_order", "diet_order__diet_category", "batch")
        .get(pk=allocation.pk)
    )
    if locked.status != MealAllocationStatus.ALLOCATED:
        raise NextCareApiError(
            code="invalid_allocation_state",
            message="Only allocated meals can be dispatched.",
            status_code=409,
        )
    if locked.diet_order.status != DietOrderStatus.ACTIVE or locked.diet_order.diet_category.is_npo:
        raise NextCareApiError(
            code="diet_order_not_dispatchable",
            message="Cannot dispatch meal because the underlying diet order is inactive or NPO.",
            status_code=400,
        )
    if locked.batch and locked.batch.status not in {
        KitchenBatchStatus.READY,
        KitchenBatchStatus.DISPATCHED,
    }:
        raise NextCareApiError(
            code="batch_not_ready",
            message="Linked kitchen batch must pass quality inspection and be Ready before dispatch.",
            status_code=400,
        )

    actor_id = getattr(actor_user, "id", None)
    locked.status = MealAllocationStatus.DISPATCHED
    locked.dispatched_by_id = actor_id
    locked.dispatched_at = timezone.now()
    locked.updated_by_id = actor_id
    locked.save()

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="MEAL_DISPATCHED",
        module_code="FR-DIE",
        resource_type="MealAllocation",
        resource_id=str(locked.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Dispatched tray {locked.tray_number}",
    )
    return locked


@transaction.atomic
def confirm_meal_delivery(
    *,
    allocation: MealAllocation,
    outcome_status: str = MealAllocationStatus.DELIVERED,
    confirmed_by_name: str = "",
    exception_reason: str = "",
    actor_user=None,
    request=None,
) -> MealAllocation:
    locked = MealAllocation.objects.select_for_update(of=("self",)).get(pk=allocation.pk)
    if locked.status != MealAllocationStatus.DISPATCHED:
        raise NextCareApiError(
            code="invalid_delivery_state",
            message="Only dispatched meals can be confirmed or marked undelivered/refused.",
            status_code=409,
        )
    if outcome_status == MealAllocationStatus.DELIVERED and not confirmed_by_name.strip():
        raise NextCareApiError(
            code="confirmation_required",
            message="Delivery confirmation name is required when marking a meal delivered.",
            status_code=400,
        )

    actor_id = getattr(actor_user, "id", None)
    locked.status = outcome_status
    locked.delivered_by_id = actor_id
    locked.delivered_at = timezone.now()
    locked.delivery_confirmed_by_name = confirmed_by_name.strip()
    locked.exception_reason = exception_reason
    locked.updated_by_id = actor_id
    locked.save()

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="MEAL_DELIVERY_UPDATED",
        module_code="FR-DIE",
        resource_type="MealAllocation",
        resource_id=str(locked.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Tray {locked.tray_number} marked {outcome_status}",
    )
    return locked


def build_dietary_dashboard_summary(service_date: date | None = None) -> dict[str, Any]:
    target_date = service_date or timezone.localdate()
    alloc_counts = {
        row["status"]: row["count"]
        for row in MealAllocation.objects.filter(service_date=target_date)
        .values("status")
        .annotate(count=Count("id"))
    }
    batch_counts = {
        row["status"]: row["count"]
        for row in KitchenBatch.objects.values("status").annotate(count=Count("id"))
    }
    return {
        "service_date": str(target_date),
        "active_diet_orders": DietOrder.objects.filter(status=DietOrderStatus.ACTIVE).count(),
        "npo_orders": DietOrder.objects.filter(
            status=DietOrderStatus.ACTIVE, diet_category__is_npo=True
        ).count(),
        "therapeutic_orders": DietOrder.objects.filter(
            status=DietOrderStatus.ACTIVE, diet_category__is_therapeutic=True
        ).count(),
        "meals_allocated": alloc_counts.get(MealAllocationStatus.ALLOCATED, 0),
        "meals_dispatched": alloc_counts.get(MealAllocationStatus.DISPATCHED, 0),
        "meals_delivered": alloc_counts.get(MealAllocationStatus.DELIVERED, 0),
        "meals_exceptions": alloc_counts.get(MealAllocationStatus.UNDELIVERED, 0)
        + alloc_counts.get(MealAllocationStatus.REFUSED, 0)
        + alloc_counts.get(MealAllocationStatus.RETURNED, 0),
        "batches_preparing": batch_counts.get(KitchenBatchStatus.PREPARING, 0),
        "batches_ready": batch_counts.get(KitchenBatchStatus.READY, 0),
        "batches_rejected": batch_counts.get(KitchenBatchStatus.REJECTED, 0),
    }


def export_dietary_report_csv(service_date: date | None = None) -> str:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Tray Number",
            "Service Date",
            "Meal Slot",
            "Patient UHID",
            "Ward / Bed",
            "Diet Category",
            "Menu Item",
            "Status",
            "Confirmed By",
        ]
    )
    qs = MealAllocation.objects.select_related(
        "patient", "diet_order__diet_category", "menu_item"
    ).order_by("-service_date", "tray_number")
    if service_date:
        qs = qs.filter(service_date=service_date)
    for a in qs:
        writer.writerow(
            [
                a.tray_number,
                str(a.service_date),
                a.meal_slot,
                a.patient.uhid,
                f"{a.ward_label} / {a.bed_label}",
                a.diet_order.diet_category.name,
                a.menu_item.name,
                a.status,
                a.delivery_confirmed_by_name,
            ]
        )
    return buffer.getvalue()
