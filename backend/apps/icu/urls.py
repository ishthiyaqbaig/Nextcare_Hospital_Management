from django.urls import path

from .views import (
    IcuEscalationAcknowledgeView,
    IcuEscalationResolveView,
    IcuOccupancyView,
    IcuStayCollectionView,
    IcuStayDetailView,
    IcuStayDeviceReadingView,
    IcuStayDischargeView,
    IcuStayEscalationView,
    IcuStayFlowsheetView,
    IcuStayNoteView,
    IcuStayNursingSummaryView,
    IcuStayTransferView,
    IcuWorklistSummaryView,
)

urlpatterns = [
    path("occupancy/", IcuOccupancyView.as_view(), name="icu-occupancy"),
    path("worklist-summary/", IcuWorklistSummaryView.as_view(), name="icu-worklist-summary"),
    path("stays/", IcuStayCollectionView.as_view(), name="icu-stay-collection"),
    path("stays/<uuid:stay_id>/", IcuStayDetailView.as_view(), name="icu-stay-detail"),
    path(
        "stays/<uuid:stay_id>/flowsheets/",
        IcuStayFlowsheetView.as_view(),
        name="icu-stay-flowsheets",
    ),
    path(
        "stays/<uuid:stay_id>/device-readings/",
        IcuStayDeviceReadingView.as_view(),
        name="icu-stay-device-readings",
    ),
    path("stays/<uuid:stay_id>/notes/", IcuStayNoteView.as_view(), name="icu-stay-notes"),
    path(
        "stays/<uuid:stay_id>/nursing-summary/",
        IcuStayNursingSummaryView.as_view(),
        name="icu-stay-nursing-summary",
    ),
    path(
        "stays/<uuid:stay_id>/escalations/",
        IcuStayEscalationView.as_view(),
        name="icu-stay-escalations",
    ),
    path(
        "escalations/<uuid:escalation_id>/acknowledge/",
        IcuEscalationAcknowledgeView.as_view(),
        name="icu-escalation-acknowledge",
    ),
    path(
        "escalations/<uuid:escalation_id>/resolve/",
        IcuEscalationResolveView.as_view(),
        name="icu-escalation-resolve",
    ),
    path("stays/<uuid:stay_id>/transfer/", IcuStayTransferView.as_view(), name="icu-stay-transfer"),
    path(
        "stays/<uuid:stay_id>/discharge/",
        IcuStayDischargeView.as_view(),
        name="icu-stay-discharge",
    ),
]
