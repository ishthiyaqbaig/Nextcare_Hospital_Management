from rest_framework import serializers

from .models import (
    DietCategory,
    DietOrder,
    DietOrderHistory,
    FoodQualityInspection,
    FoodWastageRecord,
    KitchenBatch,
    KitchenBatchStatus,
    MealAllocation,
    MealAllocationStatus,
    MealSchedule,
    MenuItem,
    PatientDietaryProfile,
)


class DietCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DietCategory
        fields = [
            "id",
            "code",
            "name",
            "description",
            "is_npo",
            "is_therapeutic",
            "default_restrictions",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class PatientDietaryProfileSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    preferred_category_name = serializers.CharField(
        source="preferred_diet_category.name", read_only=True, default=""
    )

    class Meta:
        model = PatientDietaryProfile
        fields = [
            "id",
            "patient",
            "patient_uhid",
            "patient_name",
            "encounter",
            "admission_reference",
            "ward_label",
            "bed_label",
            "attending_doctor",
            "preferred_diet_category",
            "preferred_category_name",
            "food_allergies",
            "food_intolerances",
            "medical_restrictions",
            "cultural_preferences",
            "nutrition_notes",
            "assessment_summary",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "patient_uhid",
            "patient_name",
            "preferred_category_name",
            "created_at",
            "updated_at",
        ]


class DietOrderHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DietOrderHistory
        fields = [
            "id",
            "previous_status",
            "new_status",
            "changed_by_id",
            "reason",
            "snapshot",
            "created_at",
        ]


class DietOrderSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    diet_category_code = serializers.CharField(source="diet_category.code", read_only=True)
    diet_category_name = serializers.CharField(source="diet_category.name", read_only=True)
    is_npo = serializers.BooleanField(source="diet_category.is_npo", read_only=True)
    history = DietOrderHistorySerializer(many=True, read_only=True)

    class Meta:
        model = DietOrder
        fields = [
            "id",
            "order_number",
            "patient",
            "patient_uhid",
            "patient_name",
            "encounter",
            "admission_reference",
            "ward_label",
            "bed_label",
            "diet_category",
            "diet_category_code",
            "diet_category_name",
            "is_npo",
            "ordering_doctor",
            "ordered_by_user_id",
            "meal_instructions",
            "food_restrictions",
            "allergy_warnings",
            "nutritional_requirements",
            "meal_frequency",
            "priority",
            "effective_date",
            "start_at",
            "end_at",
            "status",
            "clinical_notes",
            "history",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "order_number",
            "patient_uhid",
            "patient_name",
            "diet_category_code",
            "diet_category_name",
            "is_npo",
            "ordered_by_user_id",
            "status",
            "history",
            "created_at",
        ]


class DietOrderDiscontinueSerializer(serializers.Serializer):
    new_status = serializers.ChoiceField(
        choices=[("discontinued", "Discontinued"), ("cancelled", "Cancelled")],
        default="discontinued",
    )
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class MealScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = MealSchedule
        fields = [
            "id",
            "schedule_code",
            "service_date",
            "meal_slot",
            "preparation_deadline",
            "dispatch_time",
            "status",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "schedule_code", "created_at"]


class MenuItemSerializer(serializers.ModelSerializer):
    diet_category_codes = serializers.SlugRelatedField(
        source="diet_categories", slug_field="code", many=True, read_only=True
    )

    class Meta:
        model = MenuItem
        fields = [
            "id",
            "code",
            "name",
            "meal_slot",
            "diet_categories",
            "diet_category_codes",
            "ingredients",
            "allergen_tags",
            "portion_size",
            "calories_kcal",
            "protein_grams",
            "is_available",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "diet_category_codes", "created_at"]


class KitchenBatchSerializer(serializers.ModelSerializer):
    menu_item_name = serializers.CharField(source="menu_item.name", read_only=True)
    diet_category_name = serializers.CharField(source="diet_category.name", read_only=True)
    service_date = serializers.DateField(source="meal_schedule.service_date", read_only=True)
    meal_slot = serializers.CharField(source="meal_schedule.meal_slot", read_only=True)

    class Meta:
        model = KitchenBatch
        fields = [
            "id",
            "batch_number",
            "meal_schedule",
            "service_date",
            "meal_slot",
            "menu_item",
            "menu_item_name",
            "diet_category",
            "diet_category_name",
            "quantity_required",
            "quantity_prepared",
            "assigned_staff",
            "status",
            "started_at",
            "completed_at",
            "preparation_notes",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "batch_number",
            "service_date",
            "meal_slot",
            "menu_item_name",
            "diet_category_name",
            "status",
            "started_at",
            "completed_at",
            "created_at",
        ]


class KitchenBatchTransitionSerializer(serializers.Serializer):
    new_status = serializers.ChoiceField(choices=KitchenBatchStatus.choices)
    quantity_prepared = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    preparation_notes = serializers.CharField(required=False, allow_blank=True, default="")


class FoodQualityInspectionSerializer(serializers.ModelSerializer):
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)

    class Meta:
        model = FoodQualityInspection
        fields = [
            "id",
            "inspection_number",
            "batch",
            "batch_number",
            "temperature_celsius",
            "hygiene_ok",
            "observations",
            "result",
            "rejection_reason",
            "corrective_action",
            "inspector_id",
            "inspected_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "inspection_number",
            "batch_number",
            "inspector_id",
            "created_at",
        ]
        extra_kwargs = {"inspected_at": {"required": False}}


class MealAllocationSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    menu_item_name = serializers.CharField(source="menu_item.name", read_only=True)
    diet_category_name = serializers.CharField(
        source="diet_order.diet_category.name", read_only=True
    )

    class Meta:
        model = MealAllocation
        fields = [
            "id",
            "tray_number",
            "patient",
            "patient_uhid",
            "patient_name",
            "diet_order",
            "meal_schedule",
            "menu_item",
            "menu_item_name",
            "diet_category_name",
            "batch",
            "service_date",
            "meal_slot",
            "ward_label",
            "bed_label",
            "status",
            "dispatched_at",
            "delivered_at",
            "delivery_confirmed_by_name",
            "exception_reason",
            "created_at",
        ]


class MealAllocationCreateSerializer(serializers.Serializer):
    diet_order = serializers.PrimaryKeyRelatedField(queryset=DietOrder.objects.all())
    meal_schedule = serializers.PrimaryKeyRelatedField(queryset=MealSchedule.objects.all())
    menu_item = serializers.PrimaryKeyRelatedField(queryset=MenuItem.objects.all())
    batch = serializers.PrimaryKeyRelatedField(
        queryset=KitchenBatch.objects.all(), required=False, allow_null=True
    )


class MealDeliveryConfirmSerializer(serializers.Serializer):
    outcome_status = serializers.ChoiceField(
        choices=[
            (MealAllocationStatus.DELIVERED, "Delivered"),
            (MealAllocationStatus.UNDELIVERED, "Undelivered"),
            (MealAllocationStatus.REFUSED, "Patient Refused"),
            (MealAllocationStatus.RETURNED, "Returned"),
        ],
        default=MealAllocationStatus.DELIVERED,
    )
    confirmed_by_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    exception_reason = serializers.CharField(required=False, allow_blank=True, default="")


class FoodWastageRecordSerializer(serializers.ModelSerializer):
    menu_item_name = serializers.CharField(source="menu_item.name", read_only=True)

    class Meta:
        model = FoodWastageRecord
        fields = [
            "id",
            "wastage_number",
            "batch",
            "menu_item",
            "menu_item_name",
            "ward_label",
            "quantity_wasted",
            "unit",
            "reason",
            "inventory_adjustment_reference",
            "recorded_by_id",
            "approved_by_id",
            "remarks",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "wastage_number",
            "menu_item_name",
            "recorded_by_id",
            "created_at",
        ]
