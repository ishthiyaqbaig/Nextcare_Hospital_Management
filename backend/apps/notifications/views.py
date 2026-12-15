import uuid

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from apps.common.pagination import NextCarePageNumberPagination
from apps.common.queries import paginate_queryset, parse_bool_param
from apps.common.responses import api_success
from apps.iam.permissions import check_portal_permission

from .com_services import (
    create_communication_dispatch,
    get_or_create_user_preference,
    ingest_domain_communication_event,
    list_announcements_queryset,
    list_dispatches_queryset,
    list_templates_queryset,
    publish_hospital_announcement,
    retry_communication_dispatch,
    update_user_preference,
    upsert_notification_template,
)
from .models import (
    CommunicationChannel,
    DeliveryStatus,
    NotificationPriority,
    TemplateLanguage,
)
from .serializers import (
    CommunicationDispatchCreateSerializer,
    CommunicationDispatchRetrySerializer,
    CommunicationDispatchSerializer,
    CommunicationEventIngestResponseSerializer,
    CommunicationEventIngestSerializer,
    HospitalAnnouncementCreateSerializer,
    HospitalAnnouncementSerializer,
    NotificationMarkAllReadRequestSerializer,
    NotificationMarkAllReadResponseSerializer,
    NotificationPreferenceSerializer,
    NotificationPreferenceUpdateSerializer,
    NotificationSerializer,
    NotificationTemplateSerializer,
    NotificationTemplateUpsertSerializer,
    NotificationUnreadCountSerializer,
)
from .services import (
    APPROVED_NOTIFICATION_EVENT_TYPES,
    mark_all_notifications_read,
    mark_notification_read,
    scoped_notifications_queryset,
)


def _require_active_notification_grant(request):
    return check_portal_permission(
        request,
        audit_module_code="FR-SYS",
        audit_resource_type="Notification",
    )


class NotificationListView(APIView):
    """List durable recipient-scoped in-app notifications (`GET /api/v1/notifications/`)."""

    @extend_schema(
        summary="List authenticated user notifications within active workspace scope",
        parameters=[
            OpenApiParameter(name="unread_only", required=False, type=OpenApiTypes.BOOL),
            OpenApiParameter(name="event_type", required=False, type=OpenApiTypes.STR),
            OpenApiParameter(name="priority", required=False, type=OpenApiTypes.STR),
            OpenApiParameter(name="page", required=False, type=OpenApiTypes.INT),
            OpenApiParameter(name="page_size", required=False, type=OpenApiTypes.INT),
        ],
        responses={200: NotificationSerializer(many=True), 400: dict, 401: dict, 403: dict},
        tags=["Notifications"],
    )
    def get(self, request):
        grant = _require_active_notification_grant(request)
        queryset = scoped_notifications_queryset(request.user, grant)

        unread_only = parse_bool_param(request, "unread_only")
        if unread_only is True:
            queryset = queryset.filter(read_at__isnull=True)
        elif unread_only is False:
            queryset = queryset.filter(read_at__isnull=False)

        raw_event_type = (request.query_params.get("event_type") or "").strip()
        if raw_event_type:
            if raw_event_type not in APPROVED_NOTIFICATION_EVENT_TYPES:
                raise ValidationError({"event_type": f"Unsupported event_type '{raw_event_type}'."})
            queryset = queryset.filter(event_type=raw_event_type)

        raw_priority = (request.query_params.get("priority") or "").strip()
        if raw_priority:
            if raw_priority not in NotificationPriority.values:
                raise ValidationError({"priority": f"Unsupported priority '{raw_priority}'."})
            queryset = queryset.filter(priority=raw_priority)

        paginator = NextCarePageNumberPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = NotificationSerializer(
            page,
            many=True,
            context={"active_grant": grant, "request_user": request.user},
        )
        return paginator.get_paginated_response(serializer.data)


class NotificationUnreadCountView(APIView):
    """Return server-authoritative unread notification count (`GET /api/v1/notifications/unread-count/`)."""

    @extend_schema(
        summary="Get unread notification count for active user and workspace",
        responses={200: NotificationUnreadCountSerializer, 401: dict, 403: dict},
        tags=["Notifications"],
    )
    def get(self, request):
        grant = _require_active_notification_grant(request)
        unread_count = (
            scoped_notifications_queryset(request.user, grant)
            .filter(read_at__isnull=True)
            .count()
        )
        return api_success(
            {"unread_count": int(unread_count), "workspace_slug": grant.workspace.slug},
            request=request,
        )


class NotificationMarkReadView(APIView):
    """Mark a single notification as read (`POST /api/v1/notifications/{id}/read/`)."""

    @extend_schema(
        summary="Mark one scoped notification as read",
        request=None,
        responses={200: NotificationSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Notifications"],
    )
    def post(self, request, notification_id: uuid.UUID):
        grant = _require_active_notification_grant(request)
        notif = mark_notification_read(
            request, grant=grant, notification_id=notification_id
        )
        payload = NotificationSerializer(
            notif, context={"active_grant": grant, "request_user": request.user}
        ).data
        return api_success(payload, request=request)


class NotificationMarkAllReadView(APIView):
    """Mark all currently scoped unread notifications as read (`POST /api/v1/notifications/read-all/`)."""

    @extend_schema(
        summary="Mark all accessible unread notifications as read",
        request=NotificationMarkAllReadRequestSerializer,
        responses={200: NotificationMarkAllReadResponseSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Notifications"],
    )
    def post(self, request):
        grant = _require_active_notification_grant(request)
        serializer = NotificationMarkAllReadRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        payload = mark_all_notifications_read(
            request,
            grant=grant,
            event_type=serializer.validated_data.get("event_type"),
        )
        return api_success(payload, request=request)


# ---------------------------------------------------------------------------
# FR-COM Endpoints (Extending /api/v1/notifications/)
# ---------------------------------------------------------------------------


class NotificationPreferenceView(APIView):
    """Get or update authenticated user's notification channel & language preferences."""

    @extend_schema(
        summary="Get authenticated user notification preferences",
        responses={200: NotificationPreferenceSerializer, 401: dict, 403: dict},
        tags=["Communication"],
    )
    def get(self, request):
        _require_active_notification_grant(request)
        pref = get_or_create_user_preference(request.user)
        return api_success(NotificationPreferenceSerializer(pref).data, request=request)

    @extend_schema(
        summary="Update authenticated user notification preferences",
        request=NotificationPreferenceUpdateSerializer,
        responses={200: NotificationPreferenceSerializer, 400: dict, 401: dict, 403: dict, 409: dict},
        tags=["Communication"],
    )
    def put(self, request):
        _require_active_notification_grant(request)
        serializer = NotificationPreferenceUpdateSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        pref = update_user_preference(request, serializer.validated_data)
        return api_success(NotificationPreferenceSerializer(pref).data, request=request)


class NotificationTemplateCollectionView(APIView):
    """List or configure multilingual (EN/TE/UR) notification templates."""

    @extend_schema(
        summary="List communication notification templates",
        parameters=[
            OpenApiParameter(name="language", required=False, type=OpenApiTypes.STR, enum=TemplateLanguage.values),
            OpenApiParameter(name="channel", required=False, type=OpenApiTypes.STR, enum=CommunicationChannel.values),
            OpenApiParameter(name="event_type", required=False, type=OpenApiTypes.STR),
            OpenApiParameter(name="page", required=False, type=OpenApiTypes.INT),
            OpenApiParameter(name="page_size", required=False, type=OpenApiTypes.INT),
        ],
        responses={200: NotificationTemplateSerializer(many=True), 401: dict, 403: dict},
        tags=["Communication"],
    )
    def get(self, request):
        qs = list_templates_queryset(request)
        return paginate_queryset(qs, request, NotificationTemplateSerializer)

    @extend_schema(
        summary="Create or update a communication notification template",
        request=NotificationTemplateUpsertSerializer,
        responses={200: NotificationTemplateSerializer, 201: NotificationTemplateSerializer, 400: dict, 401: dict, 403: dict, 409: dict},
        tags=["Communication"],
    )
    def post(self, request):
        serializer = NotificationTemplateUpsertSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        tpl, replayed = upsert_notification_template(request, serializer.validated_data)
        return api_success(
            NotificationTemplateSerializer(tpl).data,
            request=request,
            status=200 if replayed else 201,
        )


class CommunicationDispatchCollectionView(APIView):
    """List or create auditable multi-channel communication dispatches."""

    @extend_schema(
        summary="List communication dispatches",
        parameters=[
            OpenApiParameter(name="status", required=False, type=OpenApiTypes.STR, enum=DeliveryStatus.values),
            OpenApiParameter(name="channel", required=False, type=OpenApiTypes.STR, enum=CommunicationChannel.values),
            OpenApiParameter(name="event_type", required=False, type=OpenApiTypes.STR),
            OpenApiParameter(name="page", required=False, type=OpenApiTypes.INT),
            OpenApiParameter(name="page_size", required=False, type=OpenApiTypes.INT),
        ],
        responses={200: CommunicationDispatchSerializer(many=True), 401: dict, 403: dict},
        tags=["Communication"],
    )
    def get(self, request):
        qs = list_dispatches_queryset(request)
        return paginate_queryset(qs, request, CommunicationDispatchSerializer)

    @extend_schema(
        summary="Create and attempt an idempotent communication dispatch",
        request=CommunicationDispatchCreateSerializer,
        responses={200: CommunicationDispatchSerializer, 201: CommunicationDispatchSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Communication"],
    )
    def post(self, request):
        serializer = CommunicationDispatchCreateSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        dispatch, replayed = create_communication_dispatch(request, serializer.validated_data)
        return api_success(
            CommunicationDispatchSerializer(dispatch).data,
            request=request,
            status=200 if replayed else 201,
        )


class CommunicationDispatchRetryView(APIView):
    """Retry a failed or provider-blocked communication dispatch."""

    @extend_schema(
        summary="Retry failed or blocked communication dispatch",
        request=CommunicationDispatchRetrySerializer,
        responses={200: CommunicationDispatchSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Communication"],
    )
    def post(self, request, dispatch_id: str):
        serializer = CommunicationDispatchRetrySerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        dispatch = retry_communication_dispatch(
            request, dispatch_id, serializer.validated_data
        )
        return api_success(CommunicationDispatchSerializer(dispatch).data, request=request)


class HospitalAnnouncementCollectionView(APIView):
    """List or publish hospital-wide or scoped staff announcements."""

    @extend_schema(
        summary="List hospital announcements",
        parameters=[
            OpenApiParameter(name="page", required=False, type=OpenApiTypes.INT),
            OpenApiParameter(name="page_size", required=False, type=OpenApiTypes.INT),
        ],
        responses={200: HospitalAnnouncementSerializer(many=True), 401: dict, 403: dict},
        tags=["Communication"],
    )
    def get(self, request):
        qs = list_announcements_queryset(request)
        return paginate_queryset(qs, request, HospitalAnnouncementSerializer)

    @extend_schema(
        summary="Publish hospital announcement via canonical notifications",
        request=HospitalAnnouncementCreateSerializer,
        responses={200: HospitalAnnouncementSerializer, 201: HospitalAnnouncementSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict, 424: dict},
        tags=["Communication"],
    )
    def post(self, request):
        serializer = HospitalAnnouncementCreateSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        ann, replayed = publish_hospital_announcement(request, serializer.validated_data)
        return api_success(
            HospitalAnnouncementSerializer(ann).data,
            request=request,
            status=200 if replayed else 201,
        )


class CommunicationEventIngestView(APIView):
    """Ingest canonical cross-module events via IntegrationInbox into communication dispatches."""

    @extend_schema(
        summary="Ingest domain event for multi-channel communication dispatch",
        request=CommunicationEventIngestSerializer,
        responses={200: CommunicationEventIngestResponseSerializer, 201: CommunicationEventIngestResponseSerializer, 400: dict, 401: dict, 403: dict},
        tags=["Communication"],
    )
    def post(self, request):
        serializer = CommunicationEventIngestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        result = ingest_domain_communication_event(request, serializer.validated_data)
        return api_success(
            result,
            request=request,
            status=200 if result.get("deduplicated") else 201,
        )
