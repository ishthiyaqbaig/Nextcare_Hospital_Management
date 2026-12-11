from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction

from .permissions import AppointmentPortalPermission
from .models import DoctorProfile
from .serializers import (
    AppointmentBookingRequestSerializer,
    AppointmentCancelRequestSerializer,
    AppointmentDetailSerializer,
    AppointmentRescheduleRequestSerializer,
    DoctorProfileSerializer,
    PublicDoctorDirectorySerializer,
)
from .services import (
    book_appointment,
    cancel_appointment,
    get_appointment_detail_or_404,
    get_doctor_availability,
    list_appointments_queryset,
    list_bookable_doctors,
    reschedule_appointment,
)


class DoctorListView(APIView):
    """List active bookable doctors and weekly fixed schedules (`FR-APT`)."""

    permission_classes = [AppointmentPortalPermission]
    required_permissions = [("FR-APT", "appointment", PermissionAction.VIEW)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")
    audit_resource_type = "DoctorProfile"

    def get_permission_department_id(self, request):
        return request.query_params.get("department_id") or None

    @extend_schema(
        summary="List bookable doctors",
        parameters=[
            OpenApiParameter(name="search", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="department_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="specialization_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="available_only", location=OpenApiParameter.QUERY, required=False, type=bool),
            OpenApiParameter(name="ordering", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="page", location=OpenApiParameter.QUERY, required=False, type=int),
            OpenApiParameter(name="page_size", location=OpenApiParameter.QUERY, required=False, type=int),
        ],
        responses={200: DoctorProfileSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Appointments"],
    )
    def get(self, request):
        queryset = list_bookable_doctors(request)
        return paginate_queryset(queryset, request, DoctorProfileSerializer)


class PublicDoctorDirectoryView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        queryset = DoctorProfile.objects.filter(is_available_for_booking=True).select_related("user", "department", "specialization")
        return paginate_queryset(queryset, request, PublicDoctorDirectorySerializer)


class AppointmentAvailabilityView(APIView):
    """Compute IST slot availability from DoctorSchedule minus active appointments (`FR-APT`)."""

    permission_classes = [AppointmentPortalPermission]
    required_permissions = [("FR-APT", "appointment", PermissionAction.VIEW)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    def get_permission_department_id(self, request):
        return request.query_params.get("department_id") or None

    @extend_schema(
        summary="Get doctor slot availability for a date (IST)",
        parameters=[
            OpenApiParameter(name="doctor_id", location=OpenApiParameter.QUERY, required=True, type=str),
            OpenApiParameter(name="date", location=OpenApiParameter.QUERY, required=True, type=str),
            OpenApiParameter(name="department_id", location=OpenApiParameter.QUERY, required=False, type=str),
        ],
        responses={200: dict, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Appointments"],
    )
    def get(self, request):
        payload = get_doctor_availability(request)
        return api_success(payload, request=request)


class AppointmentCollectionView(APIView):
    """List appointments and book scheduled or walk-in appointments (`FR-APT`)."""

    permission_classes = [AppointmentPortalPermission]
    permission_map = {
        "GET": [("FR-APT", "appointment", PermissionAction.VIEW)],
        "POST": [("FR-APT", "appointment", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": ("reception", "doctor"),
        "POST": ("reception",),
    }
    allowed_role_codes_map = {
        "GET": ("R-05", "R-03"),
        "POST": ("R-05",),
    }

    def get_permission_department_id(self, request):
        if request.method.upper() == "GET":
            return request.query_params.get("department_id") or None
        return None

    @extend_schema(
        summary="List and filter appointments",
        parameters=[
            OpenApiParameter(name="date", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="doctor_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="department_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="patient_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="status", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="search", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="ordering", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="page", location=OpenApiParameter.QUERY, required=False, type=int),
            OpenApiParameter(name="page_size", location=OpenApiParameter.QUERY, required=False, type=int),
        ],
        responses={200: AppointmentDetailSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Appointments"],
    )
    def get(self, request):
        queryset = list_appointments_queryset(request)
        return paginate_queryset(queryset, request, AppointmentDetailSerializer)

    @extend_schema(
        summary="Book scheduled or walk-in appointment",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=AppointmentBookingRequestSerializer,
        responses={
            200: AppointmentDetailSerializer,
            201: AppointmentDetailSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Appointments"],
    )
    def post(self, request):
        serializer = AppointmentBookingRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = book_appointment(
            request,
            serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class AppointmentDetailView(APIView):
    """Retrieve single appointment details (`FR-APT`)."""

    permission_classes = [AppointmentPortalPermission]
    required_permissions = [("FR-APT", "appointment", PermissionAction.VIEW)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    @extend_schema(
        summary="Retrieve appointment detail",
        responses={200: AppointmentDetailSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Appointments"],
    )
    def get(self, request, appointment_id: str):
        appt = get_appointment_detail_or_404(request, appointment_id)
        return api_success(AppointmentDetailSerializer(appt).data, request=request)


class AppointmentRescheduleView(APIView):
    """Atomically reschedule a requested or confirmed appointment (`FR-APT`)."""

    permission_classes = [AppointmentPortalPermission]
    required_permissions = [("FR-APT", "appointment", PermissionAction.UPDATE)]
    allowed_workspaces = ("reception",)
    allowed_role_codes = ("R-05",)

    @extend_schema(
        summary="Reschedule appointment atomically",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=AppointmentRescheduleRequestSerializer,
        responses={200: AppointmentDetailSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Appointments"],
    )
    def post(self, request, appointment_id: str):
        serializer = AppointmentRescheduleRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = reschedule_appointment(
            request,
            appointment_id,
            serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class AppointmentCancelView(APIView):
    """Cancel an appointment with mandatory reason and idempotency key (`FR-APT`)."""

    permission_classes = [AppointmentPortalPermission]
    required_permissions = [("FR-APT", "appointment", PermissionAction.CANCEL)]
    allowed_workspaces = ("reception",)
    allowed_role_codes = ("R-05",)

    @extend_schema(
        summary="Cancel appointment and release slot",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=AppointmentCancelRequestSerializer,
        responses={200: AppointmentDetailSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Appointments"],
    )
    def post(self, request, appointment_id: str):
        serializer = AppointmentCancelRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = cancel_appointment(
            request,
            appointment_id,
            serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)
