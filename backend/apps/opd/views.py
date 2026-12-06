from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction

from .permissions import OpdEncounterPortalPermission
from .serializers import OpdEncounterDetailSerializer, OpdEncounterUpdateSerializer
from .services import (
    DEFAULT_OPD_READ_PERMISSIONS,
    complete_consultation,
    get_authorized_encounter_for_doctor,
    list_opd_encounters_queryset,
    start_consultation,
    update_opd_encounter,
)


class OpdWorklistView(APIView):
    """Doctor-scoped OPD consultation worklist (`GET /api/v1/opd/worklist/`)."""

    permission_classes = [OpdEncounterPortalPermission]
    required_permissions = [("FR-OPD", "encounter", PermissionAction.VIEW)]
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-OPD"
    audit_resource_type = "Encounter"

    @extend_schema(
        summary="List OPD consultation worklist for active assigned doctor",
        parameters=[
            OpenApiParameter(name="status", required=False, type=str),
            OpenApiParameter(name="visit_type", required=False, type=str),
            OpenApiParameter(name="patient_id", required=False, type=str),
            OpenApiParameter(name="date", required=False, type=str),
            OpenApiParameter(name="search", required=False, type=str),
            OpenApiParameter(name="ordering", required=False, type=str),
            OpenApiParameter(name="include_completed", required=False, type=bool),
        ],
        responses={200: OpdEncounterDetailSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["OPD"],
    )
    def get(self, request):
        queryset = list_opd_encounters_queryset(request, worklist_mode=True)
        return paginate_queryset(queryset, request, OpdEncounterDetailSerializer)


class OpdEncounterListView(APIView):
    """Doctor-scoped Encounter list (`GET /api/v1/opd/encounters/`)."""

    permission_classes = [OpdEncounterPortalPermission]
    required_permissions = [("FR-OPD", "encounter", PermissionAction.VIEW)]
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-OPD"
    audit_resource_type = "Encounter"

    @extend_schema(
        summary="List OPD encounters for active assigned doctor",
        parameters=[
            OpenApiParameter(name="status", required=False, type=str),
            OpenApiParameter(name="visit_type", required=False, type=str),
            OpenApiParameter(name="patient_id", required=False, type=str),
            OpenApiParameter(name="date", required=False, type=str),
            OpenApiParameter(name="search", required=False, type=str),
            OpenApiParameter(name="ordering", required=False, type=str),
        ],
        responses={200: OpdEncounterDetailSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["OPD"],
    )
    def get(self, request):
        queryset = list_opd_encounters_queryset(request, worklist_mode=False)
        return paginate_queryset(queryset, request, OpdEncounterDetailSerializer)


class OpdEncounterDetailView(APIView):
    """Assigned-doctor Encounter detail and operational notes update (`GET`/`PATCH`)."""

    permission_classes = [OpdEncounterPortalPermission]
    permission_map = {
        "GET": [("FR-OPD", "encounter", PermissionAction.VIEW)],
        "PATCH": [("FR-OPD", "encounter", PermissionAction.UPDATE)],
    }
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-OPD"
    audit_resource_type = "Encounter"

    @extend_schema(
        summary="Retrieve assigned-doctor OPD encounter detail",
        responses={
            200: OpdEncounterDetailSerializer,
            401: dict,
            403: dict,
            404: dict,
        },
        tags=["OPD"],
    )
    def get(self, request, encounter_id: str):
        encounter, _ = get_authorized_encounter_for_doctor(
            encounter_id,
            request=request,
            required_permissions=DEFAULT_OPD_READ_PERMISSIONS,
        )
        return api_success(
            OpdEncounterDetailSerializer(encounter).data,
            request=request,
            status=200,
        )

    @extend_schema(
        summary="Update non-completed OPD encounter operational notes (reason, follow_up)",
        request=OpdEncounterUpdateSerializer,
        responses={
            200: OpdEncounterDetailSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["OPD"],
    )
    def patch(self, request, encounter_id: str):
        serializer = OpdEncounterUpdateSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        encounter = update_opd_encounter(
            request,
            encounter_id,
            serializer.validated_data,
        )
        return api_success(
            OpdEncounterDetailSerializer(encounter).data,
            request=request,
            status=200,
        )


class OpdEncounterStartView(APIView):
    """Assigned-doctor atomic OPD consultation start (`POST /encounters/{id}/start/`)."""

    permission_classes = [OpdEncounterPortalPermission]
    required_permissions = [("FR-OPD", "encounter", PermissionAction.UPDATE)]
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-OPD"
    audit_resource_type = "Encounter"

    @extend_schema(
        summary="Start assigned-doctor OPD consultation",
        request=None,
        responses={
            200: OpdEncounterDetailSerializer,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["OPD"],
    )
    def post(self, request, encounter_id: str):
        encounter = start_consultation(encounter_id=encounter_id, request=request)
        return api_success(
            OpdEncounterDetailSerializer(encounter).data,
            request=request,
            status=200,
        )


class OpdEncounterCompleteView(APIView):
    """Assigned-doctor canonical OPD consultation completion + INT-02 billing event."""

    permission_classes = [OpdEncounterPortalPermission]
    required_permissions = [("FR-OPD", "encounter", PermissionAction.UPDATE)]
    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-OPD"
    audit_resource_type = "Encounter"

    @extend_schema(
        summary="Complete assigned-doctor OPD consultation and emit INT-02 charge outbox",
        request=None,
        responses={
            200: OpdEncounterDetailSerializer,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["OPD"],
    )
    def post(self, request, encounter_id: str):
        encounter = complete_consultation(encounter_id=encounter_id, request=request)
        return api_success(
            OpdEncounterDetailSerializer(encounter).data,
            request=request,
            status=200,
        )
