from django.urls import path

from .views import (
    OpdAdmissionRecommendationCancelView,
    OpdAdmissionRecommendationCollectionView,
    OpdCertificateCancelView,
    OpdCertificateCollectionView,
    OpdCertificatePdfView,
    OpdDoctorReferralListView,
    OpdEncounterCompleteView,
    OpdEncounterDetailView,
    OpdEncounterListView,
    OpdEncounterReferralCollectionView,
    OpdEncounterStartView,
    OpdEncounterSummaryPdfView,
    OpdFollowUpPlanView,
    OpdReferralAcknowledgeView,
    OpdReferralCancelView,
    OpdReferralTargetsView,
    OpdWorklistView,
)

urlpatterns = [
    path("worklist/", OpdWorklistView.as_view(), name="opd-worklist"),
    path("referral-targets/", OpdReferralTargetsView.as_view(), name="opd-referral-targets"),
    path("referrals/", OpdDoctorReferralListView.as_view(), name="opd-referral-list"),
    path(
        "referrals/<str:referral_id>/cancel/",
        OpdReferralCancelView.as_view(),
        name="opd-referral-cancel",
    ),
    path(
        "referrals/<str:referral_id>/acknowledge/",
        OpdReferralAcknowledgeView.as_view(),
        name="opd-referral-acknowledge",
    ),
    path(
        "admission-recommendations/<str:recommendation_id>/cancel/",
        OpdAdmissionRecommendationCancelView.as_view(),
        name="opd-admission-rec-cancel",
    ),
    path(
        "certificates/<str:certificate_id>/cancel/",
        OpdCertificateCancelView.as_view(),
        name="opd-certificate-cancel",
    ),
    path(
        "certificates/<str:certificate_id>/pdf/",
        OpdCertificatePdfView.as_view(),
        name="opd-certificate-pdf",
    ),
    path("encounters/", OpdEncounterListView.as_view(), name="opd-encounter-list"),
    path(
        "encounters/<str:encounter_id>/start/",
        OpdEncounterStartView.as_view(),
        name="opd-encounter-start",
    ),
    path(
        "encounters/<str:encounter_id>/complete/",
        OpdEncounterCompleteView.as_view(),
        name="opd-encounter-complete",
    ),
    path(
        "encounters/<str:encounter_id>/summary-pdf/",
        OpdEncounterSummaryPdfView.as_view(),
        name="opd-encounter-summary-pdf",
    ),
    path(
        "encounters/<str:encounter_id>/referrals/",
        OpdEncounterReferralCollectionView.as_view(),
        name="opd-encounter-referrals",
    ),
    path(
        "encounters/<str:encounter_id>/admission-recommendation/",
        OpdAdmissionRecommendationCollectionView.as_view(),
        name="opd-encounter-admission-rec",
    ),
    path(
        "encounters/<str:encounter_id>/certificates/",
        OpdCertificateCollectionView.as_view(),
        name="opd-encounter-certificates",
    ),
    path(
        "encounters/<str:encounter_id>/follow-up-plan/",
        OpdFollowUpPlanView.as_view(),
        name="opd-encounter-follow-up-plan",
    ),
    path(
        "encounters/<str:encounter_id>/",
        OpdEncounterDetailView.as_view(),
        name="opd-encounter-detail",
    ),
]
