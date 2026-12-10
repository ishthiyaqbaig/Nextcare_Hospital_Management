from django.urls import path

from .views import (
    CleaningCategoryListCreateView,
    CleaningChecklistListCreateView,
    CleaningScheduleListCreateView,
    CleaningTaskAssignView,
    CleaningTaskDetailView,
    CleaningTaskListCreateView,
    CleaningTaskTransitionView,
    HousekeepingIncidentListCreateView,
    HousekeepingIncidentPatchView,
    HousekeepingOverviewView,
    HousekeepingReportExportView,
    LaundryBatchAdvanceView,
    LaundryBatchListView,
    LinenCollectionListCreateView,
    LinenDamageLossListCreateView,
    LinenDistributionListCreateView,
    LinenItemListCreateView,
    RunDueSchedulesView,
)

urlpatterns = [
    path("overview/", HousekeepingOverviewView.as_view(), name="hsk-overview"),
    path("categories/", CleaningCategoryListCreateView.as_view(), name="hsk-categories"),
    path("checklists/", CleaningChecklistListCreateView.as_view(), name="hsk-checklists"),
    path("schedules/", CleaningScheduleListCreateView.as_view(), name="hsk-schedules"),
    path("schedules/run-due/", RunDueSchedulesView.as_view(), name="hsk-schedules-run-due"),
    path("tasks/", CleaningTaskListCreateView.as_view(), name="hsk-tasks"),
    path("tasks/<uuid:pk>/", CleaningTaskDetailView.as_view(), name="hsk-task-detail"),
    path("tasks/<uuid:pk>/assign/", CleaningTaskAssignView.as_view(), name="hsk-task-assign"),
    path(
        "tasks/<uuid:pk>/transition/",
        CleaningTaskTransitionView.as_view(),
        name="hsk-task-transition",
    ),
    path("incidents/", HousekeepingIncidentListCreateView.as_view(), name="hsk-incidents"),
    path("incidents/<uuid:pk>/", HousekeepingIncidentPatchView.as_view(), name="hsk-incident-patch"),
    path("linen/items/", LinenItemListCreateView.as_view(), name="hsk-linen-items"),
    path("linen/collections/", LinenCollectionListCreateView.as_view(), name="hsk-linen-collections"),
    path("laundry/batches/", LaundryBatchListView.as_view(), name="hsk-laundry-batches"),
    path(
        "laundry/batches/<uuid:pk>/advance/",
        LaundryBatchAdvanceView.as_view(),
        name="hsk-laundry-batch-advance",
    ),
    path(
        "linen/distributions/",
        LinenDistributionListCreateView.as_view(),
        name="hsk-linen-distributions",
    ),
    path(
        "linen/damage-loss/",
        LinenDamageLossListCreateView.as_view(),
        name="hsk-linen-damage-loss",
    ),
    path("reports/export/", HousekeepingReportExportView.as_view(), name="hsk-reports-export"),
]
