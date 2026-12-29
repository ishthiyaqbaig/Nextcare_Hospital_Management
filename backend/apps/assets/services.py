import csv
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from io import StringIO
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError as DrfValidationError

from apps.administration.services import allocate_sequence_number
from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError

from .models import (
    Asset,
    AssetAllocation,
    AssetDisposalRecord,
    AssetStatus,
    AssetStatusHistory,
    AssetTransfer,
    BreakdownRecord,
    BreakdownStatus,
    CalibrationRecord,
    CalibrationResult,
    ContractStatus,
    DepreciationMethod,
    DisposalStatus,
    MaintenanceFrequency,
    MaintenancePlan,
    MaintenanceType,
    MaintenanceWorkOrder,
    TransferStatus,
    WarrantyAmcContract,
    WorkOrderStatus,
)

TWO_PLACES = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def full_clean_drf(instance) -> None:
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        if hasattr(exc, "message_dict"):
            raise DrfValidationError(exc.message_dict) from exc
        raise DrfValidationError(exc.messages) from exc


@transaction.atomic
def register_asset(*, validated_data: dict[str, Any], actor_user=None, request=None) -> Asset:
    asset_code = validated_data.get("asset_code") or allocate_sequence_number(
        "AST_CODE", default_prefix="AST", default_padding=6
    )[0]
    tag_no = validated_data.get("asset_tag_number") or allocate_sequence_number(
        "AST_TAG", default_prefix="TAG", default_padding=6
    )[0]
    acq_cost = _q2(Decimal(validated_data.get("acquisition_cost") or "0.00"))
    acc_dep = _q2(Decimal(validated_data.get("accumulated_depreciation") or "0.00"))
    nbv = _q2(max(Decimal("0.00"), acq_cost - acc_dep))

    asset = Asset(
        **{
            **validated_data,
            "asset_code": asset_code,
            "asset_tag_number": tag_no,
            "barcode_value": validated_data.get("barcode_value") or tag_no,
            "qr_code_payload": validated_data.get("qr_code_payload")
            or f"LKSH:ASSET:{asset_code}:{tag_no}",
            "acquisition_cost": acq_cost,
            "accumulated_depreciation": acc_dep,
            "net_book_value": nbv,
            "created_by_id": getattr(actor_user, "id", None),
            "updated_by_id": getattr(actor_user, "id", None),
        }
    )
    full_clean_drf(asset)
    asset.save()

    AssetStatusHistory.objects.create(
        asset=asset,
        previous_status="",
        new_status=asset.operational_status,
        previous_condition="",
        new_condition=asset.condition,
        changed_by_id=getattr(actor_user, "id", None),
        reason="Initial asset registration",
    )

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="ASSET_REGISTERED",
        module_code="FR-AST",
        resource_type="Asset",
        resource_id=str(asset.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Registered asset {asset.asset_code}",
        after_snapshot={"asset_code": asset.asset_code, "tag": asset.asset_tag_number},
    )
    return asset


@transaction.atomic
def allocate_asset(
    *,
    asset: Asset,
    department,
    location_label: str,
    responsible_employee=None,
    allocation_date=None,
    remarks: str = "",
    actor_user=None,
    request=None,
) -> AssetAllocation:
    locked = Asset.objects.select_for_update(of=("self",)).get(pk=asset.pk)
    if locked.operational_status in {AssetStatus.RETIRED, AssetStatus.DISPOSED}:
        raise NextCareApiError(
            code="asset_ineligible",
            message="Retired or disposed assets cannot be allocated.",
            status_code=409,
        )

    AssetAllocation.objects.filter(asset=locked, is_current=True).update(
        is_current=False, updated_by_id=getattr(actor_user, "id", None)
    )
    alloc = AssetAllocation.objects.create(
        asset=locked,
        department=department,
        location_label=location_label,
        responsible_employee=responsible_employee,
        allocation_date=allocation_date or timezone.localdate(),
        handover_acknowledged_at=timezone.now(),
        is_current=True,
        remarks=remarks,
        created_by_id=getattr(actor_user, "id", None),
        updated_by_id=getattr(actor_user, "id", None),
    )

    prev_status = locked.operational_status
    locked.current_department = department
    locked.location_label = location_label
    locked.responsible_employee = responsible_employee
    if locked.operational_status == AssetStatus.AVAILABLE:
        locked.operational_status = AssetStatus.ALLOCATED
    locked.updated_by_id = getattr(actor_user, "id", None)
    locked.save()

    if prev_status != locked.operational_status:
        AssetStatusHistory.objects.create(
            asset=locked,
            previous_status=prev_status,
            new_status=locked.operational_status,
            previous_condition=locked.condition,
            new_condition=locked.condition,
            changed_by_id=getattr(actor_user, "id", None),
            reason=f"Allocated to {department.name}",
        )

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="ASSET_ALLOCATED",
        module_code="FR-AST",
        resource_type="AssetAllocation",
        resource_id=str(alloc.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Allocated {locked.asset_code} to {department.name}",
    )
    return alloc


@transaction.atomic
def approve_asset_transfer(
    *, transfer: AssetTransfer, actor_user=None, request=None
) -> AssetTransfer:
    locked = AssetTransfer.objects.select_for_update(of=("self",)).select_related("asset").get(
        pk=transfer.pk
    )
    if locked.status not in {TransferStatus.REQUESTED, TransferStatus.PENDING_APPROVAL}:
        raise NextCareApiError(
            code="invalid_transfer_state",
            message="Only requested or pending transfers can be approved.",
            status_code=409,
        )
    locked.status = TransferStatus.APPROVED
    locked.approved_by_id = getattr(actor_user, "id", None)
    locked.approved_at = timezone.now()
    locked.updated_by_id = getattr(actor_user, "id", None)
    locked.save()

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="ASSET_TRANSFER_APPROVED",
        module_code="FR-AST",
        resource_type="AssetTransfer",
        resource_id=str(locked.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Approved transfer {locked.transfer_number}",
    )
    return locked


@transaction.atomic
def receive_asset_transfer(
    *, transfer: AssetTransfer, actor_user=None, request=None
) -> AssetTransfer:
    locked = (
        AssetTransfer.objects.select_for_update(of=("self",))
        .select_related("asset", "destination_department")
        .get(pk=transfer.pk)
    )
    if locked.status not in {TransferStatus.APPROVED, TransferStatus.IN_TRANSIT}:
        raise NextCareApiError(
            code="invalid_transfer_state",
            message="Transfer must be approved or in transit before receipt.",
            status_code=409,
        )
    locked.status = TransferStatus.RECEIVED
    locked.received_by_id = getattr(actor_user, "id", None)
    locked.received_at = timezone.now()
    locked.updated_by_id = getattr(actor_user, "id", None)
    locked.save()

    allocate_asset(
        asset=locked.asset,
        department=locked.destination_department,
        location_label=locked.destination_location,
        responsible_employee=locked.asset.responsible_employee,
        remarks=f"Received via transfer {locked.transfer_number}",
        actor_user=actor_user,
        request=request,
    )
    return locked


@transaction.atomic
def transition_asset_status(
    *,
    asset: Asset,
    new_status: str,
    new_condition: str | None = None,
    reason: str = "",
    actor_user=None,
    request=None,
) -> Asset:
    locked = Asset.objects.select_for_update(of=("self",)).get(pk=asset.pk)
    prev_status = locked.operational_status
    prev_cond = locked.condition
    locked.operational_status = new_status
    if new_condition:
        locked.condition = new_condition
    locked.updated_by_id = getattr(actor_user, "id", None)
    full_clean_drf(locked)
    locked.save()

    AssetStatusHistory.objects.create(
        asset=locked,
        previous_status=prev_status,
        new_status=locked.operational_status,
        previous_condition=prev_cond,
        new_condition=locked.condition,
        changed_by_id=getattr(actor_user, "id", None),
        reason=reason,
    )
    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="ASSET_STATUS_CHANGED",
        module_code="FR-AST",
        resource_type="Asset",
        resource_id=str(locked.id),
        outcome=AuditOutcome.SUCCESS,
        reason=reason or f"Changed status {prev_status} -> {new_status}",
    )
    return locked


def _advance_due_date(current_date: date, frequency: str) -> date:
    days_map = {
        MaintenanceFrequency.DAILY: 1,
        MaintenanceFrequency.WEEKLY: 7,
        MaintenanceFrequency.MONTHLY: 30,
        MaintenanceFrequency.QUARTERLY: 90,
        MaintenanceFrequency.HALF_YEARLY: 180,
        MaintenanceFrequency.ANNUAL: 365,
        MaintenanceFrequency.USAGE_BASED: 90,
    }
    return current_date + timedelta(days=days_map.get(frequency, 30))


@transaction.atomic
def generate_due_preventive_work_orders(
    *, as_of_date: date | None = None, actor_user=None, request=None
) -> list[MaintenanceWorkOrder]:
    cutoff = as_of_date or timezone.localdate()
    due_plans = MaintenancePlan.objects.select_for_update(of=("self",)).select_related(
        "asset", "assigned_technician"
    ).filter(is_active=True, next_due_date__lte=cutoff)

    created_orders: list[MaintenanceWorkOrder] = []
    for plan in due_plans:
        if plan.asset.operational_status in {AssetStatus.RETIRED, AssetStatus.DISPOSED}:
            continue
        wo_num, _, _ = allocate_sequence_number("AST_WO", default_prefix="WO", default_padding=6)
        wo = MaintenanceWorkOrder.objects.create(
            work_order_number=wo_num,
            asset=plan.asset,
            maintenance_type=MaintenanceType.PREVENTIVE,
            maintenance_plan=plan,
            priority=plan.priority,
            description=plan.instructions or plan.title,
            assigned_technician=plan.assigned_technician,
            service_provider_name=plan.service_provider_name,
            planned_date=plan.next_due_date,
            status=WorkOrderStatus.OPEN,
            created_by_id=getattr(actor_user, "id", None),
            updated_by_id=getattr(actor_user, "id", None),
        )
        plan.next_due_date = _advance_due_date(plan.next_due_date, plan.frequency)
        plan.updated_by_id = getattr(actor_user, "id", None)
        plan.save(update_fields=["next_due_date", "updated_by_id", "updated_at"])
        created_orders.append(wo)

    if created_orders:
        record_audit_event(
            request=request,
            actor_user=actor_user,
            action="ASSET_PM_WORK_ORDERS_GENERATED",
            module_code="FR-AST",
            resource_type="MaintenanceWorkOrder",
            resource_id=str(created_orders[0].id),
            outcome=AuditOutcome.SUCCESS,
            reason=f"Generated {len(created_orders)} preventive maintenance work order(s)",
        )
    return created_orders


@transaction.atomic
def report_breakdown(
    *,
    asset: Asset,
    problem_description: str,
    severity: str,
    actor_user=None,
    request=None,
) -> BreakdownRecord:
    locked = Asset.objects.select_for_update(of=("self",)).get(pk=asset.pk)
    bd_num, _, _ = allocate_sequence_number("AST_BD", default_prefix="BD", default_padding=6)
    bd = BreakdownRecord.objects.create(
        breakdown_number=bd_num,
        asset=locked,
        department=locked.current_department,
        location_label=locked.location_label,
        reported_by_id=getattr(actor_user, "id", None),
        problem_description=problem_description,
        severity=severity,
        status=BreakdownStatus.REPORTED,
        created_by_id=getattr(actor_user, "id", None),
        updated_by_id=getattr(actor_user, "id", None),
    )
    transition_asset_status(
        asset=locked,
        new_status=AssetStatus.UNDER_REPAIR,
        reason=f"Breakdown reported ({bd_num})",
        actor_user=actor_user,
        request=request,
    )
    from apps.notifications.services import notify_asset_alert
    notify_asset_alert(department=locked.current_department, event_key=f"ast-breakdown-{bd.id}",
        resource_id=bd.id, resource_type="BreakdownRecord", message="A breakdown was reported for asset " + locked.asset_code + ".",
        created_by=actor_user)
    return bd


@transaction.atomic
def close_work_order(
    *,
    work_order: MaintenanceWorkOrder,
    work_performed: str,
    spare_parts_summary: str = "",
    labor_cost: Decimal = Decimal("0.00"),
    parts_cost: Decimal = Decimal("0.00"),
    service_cost: Decimal = Decimal("0.00"),
    closure_remarks: str = "",
    actor_user=None,
    request=None,
) -> MaintenanceWorkOrder:
    locked = (
        MaintenanceWorkOrder.objects.select_for_update(of=("self",))
        .select_related("asset", "breakdown")
        .get(pk=work_order.pk)
    )
    if locked.status == WorkOrderStatus.CLOSED:
        raise NextCareApiError(
            code="work_order_closed",
            message="Closed maintenance work orders cannot be modified.",
            status_code=409,
        )

    locked.work_performed = work_performed
    locked.spare_parts_summary = spare_parts_summary
    locked.labor_cost = _q2(Decimal(labor_cost))
    locked.parts_cost = _q2(Decimal(parts_cost))
    locked.service_cost = _q2(Decimal(service_cost))
    locked.total_cost = _q2(locked.labor_cost + locked.parts_cost + locked.service_cost)
    locked.completed_at = locked.completed_at or timezone.now()
    locked.verified_by_id = getattr(actor_user, "id", None)
    locked.closure_remarks = closure_remarks
    locked.status = WorkOrderStatus.CLOSED
    locked.updated_by_id = getattr(actor_user, "id", None)
    locked.save()

    if locked.breakdown:
        locked.breakdown.status = BreakdownStatus.CLOSED
        locked.breakdown.resolution_summary = work_performed
        locked.breakdown.resolved_at = timezone.now()
        locked.breakdown.save(
            update_fields=["status", "resolution_summary", "resolved_at", "updated_at"]
        )

    if locked.asset.operational_status in {AssetStatus.UNDER_MAINTENANCE, AssetStatus.UNDER_REPAIR}:
        transition_asset_status(
            asset=locked.asset,
            new_status=AssetStatus.OPERATIONAL,
            reason=f"Work order {locked.work_order_number} closed",
            actor_user=actor_user,
            request=request,
        )

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="ASSET_WORK_ORDER_CLOSED",
        module_code="FR-AST",
        resource_type="MaintenanceWorkOrder",
        resource_id=str(locked.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Closed work order {locked.work_order_number} (total cost INR {locked.total_cost})",
    )
    return locked


@transaction.atomic
def record_calibration(
    *, validated_data: dict[str, Any], actor_user=None, request=None
) -> CalibrationRecord:
    cal_num = validated_data.get("calibration_number") or allocate_sequence_number(
        "AST_CAL", default_prefix="CAL", default_padding=6
    )[0]
    cal = CalibrationRecord(
        **{
            **validated_data,
            "calibration_number": cal_num,
            "approved_by_id": getattr(actor_user, "id", None),
            "created_by_id": getattr(actor_user, "id", None),
            "updated_by_id": getattr(actor_user, "id", None),
        }
    )
    full_clean_drf(cal)
    cal.save()

    if cal.result == CalibrationResult.FAILED:
        transition_asset_status(
            asset=cal.asset,
            new_status=AssetStatus.QUARANTINED,
            reason=f"Calibration {cal_num} failed",
            actor_user=actor_user,
            request=request,
        )

    record_audit_event(
        request=request,
        actor_user=actor_user,
        action="ASSET_CALIBRATION_RECORDED",
        module_code="FR-AST",
        resource_type="CalibrationRecord",
        resource_id=str(cal.id),
        outcome=AuditOutcome.SUCCESS,
        reason=f"Recorded calibration {cal_num} ({cal.result})",
    )
    return cal


@transaction.atomic
def approve_asset_disposal(
    *, disposal: AssetDisposalRecord, actor_user=None, request=None
) -> AssetDisposalRecord:
    locked = (
        AssetDisposalRecord.objects.select_for_update(of=("self",))
        .select_related("asset")
        .get(pk=disposal.pk)
    )
    if locked.status != DisposalStatus.REQUESTED:
        raise NextCareApiError(
            code="invalid_disposal_state",
            message="Only requested disposals can be approved.",
            status_code=409,
        )
    actor_id = getattr(actor_user, "id", None)
    if actor_id and locked.requested_by_id == actor_id:
        raise NextCareApiError(
            code="maker_checker_violation",
            message="Requester cannot approve their own asset disposal request.",
            status_code=403,
        )

    fin_ref, _, _ = allocate_sequence_number("AST_DISP_FIN", default_prefix="ASTFIN", default_padding=6)
    locked.status = DisposalStatus.COMPLETED
    locked.approved_by_id = actor_id
    locked.approved_at = timezone.now()
    locked.disposal_date = locked.disposal_date or timezone.localdate()
    locked.finance_posting_reference = fin_ref
    locked.updated_by_id = actor_id
    locked.save()

    transition_asset_status(
        asset=locked.asset,
        new_status=AssetStatus.DISPOSED,
        reason=f"Disposed ({locked.disposal_number}) via {locked.disposal_method}",
        actor_user=actor_user,
        request=request,
    )
    return locked


def calculate_depreciation_preview(asset: Asset) -> dict[str, str]:
    """Configurable SLM / WDV annual & monthly depreciation calculation (FR-FIN boundary)."""
    cost = asset.acquisition_cost
    residual = asset.residual_value
    life = asset.useful_life_years
    if asset.depreciation_method == DepreciationMethod.NONE or life <= 0 or cost <= residual:
        return {
            "method": asset.depreciation_method,
            "annual_depreciation": "0.00",
            "monthly_depreciation": "0.00",
            "net_book_value": str(asset.net_book_value),
        }

    if asset.depreciation_method == DepreciationMethod.STRAIGHT_LINE:
        annual = _q2((cost - residual) / Decimal(life))
    else:
        # Written-Down-Value rate approximated as 2 / useful_life (double-declining)
        rate = min(Decimal("1.00"), Decimal("2") / Decimal(life))
        annual = _q2(max(Decimal("0.00"), (asset.net_book_value - residual) * rate))

    monthly = _q2(annual / Decimal("12"))
    return {
        "method": asset.depreciation_method,
        "annual_depreciation": str(annual),
        "monthly_depreciation": str(monthly),
        "net_book_value": str(asset.net_book_value),
    }


def build_asset_dashboard_summary() -> dict[str, Any]:
    today = timezone.localdate()
    soon = today + timedelta(days=30)

    total_assets = Asset.objects.count()
    by_status = {
        row["operational_status"]: row["count"]
        for row in Asset.objects.values("operational_status").annotate(count=Count("id"))
    }
    total_book_value = Asset.objects.exclude(
        operational_status=AssetStatus.DISPOSED
    ).aggregate(total=Sum("net_book_value"))["total"] or Decimal("0.00")

    return {
        "total_assets": total_assets,
        "operational_assets": by_status.get(AssetStatus.OPERATIONAL, 0)
        + by_status.get(AssetStatus.ALLOCATED, 0),
        "under_maintenance_assets": by_status.get(AssetStatus.UNDER_MAINTENANCE, 0)
        + by_status.get(AssetStatus.UNDER_REPAIR, 0),
        "quarantined_assets": by_status.get(AssetStatus.QUARANTINED, 0),
        "disposed_assets": by_status.get(AssetStatus.DISPOSED, 0)
        + by_status.get(AssetStatus.RETIRED, 0),
        "total_net_book_value": str(_q2(total_book_value)),
        "open_work_orders": MaintenanceWorkOrder.objects.filter(
            status__in=[WorkOrderStatus.OPEN, WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.AWAITING_PARTS]
        ).count(),
        "open_breakdowns": BreakdownRecord.objects.exclude(
            status__in=[BreakdownStatus.RESOLVED, BreakdownStatus.VERIFIED, BreakdownStatus.CLOSED]
        ).count(),
        "overdue_pm_plans": MaintenancePlan.objects.filter(
            is_active=True, next_due_date__lt=today
        ).count(),
        "overdue_calibrations": CalibrationRecord.objects.filter(due_date__lt=today).count(),
        "expiring_contracts_30d": WarrantyAmcContract.objects.filter(
            status=ContractStatus.ACTIVE, end_date__lte=soon
        ).count(),
    }


def export_asset_register_csv() -> str:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Asset Code",
            "Tag Number",
            "Serial Number",
            "Name",
            "Category",
            "Department",
            "Location",
            "Status",
            "Condition",
            "Acquisition Cost (INR)",
            "Net Book Value (INR)",
        ]
    )
    assets = Asset.objects.select_related("category", "current_department").order_by("asset_code")
    for a in assets:
        writer.writerow(
            [
                a.asset_code,
                a.asset_tag_number,
                a.serial_number or "",
                a.name,
                a.category.name if a.category else "",
                a.current_department.name if a.current_department else "",
                a.location_label,
                a.operational_status,
                a.condition,
                str(a.acquisition_cost),
                str(a.net_book_value),
            ]
        )
    return buffer.getvalue()
