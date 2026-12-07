from rest_framework import serializers

from .models import Notification
from .services import APPROVED_NOTIFICATION_EVENT_TYPES, is_deep_link_authorized


class NotificationSerializer(serializers.ModelSerializer):
    is_read = serializers.BooleanField(read_only=True)
    deep_link_allowed = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id",
            "event_type",
            "event_key",
            "module_code",
            "resource_type",
            "resource_id",
            "workspace_slug",
            "department_id",
            "title",
            "message",
            "priority",
            "action_path",
            "deep_link_allowed",
            "correlation_id",
            "created_at",
            "read_at",
            "is_read",
        ]
        read_only_fields = fields

    def get_deep_link_allowed(self, obj: Notification) -> bool:
        grant = self.context.get("active_grant")
        user = self.context.get("request_user")
        if grant is None or user is None:
            return False
        return is_deep_link_authorized(obj, grant, user)


class NotificationUnreadCountSerializer(serializers.Serializer):
    unread_count = serializers.IntegerField()
    workspace_slug = serializers.CharField()


class NotificationMarkAllReadRequestSerializer(serializers.Serializer):
    event_type = serializers.ChoiceField(
        choices=sorted(APPROVED_NOTIFICATION_EVENT_TYPES),
        required=False,
        allow_blank=True,
    )


class NotificationMarkAllReadResponseSerializer(serializers.Serializer):
    updated_count = serializers.IntegerField()
    unread_count = serializers.IntegerField()
    read_at = serializers.DateTimeField()
    workspace_slug = serializers.CharField()
