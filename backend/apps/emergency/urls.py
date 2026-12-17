from django.urls import path

from .views import (
    EmergencyAssessmentView,
    EmergencyBillingExceptionView,
    EmergencyDispositionView,
    EmergencyObservationBedView,
    EmergencyReconcileView,
    EmergencyReconciliationDecisionView,
    EmergencyStatOrderCancelView,
    EmergencyStatOrderCollectionView,
    EmergencyTriageView,
    EmergencyVisitCollectionView,
    EmergencyVisitDetailView,
)

urlpatterns = [
    path("visits/", EmergencyVisitCollectionView.as_view(), name="er-visit-collection"),
    path("visits/<uuid:visit_id>/", EmergencyVisitDetailView.as_view(), name="er-visit-detail"),
    path("visits/<uuid:visit_id>/triage/", EmergencyTriageView.as_view(), name="er-visit-triage"),
    path(
        "visits/<uuid:visit_id>/assessments/",
        EmergencyAssessmentView.as_view(),
        name="er-visit-assessments",
    ),
    path(
        "visits/<uuid:visit_id>/observation-bed/",
        EmergencyObservationBedView.as_view(),
        name="er-visit-observation-bed",
    ),
    path(
        "visits/<uuid:visit_id>/billing-exceptions/",
        EmergencyBillingExceptionView.as_view(),
        name="er-visit-billing-exceptions",
    ),
    path(
        "visits/<uuid:visit_id>/stat-orders/",
        EmergencyStatOrderCollectionView.as_view(),
        name="er-visit-stat-orders",
    ),
    path(
        "stat-orders/<uuid:order_id>/cancel/",
        EmergencyStatOrderCancelView.as_view(),
        name="er-stat-order-cancel",
    ),
    path(
        "visits/<uuid:visit_id>/reconcile/",
        EmergencyReconcileView.as_view(),
        name="er-visit-reconcile",
    ),
    path(
        "reconciliations/<uuid:reconciliation_id>/decide/",
        EmergencyReconciliationDecisionView.as_view(),
        name="er-reconciliation-decide",
    ),
    path(
        "visits/<uuid:visit_id>/disposition/",
        EmergencyDispositionView.as_view(),
        name="er-visit-disposition",
    ),
]
