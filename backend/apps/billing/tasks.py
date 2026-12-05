from celery import shared_task

from apps.integration.models import IntegrationOutbox, OutboxStatus

from .services import consume_billing_charge_requested_event


@shared_task(
    name="apps.billing.tasks.process_billing_charge_requested_event",
    autoretry_for=(),
)
def process_billing_charge_requested_event(payload: dict) -> dict:
    """Celery task wrapper consuming a single billing.charge_requested.v1 event."""
    result = consume_billing_charge_requested_event(payload)
    return {
        "status": result.status,
        "inbox_id": str(result.inbox.id),
        "charge_request_id": (
            str(result.charge_request.id) if result.charge_request else None
        ),
        "reason_code": result.reason_code,
        "deduplicated_by": result.deduplicated_by,
    }


@shared_task(name="apps.billing.tasks.consume_pending_charge_outbox")
def consume_pending_charge_outbox(limit: int = 50) -> dict:
    """Poll and consume pending billing.charge_requested.v1 outbox rows safely."""
    pending_rows = list(
        IntegrationOutbox.objects.filter(
            event_type="billing.charge_requested.v1",
            status=OutboxStatus.PENDING,
        ).order_by("available_at", "occurred_at")[:limit]
    )
    processed = 0
    rejected = 0
    deduplicated = 0

    for outbox_row in pending_rows:
        res = consume_billing_charge_requested_event(outbox_row.payload)
        if res.status == "processed":
            outbox_row.status = OutboxStatus.PUBLISHED
            outbox_row.save(update_fields=["status"])
            processed += 1
        elif res.status == "idempotent":
            outbox_row.status = OutboxStatus.PUBLISHED
            outbox_row.save(update_fields=["status"])
            deduplicated += 1
        else:
            outbox_row.attempt_count += 1
            outbox_row.last_error_code = res.reason_code[:80]
            outbox_row.status = OutboxStatus.DEAD
            outbox_row.save(
                update_fields=["attempt_count", "last_error_code", "status"]
            )
            rejected += 1

    return {
        "processed": processed,
        "deduplicated": deduplicated,
        "rejected": rejected,
    }
