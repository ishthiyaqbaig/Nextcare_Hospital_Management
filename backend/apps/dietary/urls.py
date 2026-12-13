from django.urls import path

from .views import (
    DietaryOverviewView,
    DietaryReportExportView,
    DietCategoryListCreateView,
    DietOrderDiscontinueView,
    DietOrderListCreateView,
    FoodQualityInspectionListCreateView,
    FoodWastageListCreateView,
    KitchenBatchListCreateView,
    KitchenBatchTransitionView,
    MealAllocationListCreateView,
    MealDeliveryConfirmView,
    MealDispatchView,
    MealScheduleListCreateView,
    MenuItemListCreateView,
    PatientDietaryProfileListCreateView,
)

urlpatterns = [
    path("overview/", DietaryOverviewView.as_view(), name="die-overview"),
    path("categories/", DietCategoryListCreateView.as_view(), name="die-categories"),
    path("profiles/", PatientDietaryProfileListCreateView.as_view(), name="die-profiles"),
    path("orders/", DietOrderListCreateView.as_view(), name="die-orders"),
    path(
        "orders/<uuid:order_id>/discontinue/",
        DietOrderDiscontinueView.as_view(),
        name="die-order-discontinue",
    ),
    path("schedules/", MealScheduleListCreateView.as_view(), name="die-schedules"),
    path("menu-items/", MenuItemListCreateView.as_view(), name="die-menu-items"),
    path("batches/", KitchenBatchListCreateView.as_view(), name="die-batches"),
    path(
        "batches/<uuid:batch_id>/transition/",
        KitchenBatchTransitionView.as_view(),
        name="die-batch-transition",
    ),
    path("inspections/", FoodQualityInspectionListCreateView.as_view(), name="die-inspections"),
    path("allocations/", MealAllocationListCreateView.as_view(), name="die-allocations"),
    path(
        "allocations/<uuid:allocation_id>/dispatch/",
        MealDispatchView.as_view(),
        name="die-allocation-dispatch",
    ),
    path(
        "allocations/<uuid:allocation_id>/deliver/",
        MealDeliveryConfirmView.as_view(),
        name="die-allocation-deliver",
    ),
    path("wastage/", FoodWastageListCreateView.as_view(), name="die-wastage"),
    path("reports/export.csv", DietaryReportExportView.as_view(), name="die-report-csv"),
]
