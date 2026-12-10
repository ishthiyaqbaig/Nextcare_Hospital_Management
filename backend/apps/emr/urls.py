from django.urls import path

from .views import (
    EmrClinicalNoteAmendView,
    EmrEncounterDiagnosisCollectionView,
    EmrEncounterNoteCollectionView,
    EmrPatientAllergyCollectionView,
    EmrPatientTimelineView,
    EmrRadiologyPdfView,
)

urlpatterns = [
    path(
        "patients/<uuid:patient_id>/radiology-reports/<uuid:report_id>/versions/<int:version>/pdf/",
        EmrRadiologyPdfView.as_view(),
        name="emr-radiology-report-pdf",
    ),
    path(
        "patients/<str:patient_id>/timeline/",
        EmrPatientTimelineView.as_view(),
        name="emr-patient-timeline",
    ),
    path(
        "patients/<str:patient_id>/allergies/",
        EmrPatientAllergyCollectionView.as_view(),
        name="emr-patient-allergies",
    ),
    path(
        "encounters/<str:encounter_id>/diagnoses/",
        EmrEncounterDiagnosisCollectionView.as_view(),
        name="emr-encounter-diagnoses",
    ),
    path(
        "encounters/<str:encounter_id>/notes/",
        EmrEncounterNoteCollectionView.as_view(),
        name="emr-encounter-notes",
    ),
    path(
        "notes/<str:note_id>/amend/",
        EmrClinicalNoteAmendView.as_view(),
        name="emr-note-amend",
    ),
]
