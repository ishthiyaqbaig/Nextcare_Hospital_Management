import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class NotificationPriority(models.TextChoices):
    NORMAL = "normal", "Normal"
    HIGH = "high", "High"
    URGENT = "urgent", "Urgent"


class Notification(models.Model):
    """Durable recipient-scoped in-app notification without clinical/PHI payloads."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    event_key = models.CharField(max_length=180)
    event_type = models.CharField(max_length=100, db_index=True)
    module_code = models.CharField(max_length=50, blank=True, default="")
    resource_type = models.CharField(max_length=80)
    resource_id = models.UUIDField(null=True, blank=True)
    workspace_slug = models.CharField(
        max_length=60, blank=True, default="", db_index=True
    )
    department_id = models.UUIDField(null=True, blank=True, db_index=True)
    title = models.CharField(max_length=160)
    message = models.CharField(max_length=400)
    priority = models.CharField(
        max_length=20,
        choices=NotificationPriority.choices,
        default=NotificationPriority.NORMAL,
    )
    action_path = models.CharField(max_length=200, blank=True, default="")
    correlation_id = models.UUIDField(null=True, blank=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["recipient_user", "read_at", "-created_at"],
                name="idx_notif_recip_read_crt",
            ),
            models.Index(
                fields=["recipient_user", "workspace_slug", "-created_at"],
                name="idx_notif_recip_ws_crt",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient_user", "event_key"],
                name="uq_notif_recipient_event_key",
            ),
            models.CheckConstraint(
                condition=~Q(event_key="") & ~Q(title="") & ~Q(message=""),
                name="chk_notif_non_empty",
            ),
        ]

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def __str__(self) -> str:
        return f"{self.event_type} -> {self.recipient_user_id} ({self.event_key})"
