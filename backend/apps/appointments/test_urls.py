from django.urls import include, path

from config.urls import urlpatterns as base_urlpatterns

urlpatterns = [
    *base_urlpatterns,
    path("api/v1/appointments/", include("apps.appointments.urls")),
    path("api/v1/queue/", include("apps.appointments.queue_urls")),
]
