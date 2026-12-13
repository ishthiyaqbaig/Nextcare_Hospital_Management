from celery import shared_task

from apps.integration.models import IntegrationOutbox, OutboxStatus

from .services import consume_settlement_outbox


@shared_task(name="apps.finance.tasks.consume_pending_settlement_outbox", ignore_result=True)
def consume_pending_settlement_outbox(limit=50, outbox_id=None):
    rows = IntegrationOutbox.objects.filter(
        event_type__in=("ins.claim.settled.v1", "gov.claim.settled.v1"),
        status=OutboxStatus.PENDING,
    )
    ids = [outbox_id] if outbox_id else list(rows.order_by("available_at").values_list("id", flat=True)[:max(1, int(limit))])
    results = {"processed": 0, "idempotent": 0, "pending": 0}
    for event_id in ids:
        result = consume_settlement_outbox(event_id)
        results[result] = results.get(result, 0) + 1
    return results
