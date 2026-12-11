from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction

from .permissions import MaternityPortalPermission
from .serializers import (
    LabourDeliveryRecordSerializer,
    LabourDeliveryUpsertSerializer,
    MaternityBillingTraceSerializer,
    MaternityBloodBankLinkSerializer,
    MaternityBloodIssueCheckSerializer,
    MaternityBloodRequestCreateSerializer,
    MaternityChargePostSerializer,
    MaternityDischargeSerializer,
    MaternityEpisodeCreateSerializer,
    MaternityEpisodeDetailSerializer,
    MaternityEpisodeSerializer,
    MaternityEpisodeUpdateSerializer,
    MaternityPostnatalCheckCreateSerializer,
    MaternityPostnatalCheckSerializer,
    NewbornRecordSerializer,
    NewbornRegisterSerializer,
    NewbornUpdateSerializer,
)
from .services import (
    _parse_uuid_or_404,
    actor_can_access_newborns,
    admit_maternity_episode,
    check_or_issue_maternity_blood,
    create_maternity_blood_request,
    discharge_maternity_episode,
    get_authorized_maternity_episode,
    get_authorized_newborn,
    list_maternity_blood_requests,
    list_maternity_episodes_queryset,
    list_newborns_for_episode,
    list_postnatal_checks_for_episode,
    post_maternity_charge,
    record_postnatal_check,
    register_newborn_record,
    resolve_maternity_actor_context,
    update_maternity_episode,
    update_newborn_record,
    upsert_labour_delivery_record,
)

MATERNITY_READ_WORKSPACES = (
    "maternity",
    "ipd",
    "doctor",
    "nursing",
    "administration",
    "management",
    "billing",
    "blood-bank",
    "medical-records",
)

MATERNITY_CLINICAL_WORKSPACES = (
    "maternity",
    "ipd",
    "doctor",
    "nursing",
    "administration",
)


class MaternityEpisodeCollectionView(APIView):
    """List or create maternal admissions and antenatal episodes."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {
        "GET": [("FR-MAT", "admission", PermissionAction.VIEW)],
        "POST": [("FR-MAT", "admission", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": MATERNITY_READ_WORKSPACES,
        "POST": MATERNITY_CLINICAL_WORKSPACES,
    }

    @extend_schema(
        summary="List maternity episodes",
        parameters=[
            OpenApiParameter(name="status", required=False, type=str),
            OpenApiParameter(name="department_id", required=False, type=str),
            OpenApiParameter(name="risk_category", required=False, type=str),
            OpenApiParameter(name="search", required=False, type=str),
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: MaternityEpisodeSerializer(many=True), 401: dict, 403: dict},
        tags=["Maternity"],
    )
    def get(self, request):
        actor = resolve_maternity_actor_context(
            request,
            required_permissions=[("FR-MAT", "admission", PermissionAction.VIEW)],
        )
        raw_dept = request.query_params.get("department_id")
        dept_uuid = _parse_uuid_or_404(raw_dept, "Department") if raw_dept else None
        qs = list_maternity_episodes_queryset(
            actor,
            status_filter=request.query_params.get("status") or None,
            department_id=dept_uuid,
            risk_category=request.query_params.get("risk_category") or None,
            search=request.query_params.get("search") or None,
        )
        items, pagination = paginate_queryset(qs, request, default_page_size=25, max_page_size=100)
        return api_success(
            {
                "items": MaternityEpisodeSerializer(items, many=True).data,
                "pagination": pagination,
            },
            request=request,
        )

    @extend_schema(
        summary="Admit maternal patient / create maternity episode",
        request=MaternityEpisodeCreateSerializer,
        responses={201: MaternityEpisodeDetailSerializer, 400: dict, 403: dict, 409: dict},
        tags=["Maternity"],
    )
    def post(self, request):
        ser = MaternityEpisodeCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        episode, replayed = admit_maternity_episode(request, ser.validated_data)
        actor = resolve_maternity_actor_context(request)
        can_view_nb = actor_can_access_newborns(actor, department_id=episode.department_id)
        return api_success(
            MaternityEpisodeDetailSerializer(
                episode, context={"include_newborns": can_view_nb}
            ).data,
            status=200 if replayed else 201,
            request=request,
        )


class MaternityEpisodeDetailView(APIView):
    """Retrieve or update a single maternity episode."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {
        "GET": [("FR-MAT", "admission", PermissionAction.VIEW)],
        "PATCH": [("FR-MAT", "admission", PermissionAction.UPDATE)],
    }
    allowed_workspaces_map = {
        "GET": MATERNITY_READ_WORKSPACES,
        "PATCH": MATERNITY_CLINICAL_WORKSPACES,
    }

    @extend_schema(
        summary="Get maternity episode detail",
        responses={200: MaternityEpisodeDetailSerializer, 403: dict, 404: dict},
        tags=["Maternity"],
    )
    def get(self, request, episode_id):
        actor, episode = get_authorized_maternity_episode(
            request,
            episode_id,
            required_permissions=[("FR-MAT", "admission", PermissionAction.VIEW)],
        )
        can_view_nb = actor_can_access_newborns(actor, department_id=episode.department_id)
        return api_success(
            MaternityEpisodeDetailSerializer(
                episode, context={"include_newborns": can_view_nb}
            ).data,
            request=request,
        )

    @extend_schema(
        summary="Update maternity antenatal/episode context",
        request=MaternityEpisodeUpdateSerializer,
        responses={200: MaternityEpisodeDetailSerializer, 400: dict, 403: dict, 404: dict, 409: dict},
        tags=["Maternity"],
    )
    def patch(self, request, episode_id):
        ser = MaternityEpisodeUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        episode = update_maternity_episode(request, episode_id, ser.validated_data)
        actor = resolve_maternity_actor_context(request)
        can_view_nb = actor_can_access_newborns(actor, department_id=episode.department_id)
        return api_success(
            MaternityEpisodeDetailSerializer(
                episode, context={"include_newborns": can_view_nb}
            ).data,
            request=request,
        )


class MaternityLabourDeliveryView(APIView):
    """Record or update intrapartum labour progression & maternal delivery outcome."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {
        "POST": [
            ("FR-MAT", "labour", PermissionAction.CREATE),
            ("FR-MAT", "labour", PermissionAction.UPDATE),
        ],
    }
    allowed_workspaces_map = {"POST": MATERNITY_CLINICAL_WORKSPACES}

    @extend_schema(
        summary="Create or update labour and delivery record",
        request=LabourDeliveryUpsertSerializer,
        responses={200: LabourDeliveryRecordSerializer, 201: LabourDeliveryRecordSerializer, 403: dict, 409: dict},
        tags=["Maternity"],
    )
    def post(self, request, episode_id):
        ser = LabourDeliveryUpsertSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        record, created = upsert_labour_delivery_record(
            request, episode_id, ser.validated_data
        )
        return api_success(
            LabourDeliveryRecordSerializer(record).data,
            status=201 if created else 200,
            request=request,
        )


class MaternityEpisodeNewbornCollectionView(APIView):
    """List or atomically register newborn(s) linked to mother with UHID."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {
        "GET": [("FR-MAT", "newborn", PermissionAction.VIEW)],
        "POST": [("FR-MAT", "newborn", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": MATERNITY_READ_WORKSPACES,
        "POST": MATERNITY_CLINICAL_WORKSPACES,
    }

    @extend_schema(
        summary="List newborns registered under a maternity episode",
        responses={200: NewbornRecordSerializer(many=True), 403: dict, 404: dict},
        tags=["Maternity"],
    )
    def get(self, request, episode_id):
        rows = list_newborns_for_episode(request, episode_id)
        return api_success(
            {"items": NewbornRecordSerializer(rows, many=True).data},
            request=request,
        )

    @extend_schema(
        summary="Atomically register newborn UHID linked to maternal episode",
        request=NewbornRegisterSerializer,
        responses={201: NewbornRecordSerializer, 200: NewbornRecordSerializer, 400: dict, 403: dict, 409: dict},
        tags=["Maternity"],
    )
    def post(self, request, episode_id):
        ser = NewbornRegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        nb, replayed = register_newborn_record(request, episode_id, ser.validated_data)
        return api_success(
            NewbornRecordSerializer(nb).data,
            status=200 if replayed else 201,
            request=request,
        )


class MaternityNewbornDetailView(APIView):
    """Retrieve or update an individual newborn clinical record."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {
        "GET": [("FR-MAT", "newborn", PermissionAction.VIEW)],
        "PATCH": [("FR-MAT", "newborn", PermissionAction.UPDATE)],
    }
    allowed_workspaces_map = {
        "GET": MATERNITY_READ_WORKSPACES,
        "PATCH": MATERNITY_CLINICAL_WORKSPACES,
    }

    @extend_schema(
        summary="Get newborn clinical record",
        responses={200: NewbornRecordSerializer, 403: dict, 404: dict},
        tags=["Maternity"],
    )
    def get(self, request, newborn_id):
        _, nb = get_authorized_newborn(
            request,
            newborn_id,
            required_permissions=[("FR-MAT", "newborn", PermissionAction.VIEW)],
        )
        return api_success(NewbornRecordSerializer(nb).data, request=request)

    @extend_schema(
        summary="Update newborn care status, immunizations, or feeding",
        request=NewbornUpdateSerializer,
        responses={200: NewbornRecordSerializer, 400: dict, 403: dict, 404: dict},
        tags=["Maternity"],
    )
    def patch(self, request, newborn_id):
        ser = NewbornUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        nb = update_newborn_record(request, newborn_id, ser.validated_data)
        return api_success(NewbornRecordSerializer(nb).data, request=request)


class MaternityPostnatalCheckView(APIView):
    """List or record maternal/newborn postnatal care checks."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {
        "GET": [("FR-MAT", "postnatal", PermissionAction.VIEW)],
        "POST": [("FR-MAT", "postnatal", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": MATERNITY_READ_WORKSPACES,
        "POST": MATERNITY_CLINICAL_WORKSPACES,
    }

    @extend_schema(
        summary="List postnatal care checks for a maternity episode",
        responses={200: MaternityPostnatalCheckSerializer(many=True), 403: dict, 404: dict},
        tags=["Maternity"],
    )
    def get(self, request, episode_id):
        rows = list_postnatal_checks_for_episode(request, episode_id)
        return api_success(
            {"items": MaternityPostnatalCheckSerializer(rows, many=True).data},
            request=request,
        )

    @extend_schema(
        summary="Record maternal or newborn postnatal assessment check",
        request=MaternityPostnatalCheckCreateSerializer,
        responses={201: MaternityPostnatalCheckSerializer, 400: dict, 403: dict, 409: dict},
        tags=["Maternity"],
    )
    def post(self, request, episode_id):
        ser = MaternityPostnatalCheckCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        check = record_postnatal_check(request, episode_id, ser.validated_data)
        return api_success(
            MaternityPostnatalCheckSerializer(check).data,
            status=201,
            request=request,
        )


class MaternityChargeView(APIView):
    """Post maternity or newborn procedure/delivery charges to Billing via IPD contract."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {"POST": [("FR-MAT", "charge", PermissionAction.CREATE)]}
    allowed_workspaces_map = {
        "POST": (*MATERNITY_CLINICAL_WORKSPACES, "billing"),
    }

    @extend_schema(
        summary="Post maternity or newborn charge event",
        request=MaternityChargePostSerializer,
        responses={201: MaternityBillingTraceSerializer, 200: MaternityBillingTraceSerializer, 403: dict, 409: dict, 422: dict},
        tags=["Maternity"],
    )
    def post(self, request, episode_id):
        ser = MaternityChargePostSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        trace, replayed = post_maternity_charge(request, episode_id, ser.validated_data)
        return api_success(
            MaternityBillingTraceSerializer(trace).data,
            status=200 if replayed else 201,
            request=request,
        )


class MaternityBloodRequestView(APIView):
    """List or create obstetric blood requests integrated with FR-BBK intake."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {
        "GET": [("FR-MAT", "blood_request", PermissionAction.VIEW)],
        "POST": [("FR-MAT", "blood_request", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": MATERNITY_READ_WORKSPACES,
        "POST": (*MATERNITY_CLINICAL_WORKSPACES, "blood-bank"),
    }

    @extend_schema(
        summary="List maternity blood requests",
        responses={200: MaternityBloodBankLinkSerializer(many=True), 403: dict, 404: dict},
        tags=["Maternity"],
    )
    def get(self, request, episode_id):
        rows = list_maternity_blood_requests(request, episode_id)
        return api_success(
            {"items": MaternityBloodBankLinkSerializer(rows, many=True).data},
            request=request,
        )

    @extend_schema(
        summary="Create maternity blood request via FR-BBK intake",
        request=MaternityBloodRequestCreateSerializer,
        responses={201: MaternityBloodBankLinkSerializer, 200: MaternityBloodBankLinkSerializer, 403: dict, 409: dict},
        tags=["Maternity"],
    )
    def post(self, request, episode_id):
        ser = MaternityBloodRequestCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        link, replayed = create_maternity_blood_request(
            request, episode_id, ser.validated_data
        )
        return api_success(
            MaternityBloodBankLinkSerializer(link).data,
            status=200 if replayed else 201,
            request=request,
        )


class MaternityBloodIssueView(APIView):
    """Compatibility cross-match / issue gateway failing closed when FR-BBK fulfillment is unavailable."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {"POST": [("FR-MAT", "blood_request", PermissionAction.CREATE)]}
    allowed_workspaces_map = {
        "POST": (*MATERNITY_CLINICAL_WORKSPACES, "blood-bank"),
    }

    @extend_schema(
        summary="Issue compatible blood units (fails closed 424 until FR-BBK fulfillment exists)",
        request=MaternityBloodIssueCheckSerializer,
        responses={200: dict, 403: dict, 424: dict},
        tags=["Maternity"],
    )
    def post(self, request, episode_id):
        ser = MaternityBloodIssueCheckSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        result = check_or_issue_maternity_blood(request, episode_id, ser.validated_data)
        return api_success(result, request=request)


class MaternityDischargeView(APIView):
    """Finalize maternal & rooming-in newborn postnatal discharge and release beds."""

    permission_classes = [MaternityPortalPermission]
    permission_map = {"POST": [("FR-MAT", "postnatal", PermissionAction.RELEASE)]}
    allowed_workspaces_map = {"POST": MATERNITY_CLINICAL_WORKSPACES}

    @extend_schema(
        summary="Discharge maternity episode and rooming-in newborns",
        request=MaternityDischargeSerializer,
        responses={200: MaternityEpisodeDetailSerializer, 400: dict, 403: dict, 409: dict},
        tags=["Maternity"],
    )
    def post(self, request, episode_id):
        ser = MaternityDischargeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        episode, _ = discharge_maternity_episode(request, episode_id, ser.validated_data)
        actor = resolve_maternity_actor_context(request)
        can_view_nb = actor_can_access_newborns(actor, department_id=episode.department_id)
        return api_success(
            MaternityEpisodeDetailSerializer(
                episode, context={"include_newborns": can_view_nb}
            ).data,
            request=request,
        )
