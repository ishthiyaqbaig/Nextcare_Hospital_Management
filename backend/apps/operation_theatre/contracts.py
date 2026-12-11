"""Typed cross-module FR-OT contracts and fail-closed CSSD / Inventory adapters."""

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.apps import apps as django_apps
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.administration.models import SystemConfiguration
from apps.common.exceptions import NextCareApiError

from .models import ACTIVE_OT_SLOT_STATUSES, OtSurgery, SterileBatchValidationStatus


@dataclass(frozen=True)
class CssdBatchValidationResult:
    status: str
    contract_source: str
    sterilized_at: Any
    expires_at: Any
    details: dict[str, Any]


@dataclass(frozen=True)
class InventoryConsumptionResult:
    contract_source: str
    contract_reference: str
    item_name: str
    unit_of_measure: str


def validate_cssd_sterile_batch_contract(
    *,
    hospital_id: uuid.UUID,
    batch_number: str,
    instrument_pack_code: str,
    now=None,
) -> CssdBatchValidationResult:
    """Validate sterile instrument batch via FR-CSSD contract or approved policy; fail closed."""
    ts = now or timezone.now()
    clean_batch = batch_number.strip()
    clean_pack = instrument_pack_code.strip()

    if django_apps.is_installed("apps.cssd"):
        from apps.cssd import contracts as cssd_contracts  # type: ignore

        fn = getattr(cssd_contracts, "validate_sterile_batch_for_ot", None)
        if fn is None:
            raise NextCareApiError(
                code="CSSD_CONTRACT_UNAVAILABLE",
                message="FR-CSSD validate_sterile_batch_for_ot contract is unavailable; cannot verify sterility.",
                status_code=424,
            )
        res = fn(
            hospital_id=hospital_id,
            batch_number=clean_batch,
            instrument_pack_code=clean_pack,
            at=ts,
        )
        return CssdBatchValidationResult(
            status=str(res["status"]),
            contract_source="apps.cssd.contracts",
            sterilized_at=res.get("sterilized_at"),
            expires_at=res.get("expires_at"),
            details=dict(res.get("details") or {}),
        )

    cfg = (
        SystemConfiguration.objects.filter(
            config_key="ot.approved_cssd_sterile_batch_contract",
            is_active=True,
            effective_from__lte=ts,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=ts))
        .order_by("-effective_from")
        .first()
    )
    if cfg is None or not isinstance(cfg.config_value, dict):
        raise NextCareApiError(
            code="CSSD_CONTRACT_UNAVAILABLE",
            message="FR-CSSD sterile-batch validation contract is unavailable; surgical safety gate fails closed.",
            status_code=424,
        )

    batches = cfg.config_value.get("batches")
    if not isinstance(batches, dict) or not cfg.config_value.get("contract_approved"):
        raise NextCareApiError(
            code="CSSD_CONTRACT_UNAVAILABLE",
            message="Approved FR-CSSD batch contract is not active.",
            status_code=424,
        )

    entry = batches.get(clean_batch)
    if not isinstance(entry, dict) or (
        entry.get("instrument_pack_code")
        and str(entry.get("instrument_pack_code")).strip() != clean_pack
    ):
        raise NextCareApiError(
            code="STERILE_BATCH_NOT_FOUND",
            message=f"Sterile batch '{clean_batch}' for pack '{clean_pack}' was not found in approved CSSD contract.",
            status_code=409,
        )

    raw_status = str(entry.get("status") or "").strip().lower()
    if raw_status == SterileBatchValidationStatus.RECALLED:
        raise NextCareApiError(
            code="STERILE_BATCH_RECALLED",
            message=f"Sterile batch '{clean_batch}' has been recalled and cannot enter OT.",
            status_code=409,
        )
    if raw_status == SterileBatchValidationStatus.FAILED:
        raise NextCareApiError(
            code="STERILE_BATCH_FAILED",
            message=f"Sterile batch '{clean_batch}' failed biological/sterility validation.",
            status_code=409,
        )
    expires_raw = entry.get("expires_at")
    expires_at = parse_datetime(str(expires_raw)) if expires_raw else None
    if raw_status == SterileBatchValidationStatus.EXPIRED or (
        expires_at is not None and expires_at <= ts
    ):
        raise NextCareApiError(
            code="STERILE_BATCH_EXPIRED",
            message=f"Sterile batch '{clean_batch}' sterility window has expired.",
            status_code=409,
        )
    if raw_status not in ("verified", "sterile_released", "released"):
        raise NextCareApiError(
            code="STERILE_BATCH_INVALID",
            message=f"Sterile batch '{clean_batch}' status '{raw_status}' is not sterile-released.",
            status_code=409,
        )

    sterilized_raw = entry.get("sterilized_at")
    sterilized_at = parse_datetime(str(sterilized_raw)) if sterilized_raw else None
    return CssdBatchValidationResult(
        status=SterileBatchValidationStatus.VERIFIED,
        contract_source="system_configuration:ot.approved_cssd_sterile_batch_contract",
        sterilized_at=sterilized_at,
        expires_at=expires_at,
        details={"batch_number": clean_batch, "pack_code": clean_pack, "raw_status": raw_status},
    )


def consume_ot_inventory_contract(
    *,
    hospital_id: uuid.UUID,
    surgery_id: uuid.UUID,
    item_code: str,
    lot_number: str,
    quantity: Decimal,
    actor_user_id: uuid.UUID,
    correlation_id: uuid.UUID,
    now=None,
) -> InventoryConsumptionResult:
    """Validate and trace OT stock consumption via FR-INV contract or approved policy; fail closed."""
    ts = now or timezone.now()
    clean_code = item_code.strip()
    clean_lot = lot_number.strip()

    if django_apps.is_installed("apps.inventory"):
        from apps.inventory import contracts as inv_contracts  # type: ignore

        fn = getattr(inv_contracts, "consume_stock_for_ot", None)
        if fn is None:
            raise NextCareApiError(
                code="INVENTORY_CONTRACT_UNAVAILABLE",
                message="FR-INV consume_stock_for_ot contract is unavailable.",
                status_code=424,
            )
        res = fn(
            hospital_id=hospital_id,
            surgery_id=surgery_id,
            item_code=clean_code,
            lot_number=clean_lot,
            quantity=quantity,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
        )
        return InventoryConsumptionResult(
            contract_source="apps.inventory.contracts",
            contract_reference=str(res.get("issue_reference") or clean_lot),
            item_name=str(res.get("item_name") or clean_code),
            unit_of_measure=str(res.get("unit_of_measure") or "unit"),
        )

    cfg = (
        SystemConfiguration.objects.filter(
            config_key="ot.approved_inventory_contract",
            is_active=True,
            effective_from__lte=ts,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=ts))
        .order_by("-effective_from")
        .first()
    )
    if cfg is None or not isinstance(cfg.config_value, dict):
        raise NextCareApiError(
            code="INVENTORY_CONTRACT_UNAVAILABLE",
            message="FR-INV inventory consumption contract is unavailable; cannot record unverified stock decrement.",
            status_code=424,
        )

    items = cfg.config_value.get("items")
    if not isinstance(items, dict) or not cfg.config_value.get("contract_approved"):
        raise NextCareApiError(
            code="INVENTORY_CONTRACT_UNAVAILABLE",
            message="Approved FR-INV inventory contract is not active.",
            status_code=424,
        )

    item_cfg = items.get(clean_code)
    if not isinstance(item_cfg, dict) or not item_cfg.get("is_active", True):
        raise NextCareApiError(
            code="INVENTORY_ITEM_NOT_APPROVED",
            message=f"Inventory item '{clean_code}' is not registered/active in approved OT inventory contract.",
            status_code=409,
        )
    allowed_lots = item_cfg.get("lots")
    if isinstance(allowed_lots, dict) and clean_lot not in allowed_lots:
        raise NextCareApiError(
            code="INVENTORY_LOT_NOT_AVAILABLE",
            message=f"Lot '{clean_lot}' for item '{clean_code}' is not available in approved OT inventory contract.",
            status_code=409,
        )
    if isinstance(allowed_lots, dict):
        lot_meta = allowed_lots[clean_lot]
        if isinstance(lot_meta, dict) and lot_meta.get("available_qty") is not None:
            avail = Decimal(str(lot_meta["available_qty"]))
            if quantity > avail:
                raise NextCareApiError(
                    code="INSUFFICIENT_LOT_STOCK",
                    message=f"Requested {quantity} exceeds available lot quantity {avail} for '{clean_code}'.",
                    status_code=409,
                )

    return InventoryConsumptionResult(
        contract_source="system_configuration:ot.approved_inventory_contract",
        contract_reference=f"INV:{clean_code}:{clean_lot}",
        item_name=str(item_cfg.get("item_name") or clean_code)[:160],
        unit_of_measure=str(item_cfg.get("unit_of_measure") or "unit")[:30],
    )


def get_ot_surgeries_summary_for_admission(*, admission_id: uuid.UUID) -> list[dict[str, Any]]:
    """Read-only OT surgery summary consumed by IPD, Nursing, and EMR."""
    return [
        {
            "surgery_id": str(s.id),
            "surgery_number": s.surgery_number,
            "procedure_name": s.procedure_name,
            "status": s.status,
            "urgency": s.urgency,
            "ot_room_code": s.ot_room.room_code,
            "scheduled_start_at": s.scheduled_start_at.isoformat(),
            "scheduled_end_at": s.scheduled_end_at.isoformat(),
            "who_checklist_completed": s.who_checklist_completed,
            "cssd_sterile_verified": s.cssd_sterile_verified,
        }
        for s in OtSurgery.objects.select_related("ot_room")
        .filter(admission_id=admission_id)
        .order_by("-scheduled_start_at")
    ]


def has_active_ot_surgery_for_patient(*, hospital_id: uuid.UUID, patient_id: uuid.UUID) -> bool:
    return OtSurgery.objects.filter(
        hospital_id=hospital_id,
        patient_id=patient_id,
        status__in=list(ACTIVE_OT_SLOT_STATUSES),
    ).exists()


FR_OT_DEFERRED_DEPENDENCIES = (
    "FR-ICU (Automated postoperative PACU-to-ICU handoff contract): apps.icu is installed, while apps.icu.contracts.admit_from_ot_recovery_contract remains unimplemented; discharge_from_recovery fails closed with 424 ICU_HANDOFF_DEFERRED unless an authorized handoff contract allocates/verifies the ICU stay.",
    "FR-CSSD (Developer D) & FR-INV (Developer A): integrated via fail-closed contracts in apps.operation_theatre.contracts.",
)
