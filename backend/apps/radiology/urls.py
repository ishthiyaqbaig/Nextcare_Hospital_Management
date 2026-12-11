from django.urls import path

from .views import (
    Amend,
    Approve,
    Cancel,
    Complete,
    ModalityListCreate,
    OrderDetail,
    OrderHistory,
    OrderListCreate,
    Pdf,
    Preparation,
    ProcedureListCreate,
    Release,
    ReportListCreate,
    Schedule,
)

urlpatterns = [
    path("modalities/", ModalityListCreate.as_view()),
    path("procedures/", ProcedureListCreate.as_view()),
    path("orders/", OrderListCreate.as_view()),
    path("orders/<uuid:order_id>/", OrderDetail.as_view()),
    path("orders/<uuid:order_id>/history/", OrderHistory.as_view()),
    path("orders/<uuid:order_id>/schedule/", Schedule.as_view()),
    path("orders/<uuid:order_id>/prepare/", Preparation.as_view()),
    path("orders/<uuid:order_id>/complete/", Complete.as_view()),
    path("orders/<uuid:order_id>/cancel/", Cancel.as_view()),
    path("reports/", ReportListCreate.as_view()),
    path("reports/<uuid:report_id>/approve/", Approve.as_view()),
    path("reports/<uuid:report_id>/release/", Release.as_view()),
    path("reports/<uuid:report_id>/amend/", Amend.as_view()),
    path("reports/<uuid:report_id>/pdf/", Pdf.as_view()),
]
