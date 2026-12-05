from django.urls import path

from .views import (
    BillingChargeListCreateView,
    BillingInvoiceDetailView,
    BillingInvoiceListCreateView,
    BillingReconciliationRejectedListView,
    BillingReconciliationReplayView,
)

urlpatterns = [
    path("charges/", BillingChargeListCreateView.as_view(), name="billing-charges"),
    path(
        "reconciliation/rejected/",
        BillingReconciliationRejectedListView.as_view(),
        name="billing-reconciliation-rejected",
    ),
    path(
        "reconciliation/inbox/<uuid:inbox_id>/replay/",
        BillingReconciliationReplayView.as_view(),
        name="billing-reconciliation-replay",
    ),
    path("invoices/", BillingInvoiceListCreateView.as_view(), name="billing-invoices"),
    path(
        "invoices/<uuid:invoice_id>/",
        BillingInvoiceDetailView.as_view(),
        name="billing-invoice-detail",
    ),
]
