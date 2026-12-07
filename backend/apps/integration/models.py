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
    idempotency_key = models.CharField(max_length=120, null=True, blank=True)
    payload_sha256 = models.CharField(max_length=64, null=True, blank=True)
    payload = models.JSONField(null=True, blank=True)
    replayed_from_inbox = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="replay_children",
    )
    attempt_count = models.PositiveIntegerField(default=1)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=InboxStatus.choices, default=InboxStatus.RECEIVED
    )
    reason_code = models.CharField(max_length=80, blank=True, default="")
    failure_reason = models.TextField(blank=True, default="")
    correlation_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "integration_inbox"
        constraints = [
            models.UniqueConstraint(
                fields=["consumer_name", "event_id"],
                name="uq_inbox_consumer_event",
            ),
            models.UniqueConstraint(
                fields=["consumer_name", "idempotency_key"],
                condition=(
                    models.Q(idempotency_key__isnull=False)
                    & ~models.Q(status=InboxStatus.REJECTED)
                ),
                name="uq_inbox_consumer_active_idempotency",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_count__gte=1),
                name="ck_inbox_attempt_count_gte_1",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(idempotency_key__isnull=True)
                    | ~models.Q(idempotency_key="")
                ),
                name="ck_inbox_idemp_key_non_blank",
            ),
        ]

    @staticmethod
    def normalize_idempotency_key(value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed if trimmed else None

    def clean(self):
        super().clean()
        self.idempotency_key = self.normalize_idempotency_key(self.idempotency_key)

    def save(self, *args, **kwargs):
        self.idempotency_key = self.normalize_idempotency_key(self.idempotency_key)
        super().save(*args, **kwargs)
