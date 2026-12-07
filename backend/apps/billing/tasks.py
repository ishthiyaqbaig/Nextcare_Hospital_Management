from celery import shared_task
from django.apps import apps as django_apps
from django.db import transaction
from django.utils import timezone

from apps.iam.models import PermissionAction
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


@shared_task(
    name="apps.billing.tasks.consume_pending_charge_outbox",
    ignore_result=True,
)
def consume_pending_charge_outbox(
    limit: int = 50, outbox_id: str | None = None
) -> dict:
    """Poll and consume pending billing.charge_requested.v1 outbox rows safely."""
    base_qs = IntegrationOutbox.objects.filter(
        event_type="billing.charge_requested.v1",
        status=OutboxStatus.PENDING,
    )
    if outbox_id is not None:
        candidate_ids = list(
            base_qs.filter(id=outbox_id).values_list("id", flat=True)[:1]
        )
    else:
        bounded_limit = max(1, int(limit))
        candidate_ids = list(
            base_qs.order_by("available_at", "occurred_at")
            .values_list("id", flat=True)[:bounded_limit]
        )

    processed = 0
    rejected = 0
    deduplicated = 0

    for row_id in candidate_ids:
        with transaction.atomic():
            outbox_row = (
                IntegrationOutbox.objects.select_for_update(skip_locked=True)
                .filter(
                    id=row_id,
                    event_type="billing.charge_requested.v1",
                    status=OutboxStatus.PENDING,
                )
                .first()
            )
            if outbox_row is None:
                continue

            res = consume_billing_charge_requested_event(outbox_row.payload)
            if res.status == "processed":
                outbox_row.status = OutboxStatus.PUBLISHED
                outbox_row.published_at = outbox_row.published_at or timezone.now()
                outbox_row.save(update_fields=["status", "published_at"])
                processed += 1
            elif res.status == "idempotent":
                outbox_row.status = OutboxStatus.PUBLISHED
                outbox_row.published_at = outbox_row.published_at or timezone.now()
                outbox_row.save(update_fields=["status", "published_at"])
                deduplicated += 1
            else:
                outbox_row.attempt_count += 1
                outbox_row.last_error_code = res.reason_code[:80]
                outbox_row.status = OutboxStatus.DEAD
                outbox_row.save(
                    update_fields=["attempt_count", "last_error_code", "status"]
                )
                if django_apps.is_installed("apps.notifications"):
                    from apps.notifications.models import NotificationPriority
                    from apps.notifications.services import try_notify_scoped_recipients

                    try_notify_scoped_recipients(
                        workspace_slug="administration",
                        required_permission=(
                            "FR-BIL",
                            "reconciliation",
                            PermissionAction.UPDATE,
                        ),
                        event_type="sys.processing_failure",
                        event_key=f"sys-outbox-dead-{outbox_row.id}",
                        title="Background charge dispatch halted",
                        message=(
                            f"Charge event halted ({outbox_row.last_error_code}); "
                            "review Billing Reconciliation queue."
                        ),
                        resource_type="billing_charge_request",
                        resource_id=outbox_row.id,
                        module_code="FR-SYS",
                        priority=NotificationPriority.HIGH,
                        action_path="/portal/administration",
                        correlation_id=outbox_row.correlation_id,
                    )
                rejected += 1

    return {
        "processed": processed,
        "deduplicated": deduplicated,
        "rejected": rejected,
    }
