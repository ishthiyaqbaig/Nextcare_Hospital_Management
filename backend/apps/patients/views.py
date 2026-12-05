from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission

from .dependencies import validate_idempotency_key_header
from .serializers import (
    PatientDetailSerializer,
    PatientRegistrationRequestSerializer,
)
from .services import register_patient


class PatientCollectionView(APIView):
    """Patient registration endpoint (`FR-PAT` / `P01-B-CP01`)."""

    permission_classes = [PortalPermission]
    permission_map = {
        "POST": [("FR-PAT", "patient", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "POST": ("reception",),
    }
    allowed_role_codes_map = {
        "POST": ("R-05",),
    }
    audit_module_code = "FR-PAT"
    audit_resource_type = "Patient"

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
