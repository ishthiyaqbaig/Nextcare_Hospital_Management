from django.urls import path

from .inpatient_views import (
    InpatientNursingAssessmentCollectionView,
    IntakeOutputView,
    MarAdministerView,
    MarCollectionView,
    MarExceptionView,
    NursingCarePlanCollectionView,
    NursingCarePlanStatusView,
    NursingCarePlanTaskCreateView,
    NursingCareTaskDetailView,
    SeniorApprovalCollectionView,
    SeniorApprovalDecisionView,
    ShiftHandoverAcknowledgeView,
    ShiftHandoverCollectionView,
)
from .views import (
    NursingAssessmentCollectionView,
    NursingAssessmentCompleteView,
    NursingAssessmentDetailView,
    NursingWorklistView,
)

urlpatterns = [
    path("worklist/", NursingWorklistView.as_view(), name="nursing-worklist"),
    path(
        "assessments/",
        NursingAssessmentCollectionView.as_view(),
        name="nursing-assessments-collection",
    ),
    path(
        "assessments/<str:assessment_id>/complete/",
        NursingAssessmentCompleteView.as_view(),
        name="nursing-assessments-complete",
    ),
    path(
        "assessments/<str:assessment_id>/",
        NursingAssessmentDetailView.as_view(),
        name="nursing-assessments-detail",
    ),
    path(
        "inpatient/assessments/",
        InpatientNursingAssessmentCollectionView.as_view(),
        name="nursing-inpatient-assessments",
    ),
    path(
        "care-plans/",
        NursingCarePlanCollectionView.as_view(),
        name="nursing-care-plans",
    ),
    path(
        "care-plans/<str:care_plan_id>/status/",
        NursingCarePlanStatusView.as_view(),
        name="nursing-care-plan-status",
    ),
    path(
        "care-plans/<str:care_plan_id>/tasks/",
        NursingCarePlanTaskCreateView.as_view(),
        name="nursing-care-plan-tasks",
    ),
    path(
        "care-tasks/<str:task_id>/",
        NursingCareTaskDetailView.as_view(),
        name="nursing-care-task-detail",
    ),
    path("mar/", MarCollectionView.as_view(), name="nursing-mar-collection"),
    path("mar/<str:mar_id>/administer/", MarAdministerView.as_view(), name="nursing-mar-administer"),
    path("mar/<str:mar_id>/exception/", MarExceptionView.as_view(), name="nursing-mar-exception"),
    path("intake-output/", IntakeOutputView.as_view(), name="nursing-intake-output"),
    path("handovers/", ShiftHandoverCollectionView.as_view(), name="nursing-shift-handovers"),
    path(
        "handovers/<str:handover_id>/acknowledge/",
        ShiftHandoverAcknowledgeView.as_view(),
        name="nursing-shift-handover-acknowledge",
    ),
    path("senior-approvals/", SeniorApprovalCollectionView.as_view(), name="nursing-senior-approvals"),
    path(
        "senior-approvals/<str:approval_id>/decide/",
        SeniorApprovalDecisionView.as_view(),
        name="nursing-senior-approval-decide",
    ),
]
