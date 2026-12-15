from django.urls import path

from .phone_booking import ReceptionCallbacks, RequestCallback
from .queue_views import AppointmentCheckInView
from .views import (
    AppointmentApproveView,
    AppointmentAvailabilityView,
    AppointmentCancelView,
    AppointmentCollectionView,
    AppointmentDetailView,
    AppointmentHistoryView,
    AppointmentNoShowView,
    AppointmentRejectView,
    AppointmentReminderView,
    AppointmentRescheduleRequestDecideView,
    AppointmentRescheduleView,
    DoctorDetailPatchView,
    DoctorEligibleStaffView,
    DoctorListView,
    DoctorScheduleDetailPatchView,
    DoctorScheduleListCreateView,
    PublicDoctorDirectoryView,
)

urlpatterns = [
    path("phone-requests/", RequestCallback.as_view()),
    path("reception-callbacks/", ReceptionCallbacks.as_view()),
    path("public-doctors/", PublicDoctorDirectoryView.as_view(), name="appointments-public-doctors"),
    path("doctors/", DoctorListView.as_view(), name="appointments-doctors"),
    path(
        "doctors/eligible-staff/",
        DoctorEligibleStaffView.as_view(),
        name="appointments-doctors-eligible-staff",
    ),
    path(
        "doctors/<str:doctor_id>/",
        DoctorDetailPatchView.as_view(),
        name="appointments-doctor-detail",
    ),
    path(
        "doctors/<str:doctor_id>/schedules/",
        DoctorScheduleListCreateView.as_view(),
        name="appointments-doctor-schedules",
    ),
    path(
        "schedules/<str:schedule_id>/",
        DoctorScheduleDetailPatchView.as_view(),
        name="appointments-schedule-detail",
    ),
    path(
        "availability/",
        AppointmentAvailabilityView.as_view(),
        name="appointments-availability",
    ),
    path(
        "reschedule-requests/<str:request_id>/decide/",
        AppointmentRescheduleRequestDecideView.as_view(),
        name="appointments-reschedule-request-decide",
    ),
    path("", AppointmentCollectionView.as_view(), name="appointments-collection"),
    path(
        "<str:appointment_id>/check-in/",
        AppointmentCheckInView.as_view(),
        name="appointments-check-in",
    ),
    path(
        "<str:appointment_id>/approve/",
        AppointmentApproveView.as_view(),
        name="appointments-approve",
    ),
    path(
        "<str:appointment_id>/reject/",
        AppointmentRejectView.as_view(),
        name="appointments-reject",
    ),
    path(
        "<str:appointment_id>/no-show/",
        AppointmentNoShowView.as_view(),
        name="appointments-no-show",
    ),
    path(
        "<str:appointment_id>/remind/",
        AppointmentReminderView.as_view(),
        name="appointments-remind",
    ),
    path(
        "<str:appointment_id>/history/",
        AppointmentHistoryView.as_view(),
        name="appointments-history",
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
