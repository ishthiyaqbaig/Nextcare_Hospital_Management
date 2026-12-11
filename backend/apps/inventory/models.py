import uuid

from django.db import models
from django.db.models import Q


class StoreType(models.TextChoices):
    PHARMACY = "pharmacy", "Pharmacy"
    GENERAL = "general", "General"
    CENTRAL = "central", "Central"
    DEPARTMENT = "department", "Department"


class StockBatchStatus(models.TextChoices):
    AVAILABLE = "available", "Available"
    QUARANTINED = "quarantined", "Quarantined"
    EXPIRED = "expired", "Expired"
    BLOCKED = "blocked", "Blocked"


class Store(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store_code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=120)
    location_description = models.CharField(max_length=200, blank=True, null=True)
    store_type = models.CharField(max_length=40, choices=StoreType.choices)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "stores"
        ordering = ["store_code"]

    def __str__(self) -> str:
        return f"{self.store_code} — {self.name}"


class InventoryItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    item_code = models.CharField(max_length=60, unique=True)
    item_name = models.CharField(max_length=180)
    category = models.CharField(max_length=60)
    unit_of_measure = models.CharField(max_length=30)
    reorder_level = models.DecimalField(max_digits=12, decimal_places=3)
    is_batch_tracked = models.BooleanField(default=False)
    is_expiry_tracked = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "inventory_items"
        ordering = ["item_code"]
        constraints = [
            models.CheckConstraint(
                condition=Q(reorder_level__gte=0),
                name="ck_inventory_item_reorder_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.item_code} — {self.item_name}"


class StockBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    inventory_item = models.ForeignKey(
        InventoryItem, on_delete=models.PROTECT, related_name="stock_batches"
    )
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="stock_batches")
    batch_number = models.CharField(max_length=80, blank=True, null=True)
    received_at = models.DateTimeField()
    expiry_date = models.DateField(blank=True, null=True)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    quantity_on_hand = models.DecimalField(max_digits=12, decimal_places=3)
    status = models.CharField(
        max_length=20,
        choices=StockBatchStatus.choices,
        default=StockBatchStatus.AVAILABLE,
    )

    class Meta:
        db_table = "stock_batches"
        ordering = ["expiry_date", "batch_number", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(unit_cost__gte=0), name="ck_stock_batch_cost_nonneg"
            ),
            models.CheckConstraint(
                condition=Q(quantity_on_hand__gte=0),
                name="ck_stock_batch_qty_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.inventory_item.item_code} / {self.batch_number or self.pk}"
