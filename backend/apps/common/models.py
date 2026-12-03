import uuid

from django.apps import apps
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
