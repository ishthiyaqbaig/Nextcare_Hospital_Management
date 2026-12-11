from django.urls import path

from .queue_views import AppointmentCheckInView
from .views import (
    AppointmentAvailabilityView,
    AppointmentCancelView,
    AppointmentCollectionView,
    AppointmentDetailView,
    AppointmentRescheduleView,
    DoctorListView,
    PublicDoctorDirectoryView,
)

from .phone_booking import RequestCallback, ReceptionCallbacks

urlpatterns = [
    path("phone-requests/", RequestCallback.as_view()),
    path("reception-callbacks/", ReceptionCallbacks.as_view()),
    path("public-doctors/", PublicDoctorDirectoryView.as_view(), name="appointments-public-doctors"),
    path("doctors/", DoctorListView.as_view(), name="appointments-doctors"),
    path(
        "availability/",
        AppointmentAvailabilityView.as_view(),
        name="appointments-availability",
    ),
    path("", AppointmentCollectionView.as_view(), name="appointments-collection"),
    path(
        "<str:appointment_id>/check-in/",
        AppointmentCheckInView.as_view(),
        name="appointments-check-in",
    ),
    path(
        "<str:appointment_id>/reschedule/",
        AppointmentRescheduleView.as_view(),
        name="appointments-reschedule",
    ),
    path(
        "<str:appointment_id>/cancel/",
        AppointmentCancelView.as_view(),
        name="appointments-cancel",
    ),
    path(
        "<str:appointment_id>/",
        AppointmentDetailView.as_view(),
        name="appointments-detail",
    ),
]
