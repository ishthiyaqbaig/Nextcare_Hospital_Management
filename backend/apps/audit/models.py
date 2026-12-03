import uuid

from django.conf import settings
from django.db import models


class AuditOutcome(models.TextChoices):
    SUCCESS = "success", "Success"
    DENIED = "denied", "Denied"
    FAILURE = "failure", "Failure"


class AppendOnlyAuditQuerySet(models.QuerySet):
    """Prevent bulk update or delete on append-only audit records via ORM."""

    def update(self, **kwargs):
        raise PermissionError("AuditEvent records are append-only and cannot be updated.")

    def delete(self):
        raise PermissionError("AuditEvent records are append-only and cannot be deleted.")


class AuditEventManager(models.Manager):
    def get_queryset(self):
        return AppendOnlyAuditQuerySet(self.model, using=self._db)


class AuditEvent(models.Model):
    """Append-only audit event ledger (modifications and deletions blocked)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_time = models.DateTimeField(auto_now_add=True, db_index=True)
    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    actor_role_code = models.CharField(max_length=50, blank=True, default="")
    action = models.CharField(max_length=80)
    module_code = models.CharField(max_length=50, db_index=True)
    resource_type = models.CharField(max_length=80)
    resource_id = models.UUIDField(null=True, blank=True)
    patient_id = models.UUIDField(null=True, blank=True, db_index=True)
    outcome = models.CharField(
        max_length=20, choices=AuditOutcome.choices, default=AuditOutcome.SUCCESS
    )
    reason = models.TextField(blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True, default="")
    request_id = models.UUIDField(null=True, blank=True, db_index=True)
    correlation_id = models.UUIDField(null=True, blank=True, db_index=True)
    before_snapshot = models.JSONField(null=True, blank=True)
    after_snapshot = models.JSONField(null=True, blank=True)
    source_system = models.CharField(max_length=60, default="nextcare")

    objects = AuditEventManager()

    class Meta:
        db_table = "audit_events"
        indexes = [
            models.Index(fields=["resource_type", "resource_id"], name="idx_audit_resource"),
            models.Index(fields=["module_code", "event_time"], name="idx_audit_mod_time"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("AuditEvent records are append-only and cannot be modified.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditEvent records are append-only and cannot be deleted.")
