from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from apps.administration.models import Department
from apps.common.exceptions import NextCareApiError
from apps.common.pagination import NextCarePageNumberPagination
from apps.common.responses import api_success
from apps.iam.services import active_grants_for_user
from apps.opd.models import Encounter
from apps.patients.models import Patient

from .models import ImagingModality, ImagingOrder, ImagingProcedure, ImagingReport
from .pdf import render_imaging_report_pdf
from .permissions import RadiologyPortalPermission
from .serializers import (
    ImagingModalitySerializer,
    ImagingOrderCreateSerializer,
    ImagingOrderEventSerializer,
    ImagingOrderSerializer,
    ImagingProcedureSerializer,
    ImagingReportSerializer,
    PreparationSerializer,
    ReasonSerializer,
    ReportAmendSerializer,
    ReportDraftSerializer,
    ScheduleSerializer,
)
from .services import (
    amend_report,
    approve_report,
    create_order,
    create_report,
    hospital_id_for_grant,
    release_report,
    transition,
)


def page(request, queryset, serializer):
    paginator = NextCarePageNumberPagination()
    result = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response(serializer(result, many=True).data)


class RadAPIView(APIView):
    permission_classes = [RadiologyPortalPermission]
    audit_module_code = "FR-RAD"

    def grant(self):
        grant = getattr(self.request, "active_grant", None)
        if grant is None:
            grant = (
                active_grants_for_user(self.request.user)
                .filter(
                    id=getattr(
                        getattr(self.request, "auth", None), "active_grant_id", None
                    )
                )
                .first()
            )
        if grant is None:
            raise NextCareApiError(
                code="WORKSPACE_GRANT_REQUIRED",
                message="An active workspace grant is required.",
                status_code=403,
            )
        return grant

    def hospital_id(self):
        return hospital_id_for_grant(self.grant())

    def department_id(self):
        return self.grant().user_role.department_id

    def role(self):
        return self.grant().user_role.role.code

    def orders(self):
        qs = ImagingOrder.objects.filter(hospital_id=self.hospital_id()).select_related(
            "patient", "procedure", "encounter", "radiology_department"
        )
        return (
            qs.filter(
                ordering_department_id=self.department_id(),
                ordered_by=self.request.user,
            )
            if self.role() == "R-03"
            else qs.filter(radiology_department_id=self.department_id())
        )


class ModalityListCreate(RadAPIView):
    allowed_workspaces_map = {
        "GET": ("radiology", "doctor", "administration"),
        "POST": ("radiology", "administration"),
    }
    permission_map = {
        "GET": [("FR-RAD", "procedure", "view")],
        "POST": [("FR-RAD", "procedure", "configure")],
    }

    @extend_schema(responses={200: ImagingModalitySerializer(many=True)})
    def get(self, request):
        return page(
            request,
            ImagingModality.objects.filter(hospital_id=self.hospital_id()),
            ImagingModalitySerializer,
        )

    @extend_schema(request=ImagingModalitySerializer, responses={201: ImagingModalitySerializer})
    def post(self, request):
        s = ImagingModalitySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        obj = s.save(hospital_id=self.hospital_id(), created_by=request.user)
        return api_success(
            ImagingModalitySerializer(obj).data, request=request, status=201
        )


class ProcedureListCreate(RadAPIView):
    allowed_workspaces_map = {
        "GET": ("radiology", "doctor", "administration"),
        "POST": ("radiology", "administration"),
    }
    permission_map = {
        "GET": [("FR-RAD", "procedure", "view")],
        "POST": [("FR-RAD", "procedure", "configure")],
    }

    @extend_schema(responses={200: ImagingProcedureSerializer(many=True)})
    def get(self, request):
        return page(
            request,
            ImagingProcedure.objects.filter(
                hospital_id=self.hospital_id()
            ).select_related("modality", "service"),
            ImagingProcedureSerializer,
        )

    @extend_schema(request=ImagingProcedureSerializer, responses={201: ImagingProcedureSerializer})
    def post(self, request):
        s = ImagingProcedureSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        obj = s.save(hospital_id=self.hospital_id(), created_by=request.user)
        obj.full_clean()
        return api_success(
            ImagingProcedureSerializer(obj).data, request=request, status=201
        )


class OrderListCreate(RadAPIView):
    allowed_workspaces_map = {"GET": ("radiology", "doctor"), "POST": ("doctor",)}
    permission_map = {
        "GET": [("FR-RAD", "order", "view")],
        "POST": [("FR-RAD", "order", "create")],
    }

    @extend_schema(operation_id="radiology_order_list", responses={200: ImagingOrderSerializer(many=True)})
    def get(self, request):
        return page(request, self.orders(), ImagingOrderSerializer)

    @extend_schema(request=ImagingOrderCreateSerializer, responses={201: ImagingOrderSerializer})
    def post(self, request):
        s = ImagingOrderCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        h = self.hospital_id()
        patient = get_object_or_404(Patient, id=d["patient_id"], hospital_id=h)
        encounter = get_object_or_404(Encounter, id=d["encounter_id"], patient=patient)
        procedure = get_object_or_404(
            ImagingProcedure, id=d["procedure_id"], hospital_id=h, is_active=True
        )
        rad_dept = get_object_or_404(
            Department,
            id=d["radiology_department_id"],
            hospital_id=h,
        ) if d.get("radiology_department_id") else get_object_or_404(
            Department, code="RAD", hospital_id=h, is_active=True
        )
        obj = create_order(
            hospital_id=h,
            patient=patient,
            encounter=encounter,
            procedure=procedure,
            ordering_department=self.grant().user_role.department,
            radiology_department=rad_dept,
            actor=request.user,
            data=d,
        )
        return api_success(
            ImagingOrderSerializer(obj).data, request=request, status=201
        )


class OrderDetail(RadAPIView):
    allowed_workspaces = ("radiology", "doctor")
    required_permissions = [("FR-RAD", "order", "view")]

    @extend_schema(operation_id="radiology_order_detail", responses={200: ImagingOrderSerializer})
    def get(self, request, order_id):
        return api_success(
            ImagingOrderSerializer(get_object_or_404(self.orders(), id=order_id)).data,
            request=request,
        )


class OrderHistory(RadAPIView):
    allowed_workspaces = ("radiology", "doctor")
    required_permissions = [("FR-RAD", "order", "view")]

    @extend_schema(responses={200: ImagingOrderEventSerializer(many=True)})
    def get(self, request, order_id):
        return api_success(
            ImagingOrderEventSerializer(
                get_object_or_404(self.orders(), id=order_id).events.select_related(
                    "actor"
                ),
                many=True,
            ).data,
            request=request,
        )


class Schedule(RadAPIView):
    allowed_workspaces = ("radiology",)
    required_permissions = [("FR-RAD", "order", "update")]

    @extend_schema(request=ScheduleSerializer, responses={200: ImagingOrderSerializer})
    def post(self, request, order_id):
        s = ScheduleSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        obj = transition(
            get_object_or_404(self.orders(), id=order_id),
            to_status="scheduled",
            actor=request.user,
            reason=s.validated_data["reason"],
            scheduled_for=s.validated_data["scheduled_for"],
        )
        return api_success(ImagingOrderSerializer(obj).data, request=request)


class Preparation(RadAPIView):
    allowed_workspaces = ("radiology",)
    required_permissions = [("FR-RAD", "order", "update")]

    @extend_schema(request=PreparationSerializer, responses={200: ImagingOrderSerializer})
    def post(self, request, order_id):
        s = PreparationSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        obj = transition(
            get_object_or_404(self.orders(), id=order_id),
            to_status="prepared",
            actor=request.user,
            reason="preparation_recorded",
            preparation=(s.validated_data["status"], s.validated_data["notes"]),
        )
        return api_success(ImagingOrderSerializer(obj).data, request=request)


class Complete(RadAPIView):
    allowed_workspaces = ("radiology",)
    required_permissions = [("FR-RAD", "order", "update")]

    @extend_schema(request=None, responses={200: ImagingOrderSerializer})
    def post(self, request, order_id):
        return api_success(
            ImagingOrderSerializer(
                transition(
                    get_object_or_404(self.orders(), id=order_id),
                    to_status="completed",
                    actor=request.user,
                    reason="procedure_completed",
                )
            ).data,
            request=request,
        )


class Cancel(RadAPIView):
    allowed_workspaces = ("radiology", "doctor")
    required_permissions = [("FR-RAD", "order", "cancel")]

    @extend_schema(request=ReasonSerializer, responses={200: ImagingOrderSerializer})
    def post(self, request, order_id):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return api_success(
            ImagingOrderSerializer(
                transition(
                    get_object_or_404(self.orders(), id=order_id),
                    to_status="cancelled",
                    actor=request.user,
                    reason=s.validated_data["reason"],
                )
            ).data,
            request=request,
        )


class ReportListCreate(RadAPIView):
    allowed_workspaces_map = {"GET": ("radiology", "doctor"), "POST": ("radiology",)}
    permission_map = {
        "GET": [("FR-RAD", "report", "view")],
        "POST": [("FR-RAD", "report", "create")],
    }

    @extend_schema(responses={200: ImagingReportSerializer(many=True)})
    def get(self, request):
        qs = (
            ImagingReport.objects.filter(hospital_id=self.hospital_id())
            .select_related("order__patient")
            .prefetch_related("versions")
        )
        if self.role() == "R-03":
            qs = qs.filter(
                order__ordering_department_id=self.department_id(),
                order__ordered_by=request.user,
                status="released",
            )
        return page(request, qs, ImagingReportSerializer)

    @extend_schema(request=ReportDraftSerializer, responses={201: ImagingReportSerializer})
    def post(self, request):
        s = ReportDraftSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        order = get_object_or_404(self.orders(), id=request.data.get("order_id"))
        obj = create_report(order, request.user, s.validated_data)
        return api_success(
            ImagingReportSerializer(obj).data, request=request, status=201
        )


class ReportAction(RadAPIView):
    allowed_workspaces = ("radiology",)
    allowed_role_codes = ("R-09",)

    def report(self, report_id):
        return get_object_or_404(
            ImagingReport.objects.filter(
                hospital_id=self.hospital_id()
            ).prefetch_related("versions"),
            id=report_id,
        )


class Approve(ReportAction):
    required_permissions = [("FR-RAD", "report", "approve")]

    @extend_schema(request=None, responses={200: ImagingReportSerializer})
    def post(self, request, report_id):
        return api_success(
            ImagingReportSerializer(
                approve_report(self.report(report_id), request.user)
            ).data,
            request=request,
        )


class Release(ReportAction):
    required_permissions = [("FR-RAD", "report", "release")]

    @extend_schema(request=None, responses={200: ImagingReportSerializer})
    def post(self, request, report_id):
        return api_success(
            ImagingReportSerializer(
                release_report(self.report(report_id), request.user)
            ).data,
            request=request,
        )


class Amend(ReportAction):
    required_permissions = [("FR-RAD", "report", "update")]

    @extend_schema(request=ReportAmendSerializer, responses={200: ImagingReportSerializer})
    def post(self, request, report_id):
        s = ReportAmendSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return api_success(
            ImagingReportSerializer(
                amend_report(self.report(report_id), request.user, s.validated_data)
            ).data,
            request=request,
        )


class Pdf(RadAPIView):
    allowed_workspaces = ("radiology", "doctor")
    required_permissions = [("FR-RAD", "report", "view")]

    @extend_schema(request=None, responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request, report_id):
        qs = ImagingReport.objects.filter(hospital_id=self.hospital_id()).select_related(
            "hospital", "order__patient", "order__procedure"
        )
        if self.role() == "R-03":
            qs = qs.filter(
                order__ordering_department_id=self.department_id(),
                order__ordered_by=request.user,
                status="released",
            )
        report = get_object_or_404(qs, id=report_id)
        if self.role() == "R-03" and (
            report.status != "released" or report.order.ordered_by_id != request.user.id
        ):
            raise NextCareApiError(
                code="REPORT_NOT_RELEASED",
                message="Report is not released.",
                status_code=404,
            )
        v = report.versions.get(version=report.current_version)
        response = HttpResponse(
            render_imaging_report_pdf(report, v), content_type="application/pdf"
        )
        response["Content-Disposition"] = (
            f'inline; filename="{report.report_number}-v{v.version}.pdf"'
        )
        response["Cache-Control"] = "private, no-store"
        return response
