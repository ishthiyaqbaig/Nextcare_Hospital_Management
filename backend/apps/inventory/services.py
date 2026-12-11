from django.db import IntegrityError, transaction
from rest_framework.exceptions import ValidationError

from apps.common.audit import record_audit_event

from .models import InventoryItem, Store


def _record_change(request, *, action: str, resource_type: str, obj, snapshot: dict) -> None:
    record_audit_event(
        request=request,
        actor_user=request.user,
        action=action,
        module_code="FR-INV",
        resource_type=resource_type,
        resource_id=obj.id,
        after_snapshot=snapshot,
    )


def create_store(*, request, data: dict) -> Store:
    try:
        with transaction.atomic():
            store = Store.objects.create(**data)
            _record_change(
                request,
                action="inventory.store.created",
                resource_type="Store",
                obj=store,
                snapshot={"store_code": store.store_code, "store_type": store.store_type},
            )
    except IntegrityError as exc:
        raise ValidationError({"store_code": "A store with this code already exists."}) from exc
    return store


def update_store(*, request, store: Store, data: dict) -> Store:
    before = {"name": store.name, "store_type": store.store_type, "is_active": store.is_active}
    for field, value in data.items():
        setattr(store, field, value)
    try:
        with transaction.atomic():
            store.save(update_fields=[*data.keys()])
            _record_change(
                request,
                action="inventory.store.updated",
                resource_type="Store",
                obj=store,
                snapshot={**before, **data},
            )
    except IntegrityError as exc:
        raise ValidationError("Store update conflicts with an existing record.") from exc
    return store


def create_inventory_item(*, request, data: dict) -> InventoryItem:
    try:
        with transaction.atomic():
            item = InventoryItem.objects.create(**data)
            _record_change(
                request,
                action="inventory.item.created",
                resource_type="InventoryItem",
                obj=item,
                snapshot={"item_code": item.item_code, "category": item.category},
            )
    except IntegrityError as exc:
        raise ValidationError({"item_code": "An item with this code already exists."}) from exc
    return item


def update_inventory_item(*, request, item: InventoryItem, data: dict) -> InventoryItem:
    before = {
        "item_name": item.item_name,
        "category": item.category,
        "unit_of_measure": item.unit_of_measure,
        "reorder_level": str(item.reorder_level),
        "is_active": item.is_active,
    }
    for field, value in data.items():
        setattr(item, field, value)
    try:
        with transaction.atomic():
            item.save(update_fields=list(data.keys()))
            _record_change(
                request,
                action="inventory.item.updated",
                resource_type="InventoryItem",
                obj=item,
                snapshot={**before, **{k: str(v) if k == "reorder_level" else v for k, v in data.items()}},
            )
    except IntegrityError as exc:
        raise ValidationError("Item update conflicts with an existing record.") from exc
    return item
