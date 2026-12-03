import uuid

from django.db import models


class OutboxStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PROCESSING = "processing", "Processing"
    PUBLISHED = "published", "Published"
    DEAD = "dead", "Dead Letter"


class InboxStatus(models.TextChoices):
    RECEIVED = "received", "Received"
    PROCESSED = "processed", "Processed"
    REJECTED = "rejected", "Rejected"


class IntegrationOutbox(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.UUIDField(unique=True, default=uuid.uuid4)
    event_type = models.CharField(max_length=120, db_index=True)
    schema_version = models.PositiveSmallIntegerField(default=1)
    aggregate_type = models.CharField(max_length=80)
    aggregate_id = models.UUIDField(db_index=True)
    payload = models.JSONField()
    occurred_at = models.DateTimeField()
    available_at = models.DateTimeField()
    published_at = models.DateTimeField(null=True, blank=True)
    attempt_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20, choices=OutboxStatus.choices, default=OutboxStatus.PENDING
    )
    last_error_code = models.CharField(max_length=80, blank=True, default="")
    correlation_id = models.UUIDField(db_index=True)

    class Meta:
        db_table = "integration_outbox"
        indexes = [
            models.Index(fields=["status", "available_at"], name="idx_outbox_status_avail"),
            models.Index(fields=["aggregate_type", "aggregate_id"], name="idx_outbox_agg"),
        ]


class IntegrationInbox(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    consumer_name = models.CharField(max_length=80)
    event_id = models.UUIDField()
    event_type = models.CharField(max_length=120)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=InboxStatus.choices, default=InboxStatus.RECEIVED
    )
    failure_reason = models.TextField(blank=True, default="")
    correlation_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "integration_inbox"
        constraints = [
            models.UniqueConstraint(
                fields=["consumer_name", "event_id"],
                name="uq_inbox_consumer_event",
            )
        ]
