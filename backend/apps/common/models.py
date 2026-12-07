import uuid

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class BaseUUIDModel(models.Model):
    """Abstract base with UUID primary key and timezone-aware timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class DecoupledAuditableModel(BaseUUIDModel):
    """Abstract base storing user attribution UUIDs without circular migration FKs.

    Tradeoff: created_by_id / updated_by_id omit a DB-level FK to iam_users so
    administration can migrate cleanly before iam; clean() validates existence
    at the application layer when an actor UUID is supplied.
    """

    created_by_id = models.UUIDField(null=True, blank=True, db_index=True)
    updated_by_id = models.UUIDField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        UserModel = apps.get_model("iam", "User")
        for field_name in ("created_by_id", "updated_by_id"):
            actor_id = getattr(self, field_name)
            if actor_id is not None and not UserModel.objects.filter(id=actor_id).exists():
                raise ValidationError({field_name: "Referenced actor user does not exist."})


class IdempotencyStatus(models.TextChoices):
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    FAILED_ROLLED_BACK = "failed_rolled_back", "Failed / Rolled Back"


class RequestIdempotency(BaseUUIDModel):
    """Two-phase fenced idempotency ledger scoped by (scope, actor_user, key)."""

    scope = models.CharField(max_length=120)
    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="idempotency_records",
    )
    idempotency_key = models.CharField(max_length=120)
    request_sha256 = models.CharField(max_length=64)
    status = models.CharField(
        max_length=24,
        choices=IdempotencyStatus.choices,
        default=IdempotencyStatus.IN_PROGRESS,
    )
    lease_token = models.UUIDField(default=uuid.uuid4)
    lock_expires_at = models.DateTimeField()
    response_status = models.PositiveSmallIntegerField(null=True, blank=True)
    response_body = models.JSONField(null=True, blank=True)
    error_code = models.CharField(max_length=80, blank=True, default="")
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "request_idempotency"
        constraints = [
            models.UniqueConstraint(
                fields=["scope", "actor_user", "idempotency_key"],
                name="uq_req_idempotency_scope_actor_key",
            )
        ]
        indexes = [
            models.Index(
                fields=["status", "lock_expires_at"],
                name="idx_req_idemp_status_lock",
            ),
            models.Index(
                fields=["expires_at"],
                name="idx_req_idemp_expires_at",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.scope}:{self.actor_user_id}:{self.idempotency_key} ({self.status})"
