from django.urls import path

from .views import (
    CollectionsSummaryView,
    PaymentDetailView,
    PaymentListCreateView,
    PaymentReceiptPdfView,
    RefundAcknowledgementPdfView,
    RefundApproveView,
    RefundCompleteView,
    RefundDetailView,
    RefundListCreateView,
    RefundRejectView,
)

urlpatterns = [
    path("", PaymentListCreateView.as_view(), name="payments-list-create"),
    path(
        "collections/summary/",
        CollectionsSummaryView.as_view(),
        name="payments-collections-summary",
    ),
    path("refunds/", RefundListCreateView.as_view(), name="payments-refunds-list-create"),
    path(
        "refunds/<uuid:refund_id>/",
        RefundDetailView.as_view(),
        name="payments-refunds-detail",
    ),
    path(
        "refunds/<uuid:refund_id>/approve/",
        RefundApproveView.as_view(),
        name="payments-refunds-approve",
    ),
    path(
        "refunds/<uuid:refund_id>/reject/",
        RefundRejectView.as_view(),
        name="payments-refunds-reject",
    ),
    path(
        "refunds/<uuid:refund_id>/complete/",
        RefundCompleteView.as_view(),
        name="payments-refunds-complete",
    ),
    path(
        "refunds/<uuid:refund_id>/acknowledgement/pdf/",
        RefundAcknowledgementPdfView.as_view(),
        name="payments-refunds-acknowledgement-pdf",
    ),
    path("<uuid:payment_id>/", PaymentDetailView.as_view(), name="payments-detail"),
    path(
        "<uuid:payment_id>/receipt/pdf/",
        PaymentReceiptPdfView.as_view(),
        name="payments-receipt-pdf",
    ),
]
