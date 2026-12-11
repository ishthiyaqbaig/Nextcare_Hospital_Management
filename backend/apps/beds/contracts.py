"""Typed programmatic & event integration contracts for IPD, Nursing, ER, and Housekeeping (FR-HSK)."""

import uuid
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.integration.models import InboxStatus, IntegrationInbox

from .models import Bed, BedEventType, BedStatus, BedTransferHistory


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


def consume_housekeeping_cleaning_completed_event(
    *, payload: dict[str, Any], actor_user=None
) -> dict[str, Any]:
    """Idempotent IntegrationInbox contract for Developer D FR-HSK (`hsk.bed_cleaning_completed.v1`).

    Marks an unclean bed cleanly `available` + `is_clean=True` only when the bed is
    currently in `cleaning_required` or `cleaning_in_progress`.
    """
    event_id_raw = str(payload.get("event_id") or "").strip()
    bed_id_raw = str(payload.get("bed_id") or "").strip()
    if not event_id_raw or not bed_id_raw:
        raise ValueError("Payload requires non-empty event_id and bed_id.")
    event_uuid = uuid.UUID(event_id_raw)
    bed_uuid = uuid.UUID(bed_id_raw)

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
