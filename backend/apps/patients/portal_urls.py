from django.urls import path

from .portal_views import (
    PatientPortalAppointmentCancelView,
    PatientPortalAppointmentListView,
    PatientPortalAvailabilityView,
    PatientPortalCertificatePdfView,
    PatientPortalClinicalRecordsView,
    PatientPortalDischargeSummaryPdfView,
    PatientPortalDoctorListView,
    PatientPortalInvoiceListView,
    PatientPortalInvoicePdfView,
    PatientPortalLabReportListView,
    PatientPortalLabReportPdfView,
    PatientPortalMeView,
    PatientPortalOverviewView,
    PatientPortalPaymentListView,
    PatientPortalPaymentPdfView,
    PatientPortalPrescriptionListView,
    PatientPortalPrescriptionPdfView,
    PatientPortalQueueListView,
)
from .radiology_portal_views import (
    PatientPortalRadiologyReportListView,
    PatientPortalRadiologyReportPdfView,
)

urlpatterns = [
    path("me/", PatientPortalMeView.as_view(), name="patient-portal-me"),
    path("overview/", PatientPortalOverviewView.as_view(), name="patient-portal-overview"),
    path(
        "clinical-records/",
        PatientPortalClinicalRecordsView.as_view(),
        name="patient-portal-clinical-records",
    ),
    path(
        "encounters/<str:encounter_id>/discharge-summary-pdf/",
        PatientPortalDischargeSummaryPdfView.as_view(),
        name="patient-portal-discharge-summary-pdf",
    ),
    path(
        "certificates/<str:certificate_id>/pdf/",
        PatientPortalCertificatePdfView.as_view(),
        name="patient-portal-certificate-pdf",
    ),
    path("doctors/", PatientPortalDoctorListView.as_view(), name="patient-portal-doctors"),
    path(
        "availability/",
        PatientPortalAvailabilityView.as_view(),
        name="patient-portal-availability",
    ),
    path(
        "appointments/",
        PatientPortalAppointmentListView.as_view(),
        name="patient-portal-appointments",
    ),
    path(
        "appointments/<str:appointment_id>/cancel/",
        PatientPortalAppointmentCancelView.as_view(),
        name="patient-portal-appointment-cancel",
    ),
    path(
        "queue-status/",
        PatientPortalQueueListView.as_view(),
        name="patient-portal-queue-status",
    ),
    path(
        "prescriptions/",
        PatientPortalPrescriptionListView.as_view(),
        name="patient-portal-prescriptions",
    ),
    path(
        "prescriptions/<str:prescription_id>/pdf/",
        PatientPortalPrescriptionPdfView.as_view(),
        name="patient-portal-prescription-pdf",
    ),
    path("lab-reports/", PatientPortalLabReportListView.as_view(), name="patient-portal-lab-reports"),
    path("lab-reports/<str:report_id>/pdf/", PatientPortalLabReportPdfView.as_view(), name="patient-portal-lab-report-pdf"),
    path(
        "invoices/",
        PatientPortalInvoiceListView.as_view(),
        name="patient-portal-invoices",
    ),
    path(
        "invoices/<str:invoice_id>/pdf/",
        PatientPortalInvoicePdfView.as_view(),
        name="patient-portal-invoice-pdf",
    ),
    path(
        "payments/",
        PatientPortalPaymentListView.as_view(),
        name="patient-portal-payments",
    ),
    path(
        "payments/<str:payment_id>/pdf/",
        PatientPortalPaymentPdfView.as_view(),
        name="patient-portal-payment-pdf",
    ),
    path("radiology-reports/", PatientPortalRadiologyReportListView.as_view(), name="patient-portal-radiology-reports"),
    path("radiology-reports/<str:report_id>/pdf/", PatientPortalRadiologyReportPdfView.as_view(), name="patient-portal-radiology-report-pdf"),
]
