from decimal import Decimal

from rest_framework import serializers

from .models import InventoryItem, StockBatch, Store


class StoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        fields = [
            "id",
            "store_code",
            "name",
            "location_description",
            "store_type",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class StoreCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        fields = ["store_code", "name", "location_description", "store_type", "is_active"]
        extra_kwargs = {"is_active": {"required": False}}

    def validate_store_code(self, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("store_code must be non-empty.")
        return value

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("name must be non-empty.")
        return value

    def validate_location_description(self, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class StorePatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    location_description = serializers.CharField(
        max_length=200, allow_blank=True, allow_null=True, required=False
    )
    store_type = serializers.ChoiceField(choices=Store._meta.get_field("store_type").choices, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("name must be non-empty.")
        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one store field must be provided.")
        return attrs

    def validate_location_description(self, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class InventoryItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryItem
        fields = [
            "id",
            "item_code",
            "item_name",
            "category",
            "unit_of_measure",
            "reorder_level",
            "is_batch_tracked",
            "is_expiry_tracked",
            "is_active",
        ]
        read_only_fields = ["id"]


class InventoryItemCreateSerializer(serializers.ModelSerializer):
    reorder_level = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0"))

    class Meta:
        model = InventoryItem
        fields = [
            "item_code",
            "item_name",
            "category",
            "unit_of_measure",
            "reorder_level",
            "is_batch_tracked",
            "is_expiry_tracked",
            "is_active",
        ]
        extra_kwargs = {
            "is_batch_tracked": {"required": False},
            "is_expiry_tracked": {"required": False},
            "is_active": {"required": False},
        }

    def validate_item_code(self, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("item_code must be non-empty.")
        return value

    def validate_item_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("item_name must be non-empty.")
        return value

    def validate_category(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("category must be non-empty.")
        return value

    def validate_unit_of_measure(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("unit_of_measure must be non-empty.")
        return value


class InventoryItemPatchSerializer(serializers.Serializer):
    item_name = serializers.CharField(max_length=180, required=False)
    category = serializers.CharField(max_length=60, required=False)
    unit_of_measure = serializers.CharField(max_length=30, required=False)
    reorder_level = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0"), required=False
    )
    is_batch_tracked = serializers.BooleanField(required=False)
    is_expiry_tracked = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)

    def validate_item_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("item_name must be non-empty.")
        return value

    def validate_category(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("category must be non-empty.")
        return value

    def validate_unit_of_measure(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("unit_of_measure must be non-empty.")
        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one item field must be provided.")
        return attrs


class StockBatchSerializer(serializers.ModelSerializer):
    inventory_item_id = serializers.UUIDField(read_only=True)
    store_id = serializers.UUIDField(read_only=True)
    item_code = serializers.CharField(source="inventory_item.item_code", read_only=True)
    item_name = serializers.CharField(source="inventory_item.item_name", read_only=True)
    store_code = serializers.CharField(source="store.store_code", read_only=True)
    store_name = serializers.CharField(source="store.name", read_only=True)

    class Meta:
        model = StockBatch
        fields = [
            "id",
            "inventory_item_id",
            "item_code",
            "item_name",
            "store_id",
            "store_code",
            "store_name",
            "batch_number",
            "received_at",
            "expiry_date",
            "unit_cost",
            "quantity_on_hand",
            "status",
        ]
        read_only_fields = fields
