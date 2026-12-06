from django.urls import path

from .views import (
    CollectionsSummaryView,
    PaymentDetailView,
    PaymentListCreateView,
    PaymentReceiptPdfView,
)

urlpatterns = [
    path("", PaymentListCreateView.as_view(), name="payments-list-create"),
    path(
        "collections/summary/",
        CollectionsSummaryView.as_view(),
        name="payments-collections-summary",
    ),
    path("<uuid:payment_id>/", PaymentDetailView.as_view(), name="payments-detail"),
    path(
        "<uuid:payment_id>/receipt/pdf/",
        PaymentReceiptPdfView.as_view(),
        name="payments-receipt-pdf",
    ),
]
