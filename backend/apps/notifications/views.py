import uuid

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from apps.common.pagination import NextCarePageNumberPagination
from apps.common.queries import parse_bool_param
from apps.common.responses import api_success
from apps.iam.permissions import check_portal_permission

from .models import NotificationPriority
from .serializers import (
    NotificationMarkAllReadRequestSerializer,
    NotificationMarkAllReadResponseSerializer,
    NotificationSerializer,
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
