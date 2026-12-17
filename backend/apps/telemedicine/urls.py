from django.urls import path

from .views import (
    TelemedicineAvailabilityView,
    TelemedicineBookingApproveView,
    TelemedicineBookingCreateView,
    TelemedicineClinicalNoteView,
    TelemedicineConsentCollectionView,
    TelemedicineConsentWithdrawView,
    TelemedicineFollowUpView,
    TelemedicineHistoryView,
    TelemedicineJoinTokenView,
    TelemedicinePrescriptionView,
    TelemedicineProviderCollectionView,
    TelemedicineSessionCancelView,
    TelemedicineSessionCollectionView,
    TelemedicineSessionCompleteView,
    TelemedicineSessionDetailView,
    TelemedicineSessionStartView,
)

urlpatterns = [
    path("availability/", TelemedicineAvailabilityView.as_view(), name="tel-availability"),
    path("providers/", TelemedicineProviderCollectionView.as_view(), name="tel-providers"),
    path("consents/", TelemedicineConsentCollectionView.as_view(), name="tel-consents"),
    path(
        "consents/<str:consent_id>/withdraw/",
        TelemedicineConsentWithdrawView.as_view(),
        name="tel-consent-withdraw",
    ),
    path("bookings/", TelemedicineBookingCreateView.as_view(), name="tel-bookings"),
    path(
        "bookings/<str:consultation_id>/approve/",
        TelemedicineBookingApproveView.as_view(),
        name="tel-booking-approve",
    ),
    path("sessions/", TelemedicineSessionCollectionView.as_view(), name="tel-sessions"),
    path(
        "sessions/<str:consultation_id>/",
        TelemedicineSessionDetailView.as_view(),
        name="tel-session-detail",
    ),
    path(
        "sessions/<str:consultation_id>/start/",
        TelemedicineSessionStartView.as_view(),
        name="tel-session-start",
    ),
    path(
        "sessions/<str:consultation_id>/join-token/",
        TelemedicineJoinTokenView.as_view(),
        name="tel-session-join-token",
    ),
    path(
        "sessions/<str:consultation_id>/clinical-note/",
        TelemedicineClinicalNoteView.as_view(),
        name="tel-session-clinical-note",
    ),
    path(
        "sessions/<str:consultation_id>/prescription/",
        TelemedicinePrescriptionView.as_view(),
        name="tel-session-prescription",
    ),
    path(
        "sessions/<str:consultation_id>/complete/",
        TelemedicineSessionCompleteView.as_view(),
        name="tel-session-complete",
    ),
    path(
        "sessions/<str:consultation_id>/cancel/",
        TelemedicineSessionCancelView.as_view(),
        name="tel-session-cancel",
    ),
    path(
        "sessions/<str:consultation_id>/follow-up/",
        TelemedicineFollowUpView.as_view(),
        name="tel-session-followup",
    ),
    path("history/", TelemedicineHistoryView.as_view(), name="tel-history"),
]
