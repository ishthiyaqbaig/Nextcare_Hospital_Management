from zoneinfo import ZoneInfo

from django.utils import timezone
from rest_framework import serializers

IST_TZ = ZoneInfo("Asia/Kolkata")


class AuditEventReadSerializer(serializers.Serializer):
    """PHI-safe, redacted read serializer for Administration Audit Trail Explorer."""

    id = serializers.UUIDField(read_only=True)
    event_time = serializers.DateTimeField(read_only=True)
    event_time_ist = serializers.SerializerMethodField()
    actor_username = serializers.SerializerMethodField()
    actor_role_code = serializers.CharField(read_only=True)
    module_code = serializers.CharField(read_only=True)
    action = serializers.CharField(read_only=True)
    resource_type = serializers.CharField(read_only=True)
    resource_id = serializers.UUIDField(read_only=True, allow_null=True)
    outcome = serializers.CharField(read_only=True)

    def get_event_time_ist(self, obj) -> str:
        local_dt = timezone.localtime(obj.event_time, IST_TZ)
        return local_dt.strftime("%d %b %Y, %I:%M:%S %p IST")

    def get_actor_username(self, obj) -> str:
        if obj.actor_user_id and getattr(obj, "actor_user", None):
            return obj.actor_user.username
        return "system"
