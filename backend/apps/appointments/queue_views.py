from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction

from .permissions import AppointmentPortalPermission
from .queue_serializers import (
    AppointmentCheckInRequestSerializer,
    QueueDepartmentSerializer,
    QueueTokenCallSerializer,
    QueueTokenCancelSerializer,
    QueueTokenCreateSerializer,
    QueueTokenEnsureEncounterSerializer,
    QueueTokenPrioritySerializer,
    QueueTokenSerializer,
    QueueTokenSkipSerializer,
    QueueTokenVersionSerializer,
)
from .queue_services import (
    cancel_queue_token_record,
    check_in_appointment,
    create_queue_token_record,
    ensure_walkin_encounter_for_queue_token,
    get_public_queue_display_board,
    get_queue_display_board,
    get_queue_token_or_404,
    list_queue_departments,
    list_queue_tokens_queryset,
    transition_queue_token,
)


class AppointmentCheckInView(APIView):
    """Atomic check-in: locks appointment -> ensure_encounter -> allocates QueueToken."""

    permission_classes = [AppointmentPortalPermission]
    required_permissions = [("FR-APT", "appointment", PermissionAction.UPDATE)]
    allowed_workspaces = ("reception",)
    allowed_role_codes = ("R-05",)

    @extend_schema(
        summary="Atomic check-in creating/reusing Encounter and QueueToken",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=AppointmentCheckInRequestSerializer,
        responses={200: dict, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Appointments"],
    )
    def post(self, request, appointment_id: str):
        serializer = AppointmentCheckInRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        result = check_in_appointment(
            request,
            appointment_id,
            serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class QueueTokenCollectionView(APIView):
    """List queue tokens or issue walk-in/linked queue token (`FR-QUE`)."""

    permission_classes = [AppointmentPortalPermission]
    audit_module_code = "FR-QUE"
    audit_resource_type = "QueueToken"
    permission_map = {
        "GET": [("FR-QUE", "queue_token", PermissionAction.VIEW)],
        "POST": [("FR-QUE", "queue_token", PermissionAction.CREATE)],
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
        summary="List queue tokens",
        parameters=[
            OpenApiParameter(name="department_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="doctor_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="patient_id", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="queue_date", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="status", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="active_only", location=OpenApiParameter.QUERY, required=False, type=bool),
            OpenApiParameter(name="search", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="ordering", location=OpenApiParameter.QUERY, required=False, type=str),
            OpenApiParameter(name="page", location=OpenApiParameter.QUERY, required=False, type=int),
            OpenApiParameter(name="page_size", location=OpenApiParameter.QUERY, required=False, type=int),
        ],
        responses={200: QueueTokenSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Queue"],
    )
    def get(self, request):
        queryset = list_queue_tokens_queryset(request)
        return paginate_queryset(queryset, request, QueueTokenSerializer)

    @extend_schema(
        summary="Create queue token",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=QueueTokenCreateSerializer,
        responses={200: QueueTokenSerializer, 201: QueueTokenSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request):
        serializer = QueueTokenCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = create_queue_token_record(
            request,
            serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class QueueTokenDetailView(APIView):
    """Retrieve queue token detail (`FR-QUE`)."""

    permission_classes = [AppointmentPortalPermission]
    audit_module_code = "FR-QUE"
    audit_resource_type = "QueueToken"
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.VIEW)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    @extend_schema(
        summary="Retrieve queue token detail",
        responses={200: QueueTokenSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Queue"],
    )
    def get(self, request, token_id: str):
        token = get_queue_token_or_404(request, token_id)
        return api_success(QueueTokenSerializer(token).data, request=request)


class _QueueTransitionBaseView(APIView):
    permission_classes = [AppointmentPortalPermission]
    audit_module_code = "FR-QUE"
    audit_resource_type = "QueueToken"
    action_name: str = ""
    request_serializer_cls = QueueTokenVersionSerializer

    def _handle_transition(self, request, token_id: str):
        serializer = self.request_serializer_cls(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        token = transition_queue_token(
            request,
            token_id,
            action=self.action_name,
            validated_data=serializer.validated_data,
        )
        return api_success(QueueTokenSerializer(token).data, request=request)


class QueueTokenCallView(_QueueTransitionBaseView):
    action_name = "call"
    request_serializer_cls = QueueTokenCallSerializer
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.UPDATE)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    @extend_schema(
        summary="Call waiting queue token",
        request=QueueTokenCallSerializer,
        responses={200: QueueTokenSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        return self._handle_transition(request, token_id)


class QueueTokenRecallView(_QueueTransitionBaseView):
    action_name = "recall"
    request_serializer_cls = QueueTokenCallSerializer
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.UPDATE)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    @extend_schema(
        summary="Recall called or skipped queue token",
        request=QueueTokenCallSerializer,
        responses={200: QueueTokenSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        return self._handle_transition(request, token_id)


class QueueTokenSkipView(_QueueTransitionBaseView):
    action_name = "skip"
    request_serializer_cls = QueueTokenSkipSerializer
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.UPDATE)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    @extend_schema(
        summary="Skip queue token with mandatory reason",
        request=QueueTokenSkipSerializer,
        responses={200: QueueTokenSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        return self._handle_transition(request, token_id)


class QueueTokenCancelView(APIView):
    """Cancel queue token (`R-05` reception only; frees active appointment/encounter slot)."""

    permission_classes = [AppointmentPortalPermission]
    audit_module_code = "FR-QUE"
    audit_resource_type = "QueueToken"
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.CANCEL)]
    allowed_workspaces = ("reception",)
    allowed_role_codes = ("R-05",)

    @extend_schema(
        summary="Cancel queue token with mandatory reason (R-05)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=False,
                type=str,
            )
        ],
        request=QueueTokenCancelSerializer,
        responses={200: QueueTokenSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        serializer = QueueTokenCancelSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        result = cancel_queue_token_record(
            request,
            token_id,
            serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class QueueTokenPriorityView(_QueueTransitionBaseView):
    """Update queue token priority (1 Emergency .. 5 Routine) with version check."""

    action_name = "priority"
    request_serializer_cls = QueueTokenPrioritySerializer
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.UPDATE)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    @extend_schema(
        summary="Update queue token priority (1 highest – 5 lowest)",
        request=QueueTokenPrioritySerializer,
        responses={200: QueueTokenSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        return self._handle_transition(request, token_id)


class QueueTokenStartView(_QueueTransitionBaseView):
    """Clinician start action (`R-03` department-scoped only; delegates to OPD Encounter)."""

    action_name = "start"
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.UPDATE)]
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)

    @extend_schema(
        summary="Start service on called/recalled queue token (R-03)",
        request=QueueTokenVersionSerializer,
        responses={200: QueueTokenSerializer, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        return self._handle_transition(request, token_id)


class QueueTokenCompleteView(_QueueTransitionBaseView):
    """Clinician complete action (`R-03` department-scoped only; delegates to OPD Encounter)."""

    action_name = "complete"
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.UPDATE)]
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)

    @extend_schema(
        summary="Complete active in-service queue token (R-03)",
        request=QueueTokenVersionSerializer,
        responses={200: QueueTokenSerializer, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        return self._handle_transition(request, token_id)


class QueueTokenEnsureEncounterView(APIView):
    """Reception-only (`R-05`) walk-in canonical Encounter creation/linkage (`FR-QUE`)."""

    permission_classes = [AppointmentPortalPermission]
    audit_module_code = "FR-QUE"
    audit_resource_type = "QueueToken"
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.UPDATE)]
    allowed_workspaces = ("reception",)
    allowed_role_codes = ("R-05",)

    @extend_schema(
        summary="Assign doctor and create/link canonical walk-in Encounter (R-05)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=QueueTokenEnsureEncounterSerializer,
        responses={200: dict, 201: dict, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Queue"],
    )
    def post(self, request, token_id: str):
        serializer = QueueTokenEnsureEncounterSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        result = ensure_walkin_encounter_for_queue_token(
            request,
            token_id,
            serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class QueueDepartmentListView(APIView):
    """List clinical queue departments and configured approved counters (`FR-QUE`)."""

    permission_classes = [AppointmentPortalPermission]
    audit_module_code = "FR-QUE"
    audit_resource_type = "QueueToken"
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.VIEW)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    @extend_schema(
        summary="List clinical queue departments and allowlisted counters",
        responses={200: QueueDepartmentSerializer(many=True), 401: dict, 403: dict},
        tags=["Queue"],
    )
    def get(self, request):
        return api_success(list_queue_departments(request), request=request)


class QueueDisplayBoardView(APIView):
    """Zero-PHI queue display projection (`FR-QUE`)."""

    permission_classes = [AppointmentPortalPermission]
    audit_module_code = "FR-QUE"
    audit_resource_type = "QueueToken"
    required_permissions = [("FR-QUE", "queue_token", PermissionAction.VIEW)]
    allowed_workspaces = ("reception", "doctor")
    allowed_role_codes = ("R-05", "R-03")

    def get_permission_department_id(self, request):
        return request.query_params.get("department_id") or None

    @extend_schema(
        summary="Get zero-PHI department queue display board",
        responses={200: dict, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Queue"],
    )
    def get(self, request, department_id: str | None = None):
        payload = get_queue_display_board(request, department_id_raw=department_id)
        return api_success(payload, request=request)


class PublicQueueDisplayView(APIView):
    """Unauthenticated zero-PHI lobby display board for today's IST OPD queues."""

    permission_classes = [AllowAny]

    @extend_schema(
        summary="Get public zero-PHI queue lobby display board (no patient or clinical data)",
        parameters=[
            OpenApiParameter(
                name="department_id",
                location=OpenApiParameter.QUERY,
                required=False,
                type=str,
            )
        ],
        responses={200: dict, 404: dict},
        tags=["Queue"],
    )
    def get(self, request, department_id: str | None = None):
        payload = get_public_queue_display_board(request, department_id_raw=department_id)
        return api_success(payload, request=request)
