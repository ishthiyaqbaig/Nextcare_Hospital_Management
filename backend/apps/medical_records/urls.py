from django.urls import path

from .views import (
    MrdAccessAuditLogListView,
    MrdAmendmentCollectionView,
    MrdCompletenessCheckView,
    MrdDocumentCollectionView,
    MrdDocumentDownloadView,
    MrdDocumentUploadView,
    MrdMortuaryClearanceCollectionView,
    MrdMortuaryClearanceDecideView,
    MrdRecordCollectionView,
    MrdRecordDetailView,
    MrdRecordRetentionActionView,
    MrdRequestCollectionView,
    MrdRequestDecideView,
    MrdRequestExportView,
    MrdRequestReleaseView,
    MrdRetentionPolicyCollectionView,
)

urlpatterns = [
    path("records/", MrdRecordCollectionView.as_view(), name="mrd-records"),
    path("records/<str:record_id>/", MrdRecordDetailView.as_view(), name="mrd-record-detail"),
    path(
        "records/<str:record_id>/documents/",
        MrdDocumentCollectionView.as_view(),
        name="mrd-record-documents",
    ),
    path(
        "records/<str:record_id>/documents/upload/",
        MrdDocumentUploadView.as_view(),
        name="mrd-record-document-upload",
    ),
    path(
        "documents/<str:document_id>/download/",
        MrdDocumentDownloadView.as_view(),
        name="mrd-document-download",
    ),
    path(
        "records/<str:record_id>/completeness-check/",
        MrdCompletenessCheckView.as_view(),
        name="mrd-record-completeness-check",
    ),
    path(
        "records/<str:record_id>/amendments/",
        MrdAmendmentCollectionView.as_view(),
        name="mrd-record-amendments",
    ),
    path(
        "records/<str:record_id>/retention/",
        MrdRecordRetentionActionView.as_view(),
        name="mrd-record-retention",
    ),
    path(
        "retention-policies/",
        MrdRetentionPolicyCollectionView.as_view(),
        name="mrd-retention-policies",
    ),
    path("requests/", MrdRequestCollectionView.as_view(), name="mrd-requests"),
    path(
        "requests/<str:request_id>/decide/",
        MrdRequestDecideView.as_view(),
        name="mrd-request-decide",
    ),
    path(
        "requests/<str:request_id>/release/",
        MrdRequestReleaseView.as_view(),
        name="mrd-request-release",
    ),
    path(
        "requests/<str:request_id>/export/",
        MrdRequestExportView.as_view(),
        name="mrd-request-export",
    ),
    path("access-logs/", MrdAccessAuditLogListView.as_view(), name="mrd-access-logs"),
    path(
        "mortuary-clearances/",
        MrdMortuaryClearanceCollectionView.as_view(),
        name="mrd-mortuary-clearances",
    ),
    path(
        "mortuary-clearances/<str:clearance_id>/decide/",
        MrdMortuaryClearanceDecideView.as_view(),
        name="mrd-mortuary-clearance-decide",
    ),
]
