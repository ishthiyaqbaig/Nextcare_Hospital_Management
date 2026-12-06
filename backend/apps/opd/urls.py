from django.urls import path

from .views import (
    OpdEncounterCompleteView,
    OpdEncounterDetailView,
    OpdEncounterListView,
    OpdEncounterStartView,
    OpdWorklistView,
)

urlpatterns = [
    path("worklist/", OpdWorklistView.as_view(), name="opd-worklist"),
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
        "encounters/<str:encounter_id>/",
        OpdEncounterDetailView.as_view(),
        name="opd-encounter-detail",
    ),
]
