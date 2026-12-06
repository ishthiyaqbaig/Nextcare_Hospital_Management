from django.urls import path

from .views import (
    NursingAssessmentCollectionView,
    NursingAssessmentCompleteView,
    NursingAssessmentDetailView,
    NursingWorklistView,
)

urlpatterns = [
    path("worklist/", NursingWorklistView.as_view(), name="nursing-worklist"),
    path(
        "assessments/",
        NursingAssessmentCollectionView.as_view(),
        name="nursing-assessments-collection",
    ),
    path(
        "assessments/<str:assessment_id>/complete/",
        NursingAssessmentCompleteView.as_view(),
        name="nursing-assessments-complete",
    ),
    path(
        "assessments/<str:assessment_id>/",
        NursingAssessmentDetailView.as_view(),
        name="nursing-assessments-detail",
    ),
]
