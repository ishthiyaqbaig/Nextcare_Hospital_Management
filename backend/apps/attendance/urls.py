from django.urls import path

from .views import (
    AttendanceCheckInView,
    AttendanceCheckOutView,
    AttendanceCorrectionListCreateView,
    AttendanceCorrectionReviewView,
    AttendanceOverviewView,
    AttendanceRecordCorrectionRequestView,
    AttendanceRecordListCreateView,
    HolidayListCreateView,
    MonthlyAttendanceReportView,
    ShiftAssignmentCancelView,
    ShiftAssignmentListCreateView,
    ShiftDefinitionDetailPatchView,
    ShiftDefinitionListCreateView,
)

urlpatterns = [
    path("overview/", AttendanceOverviewView.as_view(), name="att-overview"),
    path("shifts/", ShiftDefinitionListCreateView.as_view(), name="att-shifts"),
    path("shifts/<uuid:pk>/", ShiftDefinitionDetailPatchView.as_view(), name="att-shift-detail"),
    path(
        "shift-assignments/",
        ShiftAssignmentListCreateView.as_view(),
        name="att-shift-assignments",
    ),
    path(
        "shift-assignments/<uuid:pk>/cancel/",
        ShiftAssignmentCancelView.as_view(),
        name="att-shift-assignment-cancel",
    ),
    path("holidays/", HolidayListCreateView.as_view(), name="att-holidays"),
    path("records/", AttendanceRecordListCreateView.as_view(), name="att-records"),
    path("records/check-in/", AttendanceCheckInView.as_view(), name="att-check-in"),
    path("records/<uuid:pk>/check-out/", AttendanceCheckOutView.as_view(), name="att-check-out"),
    path(
        "records/<uuid:pk>/request-correction/",
        AttendanceRecordCorrectionRequestView.as_view(),
        name="att-record-request-correction",
    ),
    path(
        "corrections/",
        AttendanceCorrectionListCreateView.as_view(),
        name="att-corrections",
    ),
    path(
        "corrections/<uuid:pk>/review/",
        AttendanceCorrectionReviewView.as_view(),
        name="att-correction-review",
    ),
    path("reports/monthly/", MonthlyAttendanceReportView.as_view(), name="att-monthly-report"),
]
