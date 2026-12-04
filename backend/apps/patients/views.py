from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.common.exceptions import api_error
from apps.common.responses import api_success

from .dependencies import (
    IdempotencyConflictError,
    IdempotencyHeaderError,
    SharedDependencyPendingError,
    validate_idempotency_key_header,
)
from .permissions import PatientRegistrationPermission
from .serializers import (
    PatientDetailSerializer,
    PatientRegistrationRequestSerializer,
)
from .services import register_patient


class PatientCollectionView(APIView):
    """Patient registration endpoint (`FR-PAT` / `P01-B-CP01`)."""

    permission_classes = [PatientRegistrationPermission]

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
            503: dict,
        },
        tags=["Patients"],
    )
    def post(self, request):
        try:
            idempotency_key = validate_idempotency_key_header(
                request.headers.get("Idempotency-Key")
            )
        except IdempotencyHeaderError as exc:
            return api_error(
                code=exc.code,
                message=exc.message,
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )

        serializer = PatientRegistrationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = register_patient(
                request,
                serializer.validated_data,
                idempotency_key=idempotency_key,
            )
        except SharedDependencyPendingError as exc:
            return api_error(
                code="SHARED_DEPENDENCY_PENDING",
                message=exc.detail,
                details={"dependency": exc.dependency},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                request=request,
                retryable=True,
            )
        except IdempotencyConflictError as exc:
            return api_error(
                code=exc.code,
                message=exc.message,
                status_code=status.HTTP_409_CONFLICT,
                request=request,
                retryable=exc.retryable,
            )

        return api_success(
            result.payload,
            request=request,
            status=result.status_code,
        )
