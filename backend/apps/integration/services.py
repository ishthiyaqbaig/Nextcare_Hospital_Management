import logging
import uuid

from django.conf import settings
from kombu.exceptions import KombuError
from redis.exceptions import RedisError

from apps.integration.models import IntegrationOutbox, OutboxStatus

logger = logging.getLogger("nextcare.integration")

SUPPORTED_OUTBOX_EVENT_TYPES = {
    "billing.charge_requested.v1": "apps.billing.tasks.consume_pending_charge_outbox",
    "ins.claim.settled.v1": "apps.finance.tasks.consume_pending_settlement_outbox",
    "gov.claim.settled.v1": "apps.finance.tasks.consume_pending_settlement_outbox",
}


def get_outbox_dispatch_queue() -> str:
    """Return the configured Celery queue for the active environment."""
    queue = (getattr(settings, "CELERY_TASK_DEFAULT_QUEUE", "celery") or "celery").strip()
    return queue or "celery"


def schedule_outbox_dispatch(outbox_id: uuid.UUID | str) -> bool:
    """Enqueue asynchronous post-commit dispatch for a pending transactional outbox row.

    Expected broker/transport connectivity failures are logged cleanly without PHI and
    return False so the already-committed domain transaction stays durable and
    recoverable via periodic Celery Beat sweeps. Programming errors propagate loudly.
    """
    if isinstance(outbox_id, uuid.UUID):
        normalized_id = outbox_id
    elif isinstance(outbox_id, str):
        normalized_id = uuid.UUID(outbox_id)
    else:
        raise TypeError("outbox_id must be a UUID or UUID string.")

    outbox = (
        IntegrationOutbox.objects.filter(id=normalized_id)
        .only("id", "event_type", "status", "correlation_id")
        .first()
    )
    if outbox is None or outbox.status != OutboxStatus.PENDING:
        return False

    task_path = SUPPORTED_OUTBOX_EVENT_TYPES.get(outbox.event_type)
    if task_path is None:
        logger.warning(
            "No outbox dispatcher registered for event_type=%s outbox_id=%s correlation_id=%s",
            outbox.event_type,
            outbox.id,
            outbox.correlation_id,
        )
        return False

    from config.celery import app as celery_app

    task = celery_app.tasks.get(task_path)
    if task is None:
        celery_app.loader.import_default_modules()
        task = celery_app.tasks.get(task_path)

    queue_name = get_outbox_dispatch_queue()
    try:
        if task is not None:
            task.apply_async(
                kwargs={"outbox_id": str(outbox.id)},
                queue=queue_name,
                retry=False,
                ignore_result=True,
            )
        else:
            celery_app.send_task(
                task_path,
                kwargs={"outbox_id": str(outbox.id)},
                queue=queue_name,
                retry=False,
                ignore_result=True,
            )
        return True
    except (KombuError, RedisError, ConnectionError, TimeoutError, OSError) as exc:
        logger.warning(
            "Outbox broker dispatch deferred outbox_id=%s event_type=%s correlation_id=%s queue=%s error=%s",
            outbox.id,
            outbox.event_type,
            outbox.correlation_id,
            queue_name,
            exc.__class__.__name__,
        )
        return False
