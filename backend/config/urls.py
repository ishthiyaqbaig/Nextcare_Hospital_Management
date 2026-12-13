from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.blood_bank.views import BloodBankQueueView, EncounterBloodRequestsView
from apps.common.views import HealthCheckView, ReadinessCheckView
from apps.prescriptions.pharmacy import PharmacyQueueView

urlpatterns = [
    path(
        "api/v1/blood-bank/requests/",
        BloodBankQueueView.as_view(),
        name="blood-bank-requests",
    ),
    path(
        "api/v1/blood-bank/encounters/<uuid:encounter_id>/requests/",
        EncounterBloodRequestsView.as_view(),
        name="encounter-blood-requests",
    ),
    path("api/health/", HealthCheckView.as_view(), name="api-health"),
    path("api/ready/", ReadinessCheckView.as_view(), name="api-ready"),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="api-schema"),
        name="api-docs",
    ),
    path("api/v1/auth/", include("apps.iam.urls")),
    path("api/v1/iam/", include("apps.iam.urls_catalog")),
    path("api/v1/audit/", include("apps.audit.urls")),
    path("api/v1/admin/", include("apps.administration.urls")),
    path("api/v1/billing/", include("apps.billing.urls")),
    path("api/v1/payments/", include("apps.payments.urls")),
    path("api/v1/patients/", include("apps.patients.urls")),
    path("api/v1/patient/", include("apps.patients.portal_urls")),
    path("api/v1/appointments/", include("apps.appointments.urls")),
    path("api/v1/queue/", include("apps.appointments.queue_urls")),
    path("api/v1/opd/", include("apps.opd.urls")),
    path("api/v1/emr/", include("apps.emr.urls")),
    path("api/v1/nursing/", include("apps.nursing.urls")),
    path("api/v1/prescriptions/", include("apps.prescriptions.urls")),
    path("api/v1/pharmacy/queue/", PharmacyQueueView.as_view(), name="pharmacy-queue"),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/hr/", include("apps.hr.urls")),
    path("api/v1/lab/", include("apps.laboratory.urls")),
    path("api/v1/hr/", include("apps.hr.urls")),
    path("api/v1/attendance/", include("apps.attendance.urls")),
    path("api/v1/housekeeping/", include("apps.housekeeping.urls")),
    path("api/v1/cssd/", include("apps.cssd.urls")),
    path("api/v1/payroll/", include("apps.payroll.urls")),
    path("api/v1/finance/", include("apps.finance.urls")),
    path("api/v1/assets/", include("apps.assets.urls")),
    path("api/v1/ambulance/", include("apps.ambulance.urls")),
    path("api/v1/radiology/", include("apps.radiology.urls")),
    path("api/v1/dietary/", include("apps.dietary.urls")),
]
