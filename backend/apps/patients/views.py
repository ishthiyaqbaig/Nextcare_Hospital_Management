from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from apps.common.pagination import NextCarePageNumberPagination
from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission

from .dependencies import validate_idempotency_key_header
from .serializers import (
    DuplicateCandidateSerializer,
    PatientDetailSerializer,
    PatientPatchRequestSerializer,
    PatientRegistrationRequestSerializer,
    PatientSummarySerializer,
)
from .services import (
    get_patient_detail_or_404,
    list_patients_queryset,
    register_patient,
    search_duplicate_candidates,
    update_patient,
)


class PatientCollectionView(APIView):
    """Patient search and registration endpoints (`FR-PAT` / `P01-B-CP01`, `P01-B-CP02`)."""

    permission_classes = [PortalPermission]
    permission_map = {
        "GET": [("FR-PAT", "patient", PermissionAction.VIEW)],
        "POST": [("FR-PAT", "patient", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": ("reception", "doctor", "emergency"),
        "POST": ("reception",),
    }
    allowed_role_codes_map = {
        "GET": ("R-05", "R-03", "R-01", "R-15"),
        "POST": ("R-05",),
    }
    audit_module_code = "FR-PAT"
    audit_resource_type = "Patient"

    def get_permission_department_id(self, request):
        return request.query_params.get("department_id") or None

    @extend_schema(
        summary="Search patient directory",
        parameters=[
            OpenApiParameter(name="search", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(
                name="identity_status", location=OpenApiParameter.QUERY, required=False, type=str
            ),
            OpenApiParameter(name="ordering", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="page", location=OpenApiParameter.QUERY, required=False, type=int),
            OpenApiParameter(name="page_size", location=OpenApiParameter.QUERY, required=False, type=int),
        ],
        responses={200: PatientSummarySerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Patients"],
    )
    def get(self, request):
        queryset = list_patients_queryset(request)
        return paginate_queryset(queryset, request, PatientSummarySerializer)

    @extend_schema(
        summary="Register patient with permanent UHID",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
                description="Mandatory client-generated idempotency key (1..120 printable ASCII).",
            )
        ],
        request=PatientRegistrationRequestSerializer,
        responses={
            200: PatientDetailSerializer,
            201: PatientDetailSerializer,
            400: dict,
            401: dict,
            403: dict,
            409: dict,
        },
        tags=["Patients"],
    )
    def post(self, request):
        idempotency_key = validate_idempotency_key_header(
            request.headers.get("Idempotency-Key")
        )

        serializer = PatientRegistrationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = register_patient(
            request,
            serializer.validated_data,
            idempotency_key=idempotency_key,
        )

        return api_success(
            result.payload,
            request=request,
            status=result.status_code,
        )


class PatientDetailView(APIView):
    """Patient detail & permitted update endpoints (`FR-PAT` / `P01-B-CP02`)."""

    permission_classes = [PortalPermission]
    permission_map = {
        "GET": [("FR-PAT", "patient", PermissionAction.VIEW)],
        "PATCH": [("FR-PAT", "patient", PermissionAction.UPDATE)],
    }
    allowed_workspaces_map = {
        "GET": ("reception", "doctor", "emergency"),
        "PATCH": ("reception",),
    }
    allowed_role_codes_map = {
        "GET": ("R-05", "R-03", "R-01", "R-15"),
        "PATCH": ("R-05",),
    }
    audit_module_code = "FR-PAT"
    audit_resource_type = "Patient"

    def get_permission_department_id(self, request):
        if request.method.upper() == "GET":
            return request.query_params.get("department_id") or None
        return None

    @extend_schema(
        summary="Retrieve patient detail",
        responses={200: PatientDetailSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Patients"],
    )
    def get(self, request, patient_id: str):
        patient = get_patient_detail_or_404(patient_id)
        return api_success(PatientDetailSerializer(patient).data, request=request)

    @extend_schema(
        summary="Update permitted patient demographics and contacts",
        request=PatientPatchRequestSerializer,
        responses={200: PatientDetailSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Patients"],
    )
    def patch(self, request, patient_id: str):
        serializer = PatientPatchRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = update_patient(
            request,
            patient_id_raw=patient_id,
            validated_data=serializer.validated_data,
        )
        return api_success(updated, request=request)


class PatientDuplicateCandidatesView(APIView):
    """Standalone advisory duplicate lookup (`GET /api/v1/patients/duplicate-candidates/`)."""

    permission_classes = [PortalPermission]
    permission_map = {
        "GET": [("FR-PAT", "patient", PermissionAction.VIEW)],
    }
    allowed_workspaces_map = {
        "GET": ("reception",),
    }
    allowed_role_codes_map = {
        "GET": ("R-05",),
    }
    audit_module_code = "FR-PAT"
    audit_resource_type = "Patient"

    @extend_schema(
        summary="Check advisory duplicate patient candidates",
        parameters=[
            OpenApiParameter(name="name", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="phone", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(
                name="date_of_birth", location=OpenApiParameter.QUERY, required=False, type=str
            ),
            OpenApiParameter(name="page", location=OpenApiParameter.QUERY, required=False, type=int),
            OpenApiParameter(name="page_size", location=OpenApiParameter.QUERY, required=False, type=int),
        ],
        responses={200: DuplicateCandidateSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Patients"],
    )
    def get(self, request):
        candidates = search_duplicate_candidates(request)
        paginator = NextCarePageNumberPagination()
        page = paginator.paginate_queryset(candidates, request)
        serializer = DuplicateCandidateSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
