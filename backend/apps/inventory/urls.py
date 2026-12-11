from django.urls import path

from .views import (
    InventoryItemDetailView,
    InventoryItemListCreateView,
    StockBatchListView,
    StoreDetailView,
    StoreListCreateView,
)

urlpatterns = [
    path("stores/", StoreListCreateView.as_view(), name="inventory-stores"),
    path("stores/<uuid:store_id>/", StoreDetailView.as_view(), name="inventory-store-detail"),
    path("items/", InventoryItemListCreateView.as_view(), name="inventory-items"),
    path("items/<uuid:item_id>/", InventoryItemDetailView.as_view(), name="inventory-item-detail"),
    path("batches/", StockBatchListView.as_view(), name="inventory-batches"),
]
