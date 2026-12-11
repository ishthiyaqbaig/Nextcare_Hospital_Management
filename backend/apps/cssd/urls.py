from django.urls import path

from .views import (
    CssdCategoryListCreateView,
    CssdEquipmentListCreateView,
    CssdInstrumentListCreateView,
    CssdInstrumentSetListCreateView,
    CssdOverviewView,
    CssdRecallListCreateView,
    CssdReceiptListCreateView,
    CssdReportExportView,
    CssdReturnListCreateView,
    CssdTraceabilityView,
    DecontaminationAdvanceView,
    DecontaminationListView,
    SetAssemblyPackageListCreateView,
    SterileDistributionListCreateView,
    SterilizationBatchListCreateView,
    SterilizationBatchReleaseView,
    SterilizationCycleAdvanceView,
)

urlpatterns = [
    path("overview/", CssdOverviewView.as_view(), name="cssd-overview"),
    path("categories/", CssdCategoryListCreateView.as_view(), name="cssd-categories"),
    path("instruments/", CssdInstrumentListCreateView.as_view(), name="cssd-instruments"),
    path("instrument-sets/", CssdInstrumentSetListCreateView.as_view(), name="cssd-instrument-sets"),
    path("equipment/", CssdEquipmentListCreateView.as_view(), name="cssd-equipment"),
    path("receipts/", CssdReceiptListCreateView.as_view(), name="cssd-receipts"),
    path("decontamination/", DecontaminationListView.as_view(), name="cssd-decontamination"),
    path(
        "decontamination/<uuid:pk>/advance/",
        DecontaminationAdvanceView.as_view(),
        name="cssd-decontamination-advance",
    ),
    path("packages/", SetAssemblyPackageListCreateView.as_view(), name="cssd-packages"),
    path("batches/", SterilizationBatchListCreateView.as_view(), name="cssd-batches"),
    path(
        "batches/<uuid:pk>/advance/",
        SterilizationCycleAdvanceView.as_view(),
        name="cssd-batch-advance",
    ),
    path(
        "batches/<uuid:pk>/release/",
        SterilizationBatchReleaseView.as_view(),
        name="cssd-batch-release",
    ),
    path("distributions/", SterileDistributionListCreateView.as_view(), name="cssd-distributions"),
    path("returns/", CssdReturnListCreateView.as_view(), name="cssd-returns"),
    path("recalls/", CssdRecallListCreateView.as_view(), name="cssd-recalls"),
    path("traceability/", CssdTraceabilityView.as_view(), name="cssd-traceability"),
    path("reports/export/", CssdReportExportView.as_view(), name="cssd-reports-export"),
]
