from django.urls import include, path

from config.urls import urlpatterns as base_urlpatterns

urlpatterns = [
    *base_urlpatterns,
    path("api/v1/emr/", include("apps.emr.urls")),
]
