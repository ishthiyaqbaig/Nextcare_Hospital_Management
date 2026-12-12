from django.urls import path

from .views import (
    ReportingAppointmentStatusView,
    ReportingBedOccupancyView,
    ReportingClinicalVolumeView,
    ReportingDashboardView,
    ReportingDepartmentSummaryView,
    ReportingDirectExportView,
    ReportingExportCollectionView,
    ReportingExportDownloadView,
    ReportingFinancialSummaryView,
    ReportingLabVolumeView,
    ReportingPatientDrilldownView,
    ReportingPatientVolumeView,
    ReportingPharmacyStockView,
)

urlpatterns = [
    path("dashboard/", ReportingDashboardView.as_view(), name="rpt-dashboard"),
    path("patient-volumes/", ReportingPatientVolumeView.as_view(), name="rpt-patient-volumes"),
    path("clinical-volumes/", ReportingClinicalVolumeView.as_view(), name="rpt-clinical-volumes"),
    path("appointments/", ReportingAppointmentStatusView.as_view(), name="rpt-appointments"),
    path("bed-occupancy/", ReportingBedOccupancyView.as_view(), name="rpt-bed-occupancy"),
    path("lab-volumes/", ReportingLabVolumeView.as_view(), name="rpt-lab-volumes"),
    path("pharmacy-stock/", ReportingPharmacyStockView.as_view(), name="rpt-pharmacy-stock"),
    path("financial-summary/", ReportingFinancialSummaryView.as_view(), name="rpt-financial-summary"),
    path(
        "department-summaries/",
        ReportingDepartmentSummaryView.as_view(),
        name="rpt-department-summaries",
    ),
    path(
        "patient-drilldown/",
        ReportingPatientDrilldownView.as_view(),
        name="rpt-patient-drilldown",
    ),
    path("export/", ReportingDirectExportView.as_view(), name="rpt-direct-export"),
    path("exports/", ReportingExportCollectionView.as_view(), name="rpt-exports"),
    path(
        "exports/<str:export_id>/download/",
        ReportingExportDownloadView.as_view(),
        name="rpt-export-download",
    ),
]
