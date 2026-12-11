from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.administration.services import allocate_sequence_number
from apps.common.audit import record_audit_event

from .models import (
    AssemblyStatus,
    CssdInstrument,
    CssdInstrumentCategory,
    CssdInstrumentSet,
    CssdInstrumentSetItem,
    CssdRecall,
    CssdReceipt,
    CssdReturn,
    CycleStatus,
    DecontaminationStatus,
    DecontaminationWorkOrder,
    EquipmentStatus,
    IndicatorResult,
    InstrumentProcessingStatus,
    RecallStatus,
    ReceiptStatus,
    SetAssemblyPackage,
    SterileDistribution,
    SterilizationBatch,
    SterilizationEquipment,
)

ALLOWED_DECON_TRANSITIONS: dict[str, set[str]] = {
    DecontaminationStatus.PENDING: {DecontaminationStatus.IN_PROGRESS},
    DecontaminationStatus.IN_PROGRESS: {
        DecontaminationStatus.COMPLETED,
        DecontaminationStatus.REPROCESSING_REQUIRED,
    },
    DecontaminationStatus.COMPLETED: {
        DecontaminationStatus.INSPECTION_PASSED,
        DecontaminationStatus.INSPECTION_FAILED,
        DecontaminationStatus.REPROCESSING_REQUIRED,
    },
    DecontaminationStatus.INSPECTION_FAILED: {DecontaminationStatus.REPROCESSING_REQUIRED},
    DecontaminationStatus.REPROCESSING_REQUIRED: {DecontaminationStatus.IN_PROGRESS},
    DecontaminationStatus.INSPECTION_PASSED: set(),
}


def _full_clean_drf(instance) -> None:
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        raise ValidationError(detail) from exc


def create_instrument_category(*, request, validated_data: dict) -> CssdInstrumentCategory:
    actor = request.user
    with transaction.atomic():
        cat = CssdInstrumentCategory(
            **validated_data, created_by_id=actor.id, updated_by_id=actor.id
        )
        _full_clean_drf(cat)
        cat.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.category.created",
            module_code="FR-CSSD",
            resource_type="CssdInstrumentCategory",
            resource_id=cat.id,
            after_snapshot={"code": cat.code, "name": cat.name},
        )
    return cat


def create_instrument(*, request, validated_data: dict) -> CssdInstrument:
    actor = request.user
    with transaction.atomic():
        inst = CssdInstrument(**validated_data, created_by_id=actor.id, updated_by_id=actor.id)
        _full_clean_drf(inst)
        inst.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.instrument.created",
            module_code="FR-CSSD",
            resource_type="CssdInstrument",
            resource_id=inst.id,
            after_snapshot={"instrument_code": inst.instrument_code, "name": inst.name},
        )
    return inst


def create_instrument_set(
    *, request, validated_data: dict, items_data: list[dict]
) -> CssdInstrumentSet:
    actor = request.user
    with transaction.atomic():
        iset = CssdInstrumentSet(
            **validated_data, created_by_id=actor.id, updated_by_id=actor.id
        )
        _full_clean_drf(iset)
        iset.save()
        for item in items_data:
            si = CssdInstrumentSetItem(
                instrument_set=iset,
                instrument=item["instrument"],
                required_quantity=item.get("required_quantity", 1),
                is_mandatory=item.get("is_mandatory", True),
                created_by_id=actor.id,
                updated_by_id=actor.id,
            )
            _full_clean_drf(si)
            si.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.instrument_set.created",
            module_code="FR-CSSD",
            resource_type="CssdInstrumentSet",
            resource_id=iset.id,
            after_snapshot={"set_code": iset.set_code, "items_count": len(items_data)},
        )
    return iset


def create_equipment(*, request, validated_data: dict) -> SterilizationEquipment:
    actor = request.user
    with transaction.atomic():
        eq = SterilizationEquipment(
            **validated_data, created_by_id=actor.id, updated_by_id=actor.id
        )
        _full_clean_drf(eq)
        eq.save()
        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.equipment.created",
            module_code="FR-CSSD",
            resource_type="SterilizationEquipment",
            resource_id=eq.id,
            after_snapshot={"equipment_code": eq.equipment_code, "name": eq.name},
        )
    return eq


def receive_dirty_instruments(
    *, request, validated_data: dict
) -> tuple[CssdReceipt, DecontaminationWorkOrder, bool]:
    actor = request.user
    source_event_id = (validated_data.get("source_event_id") or "").strip()
    if source_event_id:
        existing = CssdReceipt.objects.filter(source_event_id=source_event_id).first()
        if existing is not None:
            decon = existing.decontamination_orders.first()
            return existing, decon, False

    with transaction.atomic():
        if source_event_id:
            existing = (
                CssdReceipt.objects.select_for_update()
                .filter(source_event_id=source_event_id)
                .first()
            )
            if existing is not None:
                return existing, existing.decontamination_orders.first(), False

        rec_code, _, _ = allocate_sequence_number(
            "CSSD_REC", default_prefix="CREC", default_padding=5
        )
        expected_q = validated_data.get("expected_quantity", 1)
        received_q = validated_data.get("received_quantity", 1)
        rec_status = (
            ReceiptStatus.DISCREPANCY
            if expected_q != received_q
            else ReceiptStatus.RECEIVED
        )

        receipt = CssdReceipt(
            receipt_code=rec_code,
            status=rec_status,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(receipt)
        receipt.save()

        if receipt.instrument_id:
            CssdInstrument.objects.filter(id=receipt.instrument_id).update(
                processing_status=InstrumentProcessingStatus.DIRTY_RECEIVED,
                current_location="CSSD Dirty Receiving",
            )

        decon_code, _, _ = allocate_sequence_number(
            "CSSD_DECON", default_prefix="DECON", default_padding=5
        )
        decon = DecontaminationWorkOrder.objects.create(
            order_code=decon_code,
            receipt=receipt,
            status=DecontaminationStatus.PENDING,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )

        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.receipt.created",
            module_code="FR-CSSD",
            resource_type="CssdReceipt",
            resource_id=receipt.id,
            after_snapshot={
                "receipt_code": receipt.receipt_code,
                "status": receipt.status,
                "decon_order_code": decon.order_code,
            },
        )
    return receipt, decon, True


def advance_decontamination(
    *,
    request,
    order: DecontaminationWorkOrder,
    to_status: str,
    assigned_employee=None,
    inspection_notes: str = "",
    rejection_reason: str = "",
) -> DecontaminationWorkOrder:
    actor = request.user
    now = timezone.now()
    with transaction.atomic():
        locked = DecontaminationWorkOrder.objects.select_for_update().get(id=order.id)
        prev_status = locked.status
        if to_status not in ALLOWED_DECON_TRANSITIONS.get(prev_status, set()):
            raise ValidationError(
                {"status": f"Invalid decontamination transition from '{prev_status}' to '{to_status}'."}
            )
        if assigned_employee is not None:
            locked.assigned_employee = assigned_employee
        if to_status == DecontaminationStatus.IN_PROGRESS and locked.started_at is None:
            locked.started_at = now
        elif to_status == DecontaminationStatus.COMPLETED:
            locked.completed_at = now
        elif to_status == DecontaminationStatus.INSPECTION_FAILED and not rejection_reason.strip():
            raise ValidationError({"rejection_reason": "Rejection reason is required."})

        if inspection_notes:
            locked.inspection_notes = inspection_notes
        if rejection_reason:
            locked.rejection_reason = rejection_reason
        locked.status = to_status
        locked.updated_by_id = actor.id
        locked.save()

        record_audit_event(
            request=request,
            actor_user=actor,
            action=f"cssd.decontamination.{to_status}",
            module_code="FR-CSSD",
            resource_type="DecontaminationWorkOrder",
            resource_id=locked.id,
            before_snapshot={"status": prev_status},
            after_snapshot={"status": locked.status},
        )
    return locked


def assemble_and_package_set(
    *,
    request,
    validated_data: dict,
    verified_item_ids: list[str] | None = None,
    allow_incomplete_exception: bool = False,
) -> SetAssemblyPackage:
    actor = request.user
    with transaction.atomic():
        decon = validated_data.get("decontamination_order")
        if decon is not None and decon.status != DecontaminationStatus.INSPECTION_PASSED:
            raise ValidationError(
                {
                    "decontamination_order": (
                        "Decontamination order must pass inspection before assembly and packaging."
                    )
                }
            )

        iset: CssdInstrumentSet = validated_data["instrument_set"]
        set_items = list(iset.items.select_related("instrument").filter(is_active=True))
        verified_set = {str(x) for x in (verified_item_ids or [])}

        snapshot = []
        missing_mandatory = []
        for si in set_items:
            present = True if verified_item_ids is None else (str(si.instrument_id) in verified_set)
            if si.is_mandatory and not present:
                missing_mandatory.append(si.instrument.name)
            snapshot.append(
                {
                    "instrument_id": str(si.instrument_id),
                    "instrument_code": si.instrument.instrument_code,
                    "instrument_name": si.instrument.name,
                    "required_quantity": si.required_quantity,
                    "is_mandatory": si.is_mandatory,
                    "verified_present": present,
                }
            )

        if missing_mandatory and not allow_incomplete_exception:
            raise ValidationError(
                {
                    "instrument_set": (
                        f"Incomplete mandatory instruments: {', '.join(missing_mandatory)}. "
                        "Approved exception required to proceed."
                    )
                }
            )

        pkg_code, _, _ = allocate_sequence_number(
            "CSSD_PKG", default_prefix="PKG", default_padding=5
        )
        pkg_status = (
            AssemblyStatus.INCOMPLETE_EXCEPTION
            if missing_mandatory
            else AssemblyStatus.PACKAGED
        )
        pkg = SetAssemblyPackage(
            package_code=pkg_code,
            set_composition_snapshot=snapshot,
            assembly_status=pkg_status,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(pkg)
        pkg.save()

        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.package.created",
            module_code="FR-CSSD",
            resource_type="SetAssemblyPackage",
            resource_id=pkg.id,
            after_snapshot={
                "package_code": pkg.package_code,
                "assembly_status": pkg.assembly_status,
                "instrument_set_id": str(iset.id),
            },
        )
    return pkg


def create_sterilization_batch(
    *,
    request,
    equipment: SterilizationEquipment,
    sterilization_method: str,
    package_ids: list,
    operator=None,
) -> SterilizationBatch:
    actor = request.user
    if not package_ids:
        raise ValidationError({"package_ids": "At least one packaged set is required."})

    with transaction.atomic():
        locked_eq = SterilizationEquipment.objects.select_for_update().get(id=equipment.id)
        if locked_eq.operational_status != EquipmentStatus.AVAILABLE:
            raise ValidationError(
                {"equipment": f"Equipment '{locked_eq.name}' is not available ({locked_eq.operational_status})."}
            )

        packages = list(
            SetAssemblyPackage.objects.select_for_update().filter(id__in=package_ids)
        )
        if len(packages) != len(set(package_ids)):
            raise ValidationError({"package_ids": "One or more packages were not found."})
        for pkg in packages:
            if pkg.assembly_status != AssemblyStatus.PACKAGED:
                raise ValidationError(
                    {
                        "package_ids": (
                            f"Package {pkg.package_code} is '{pkg.assembly_status}' and cannot be loaded."
                        )
                    }
                )

        batch_code, _, _ = allocate_sequence_number(
            "CSSD_BATCH", default_prefix="SBAT", default_padding=5
        )
        batch = SterilizationBatch.objects.create(
            batch_code=batch_code,
            equipment=locked_eq,
            sterilization_method=sterilization_method,
            operator=operator,
            cycle_status=CycleStatus.LOADED,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        batch.packages.set(packages)

        SetAssemblyPackage.objects.filter(id__in=[p.id for p in packages]).update(
            assembly_status=AssemblyStatus.IN_CYCLE, updated_by_id=actor.id
        )
        locked_eq.operational_status = EquipmentStatus.IN_USE
        locked_eq.updated_by_id = actor.id
        locked_eq.save(update_fields=["operational_status", "updated_by_id", "updated_at"])

        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.batch.created",
            module_code="FR-CSSD",
            resource_type="SterilizationBatch",
            resource_id=batch.id,
            after_snapshot={
                "batch_code": batch.batch_code,
                "equipment_code": locked_eq.equipment_code,
                "packages_count": len(packages),
            },
        )
    return batch


def advance_sterilization_cycle(
    *,
    request,
    batch: SterilizationBatch,
    cycle_status: str,
    physical_params_ok: bool | None = None,
    chemical_indicator_result: str | None = None,
    biological_indicator_result: str | None = None,
    monitoring_notes: str = "",
) -> SterilizationBatch:
    actor = request.user
    now = timezone.now()
    with transaction.atomic():
        locked = (
            SterilizationBatch.objects.select_for_update(of=("self",))
            .select_related("equipment")
            .get(id=batch.id)
        )
        if locked.cycle_status in {CycleStatus.RELEASED, CycleStatus.REJECTED, CycleStatus.RECALLED}:
            raise ValidationError({"cycle_status": "Finalized batch cannot be modified."})

        if cycle_status == CycleStatus.RUNNING and locked.started_at is None:
            locked.started_at = now
        elif cycle_status in {CycleStatus.COMPLETED, CycleStatus.MONITORING_PENDING, CycleStatus.FAILED}:
            if locked.completed_at is None:
                locked.completed_at = now
            eq = SterilizationEquipment.objects.select_for_update().get(id=locked.equipment_id)
            if eq.operational_status == EquipmentStatus.IN_USE:
                eq.operational_status = EquipmentStatus.AVAILABLE
                eq.save(update_fields=["operational_status", "updated_at"])

        if physical_params_ok is not None:
            locked.physical_params_ok = physical_params_ok
        if chemical_indicator_result is not None:
            locked.chemical_indicator_result = chemical_indicator_result
        if biological_indicator_result is not None:
            locked.biological_indicator_result = biological_indicator_result
        if monitoring_notes:
            locked.monitoring_notes = monitoring_notes

        locked.cycle_status = cycle_status
        locked.updated_by_id = actor.id
        locked.save()

        record_audit_event(
            request=request,
            actor_user=actor,
            action=f"cssd.batch.cycle.{cycle_status}",
            module_code="FR-CSSD",
            resource_type="SterilizationBatch",
            resource_id=locked.id,
            after_snapshot={
                "cycle_status": locked.cycle_status,
                "physical_params_ok": locked.physical_params_ok,
                "chemical_indicator": locked.chemical_indicator_result,
                "biological_indicator": locked.biological_indicator_result,
            },
        )
    return locked


def release_or_reject_batch(
    *,
    request,
    batch: SterilizationBatch,
    decision: str,
    remarks: str = "",
    rejection_reason: str = "",
) -> SterilizationBatch:
    actor = request.user
    now = timezone.now()
    if decision not in {CycleStatus.RELEASED, CycleStatus.REJECTED}:
        raise ValidationError({"decision": "Decision must be 'released' or 'rejected'."})

    with transaction.atomic():
        locked = SterilizationBatch.objects.select_for_update().get(id=batch.id)
        if locked.cycle_status in {CycleStatus.RELEASED, CycleStatus.REJECTED, CycleStatus.RECALLED}:
            raise ValidationError({"decision": "Batch has already been finalized."})

        if decision == CycleStatus.RELEASED:
            if not locked.physical_params_ok:
                raise ValidationError(
                    {"physical_params_ok": "Physical cycle parameters must be verified before release."}
                )
            if locked.chemical_indicator_result != IndicatorResult.PASS:
                raise ValidationError(
                    {"chemical_indicator_result": "Chemical indicator must PASS before release."}
                )
            if locked.biological_indicator_result not in {
                IndicatorResult.PASS,
                IndicatorResult.NOT_REQUIRED,
            }:
                raise ValidationError(
                    {
                        "biological_indicator_result": (
                            "Biological indicator must PASS (or be marked not required) before release."
                        )
                    }
                )
            locked.cycle_status = CycleStatus.RELEASED
            locked.released_by_id = actor.id
            locked.released_at = now
            locked.release_remarks = remarks
            locked.packages.update(assembly_status=AssemblyStatus.STERILE_STORED)
        else:
            if not rejection_reason.strip():
                raise ValidationError({"rejection_reason": "Rejection reason is required."})
            locked.cycle_status = CycleStatus.REJECTED
            locked.released_by_id = actor.id
            locked.released_at = now
            locked.rejection_reason = rejection_reason.strip()
            locked.packages.update(assembly_status=AssemblyStatus.QUARANTINED)

        locked.updated_by_id = actor.id
        locked.save()

        record_audit_event(
            request=request,
            actor_user=actor,
            action=f"cssd.batch.{decision}",
            module_code="FR-CSSD",
            resource_type="SterilizationBatch",
            resource_id=locked.id,
            after_snapshot={
                "cycle_status": locked.cycle_status,
                "released_by_id": str(actor.id),
            },
        )
    return locked


def distribute_sterile_package(*, request, validated_data: dict) -> SterileDistribution:
    actor = request.user
    with transaction.atomic():
        pkg = SetAssemblyPackage.objects.select_for_update().get(id=validated_data["package"].id)
        batch = SterilizationBatch.objects.select_for_update().get(id=validated_data["batch"].id)

        if batch.cycle_status != CycleStatus.RELEASED:
            raise ValidationError(
                {"batch": f"Cannot distribute from unreleased/recalled batch ({batch.cycle_status})."}
            )
        if pkg.assembly_status != AssemblyStatus.STERILE_STORED:
            raise ValidationError(
                {"package": f"Package {pkg.package_code} is '{pkg.assembly_status}', not in sterile storage."}
            )
        if pkg.expiry_date and pkg.expiry_date < timezone.localdate():
            raise ValidationError({"package": f"Package {pkg.package_code} has expired."})

        dist_code, _, _ = allocate_sequence_number(
            "CSSD_DIST", default_prefix="CDIS", default_padding=5
        )
        dist = SterileDistribution(
            distribution_code=dist_code,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(dist)
        dist.save()

        pkg.assembly_status = AssemblyStatus.ISSUED
        pkg.updated_by_id = actor.id
        pkg.save(update_fields=["assembly_status", "updated_by_id", "updated_at"])

        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.distribution.issued",
            module_code="FR-CSSD",
            resource_type="SterileDistribution",
            resource_id=dist.id,
            after_snapshot={
                "distribution_code": dist.distribution_code,
                "package_code": pkg.package_code,
                "batch_code": batch.batch_code,
                "department_id": str(dist.destination_department_id),
            },
        )
    return dist


def record_return_and_reprocess(*, request, validated_data: dict) -> CssdReturn:
    actor = request.user
    with transaction.atomic():
        pkg = SetAssemblyPackage.objects.select_for_update().get(id=validated_data["package"].id)
        ret_code, _, _ = allocate_sequence_number(
            "CSSD_RET", default_prefix="CRET", default_padding=5
        )
        ret = CssdReturn(
            return_code=ret_code,
            **validated_data,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )
        _full_clean_drf(ret)
        ret.save()

        pkg.assembly_status = AssemblyStatus.QUARANTINED
        pkg.updated_by_id = actor.id
        pkg.save(update_fields=["assembly_status", "updated_by_id", "updated_at"])

        if ret.reprocessing_triggered:
            receive_dirty_instruments(
                request=request,
                validated_data={
                    "source_department": ret.returning_department,
                    "source_location": "Returned for Reprocessing",
                    "received_at": ret.returned_at,
                    "instrument_set": pkg.instrument_set,
                    "condition_on_receipt": ret.return_condition,
                    "remarks": f"Reprocessing triggered by return {ret.return_code}: {ret.reason}",
                },
            )

        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.return.recorded",
            module_code="FR-CSSD",
            resource_type="CssdReturn",
            resource_id=ret.id,
            after_snapshot={"return_code": ret.return_code, "package_code": pkg.package_code},
        )
    return ret


def initiate_recall(*, request, batch: SterilizationBatch, reason: str) -> CssdRecall:
    actor = request.user
    now = timezone.now()
    if not reason.strip():
        raise ValidationError({"reason": "Recall reason is required."})

    with transaction.atomic():
        locked_batch = SterilizationBatch.objects.select_for_update().get(id=batch.id)
        locked_batch.cycle_status = CycleStatus.RECALLED
        locked_batch.updated_by_id = actor.id
        locked_batch.save(update_fields=["cycle_status", "updated_by_id", "updated_at"])

        locked_batch.packages.update(assembly_status=AssemblyStatus.RECALLED)
        affected_depts = list(
            SterileDistribution.objects.filter(batch=locked_batch)
            .values_list("destination_department__name", flat=True)
            .distinct()
        )

        recall_code, _, _ = allocate_sequence_number(
            "CSSD_REC_CALL", default_prefix="RCAL", default_padding=5
        )
        recall = CssdRecall.objects.create(
            recall_code=recall_code,
            batch=locked_batch,
            reason=reason.strip(),
            initiated_by_id=actor.id,
            initiated_at=now,
            status=RecallStatus.NOTIFIED if affected_depts else RecallStatus.QUARANTINED,
            affected_departments=affected_depts,
            created_by_id=actor.id,
            updated_by_id=actor.id,
        )

        record_audit_event(
            request=request,
            actor_user=actor,
            action="cssd.batch.recalled",
            module_code="FR-CSSD",
            resource_type="CssdRecall",
            resource_id=recall.id,
            after_snapshot={
                "recall_code": recall.recall_code,
                "batch_code": locked_batch.batch_code,
                "affected_departments": affected_depts,
            },
        )
    return recall
