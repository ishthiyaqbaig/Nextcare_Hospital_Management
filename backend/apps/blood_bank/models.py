from django.conf import settings
from django.db import models

from apps.common.models import BaseUUIDModel


class BloodRequest(BaseUUIDModel):
    """Clinician request intake. Fulfillment requires a separate approved workflow."""

    encounter = models.ForeignKey("opd.Encounter", on_delete=models.PROTECT)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    component = models.CharField(max_length=120)
    quantity = models.PositiveSmallIntegerField()
    indication = models.TextField()
    priority = models.CharField(
        max_length=12, choices=[("routine", "Routine"), ("urgent", "Urgent")]
    )
    submission_id = models.UUIDField()

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["encounter", "requested_by", "submission_id"],
                name="uq_bbk_request_submission",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="ck_bbk_request_quantity"
            ),
        ]
