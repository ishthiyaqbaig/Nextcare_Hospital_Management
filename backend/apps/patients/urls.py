from django.urls import path

from .views import (
    PatientCollectionView,
    PatientDetailView,
    PatientDuplicateCandidatesView,
)

urlpatterns = [
    path("", PatientCollectionView.as_view(), name="patients-collection"),
    path(
        "duplicate-candidates/",
        PatientDuplicateCandidatesView.as_view(),
        name="patients-duplicate-candidates",
    ),
    path(
        "<str:patient_id>/",
        PatientDetailView.as_view(),
        name="patients-detail",
    ),
]
