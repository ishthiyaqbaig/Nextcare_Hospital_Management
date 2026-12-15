"""Patient-only released radiology report access; FR-RAD remains source of truth."""
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.views import APIView

from apps.common.exceptions import NextCareApiError
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission
from apps.radiology.models import ImagingReport, ImagingReportStatus
from apps.radiology.pdf import render_imaging_report_pdf

from .portal_services import (
    enforce_portal_result_access_window,
    resolve_portal_patient_context,
)


class PatientRadiologyReportSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    report_number = serializers.CharField()
    order_number = serializers.CharField()
    procedure = serializers.CharField()
    modality = serializers.CharField()
    released_at = serializers.DateTimeField()
    version = serializers.IntegerField()


class PatientRadiologyBaseView(APIView):
    permission_classes = [PortalPermission]
    required_permissions = [("FR-POR", "own_records", PermissionAction.VIEW)]
    allowed_workspaces = ("patient",)
    allowed_role_codes = ("R-14",)

    def reports(self, request):
        patient, _ = resolve_portal_patient_context(
            request, required_scope="clinical", touch_activity=False
        )
        min_released_at = enforce_portal_result_access_window(
            request, patient=patient, mark_viewed=False
        )
        qs = (
            ImagingReport.objects.filter(
                order__patient=patient,
                hospital_id=patient.hospital_id,
                order__hospital_id=patient.hospital_id,
                versions__status=ImagingReportStatus.RELEASED,
                versions__released_at__isnull=False,
                status=ImagingReportStatus.RELEASED,
                released_at__isnull=False,
            )
            .select_related("order__procedure__modality", "approved_by")
            .prefetch_related("versions")
            .distinct()
        )
        if min_released_at is not None:
            qs = qs.filter(released_at__gte=min_released_at)
        return patient, qs


class PatientPortalRadiologyReportListView(PatientRadiologyBaseView):
    @extend_schema(
        responses={200: PatientRadiologyReportSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        _, reports = self.reports(request)
        rows = [{
            "id": str(report.id), "report_number": report.report_number,
            "order_number": report.order.order_number, "procedure": report.order.procedure.name,
            "modality": report.order.procedure.modality.name, "released_at": report.released_at,
            "version": report.current_version,
        } for report in reports.order_by("-released_at")]
        return api_success(rows, request=request)


class PatientPortalRadiologyReportPdfView(PatientRadiologyBaseView):
    @extend_schema(
        responses={
            (200, "application/pdf"): OpenApiTypes.BINARY,
            401: dict,
            403: dict,
            404: dict,
        },
        tags=["Patient Portal"],
    )
    def get(self, request, report_id):
        patient, reports = self.reports(request)
        report = get_object_or_404(reports.select_related("hospital", "order__patient", "order__procedure"), id=report_id)
        version = report.versions.filter(status=ImagingReportStatus.RELEASED, released_at__isnull=False).order_by("-version").first()
        if version is None:
            raise NextCareApiError(code="REPORT_NOT_RELEASED", message="Report is not available.", status_code=404)
        enforce_portal_result_access_window(
            request, patient=patient, report_released_at=report.released_at, mark_viewed=True
        )
        response = HttpResponse(render_imaging_report_pdf(report, version), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{report.report_number}-v{version.version}.pdf"'
        response["Cache-Control"] = "private, no-store"
        return response
