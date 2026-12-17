from django.urls import path

from .views import (
    BedAllocateView,
    BedCancelReservationView,
    BedCollectionView,
    BedDetailView,
    BedOccupancyBoardView,
    BedPendingAdmissionHandoffView,
    BedReleaseView,
    BedReserveView,
    BedStatusTransitionView,
    BedTransferHistoryListView,
    BedTransferView,
    RoomCollectionView,
    RoomDetailView,
    WardCollectionView,
    WardDetailView,
)

urlpatterns = [
    path("occupancy/", BedOccupancyBoardView.as_view(), name="bed-occupancy-board"),
    path(
        "admission-handoffs/",
        BedPendingAdmissionHandoffView.as_view(),
        name="bed-admission-handoffs",
    ),
    path("history/", BedTransferHistoryListView.as_view(), name="bed-transfer-history"),
    path("wards/", WardCollectionView.as_view(), name="bed-ward-list"),
    path("wards/<str:ward_id>/", WardDetailView.as_view(), name="bed-ward-detail"),
    path("rooms/", RoomCollectionView.as_view(), name="bed-room-list"),
    path("rooms/<str:room_id>/", RoomDetailView.as_view(), name="bed-room-detail"),
    path("", BedCollectionView.as_view(), name="bed-list"),
    path("<str:bed_id>/", BedDetailView.as_view(), name="bed-detail"),
    path("<str:bed_id>/reserve/", BedReserveView.as_view(), name="bed-reserve"),
    path("<str:bed_id>/allocate/", BedAllocateView.as_view(), name="bed-allocate"),
    path(
        "<str:bed_id>/cancel-reservation/",
        BedCancelReservationView.as_view(),
        name="bed-cancel-reservation",
    ),
    path("<str:bed_id>/transfer/", BedTransferView.as_view(), name="bed-transfer"),
    path("<str:bed_id>/release/", BedReleaseView.as_view(), name="bed-release"),
    path("<str:bed_id>/status/", BedStatusTransitionView.as_view(), name="bed-status-transition"),
]
