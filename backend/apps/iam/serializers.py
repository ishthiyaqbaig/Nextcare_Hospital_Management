from rest_framework import serializers


class LoginRequestSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    workspace_slug = serializers.SlugField(max_length=60)


class WorkspaceSelectSerializer(serializers.Serializer):
    grant_id = serializers.UUIDField()


class WorkspaceGrantSummarySerializer(serializers.Serializer):
    grant_id = serializers.UUIDField()
    workspace_slug = serializers.SlugField()
    workspace_name = serializers.CharField()
    portal_index = serializers.IntegerField()
    role_code = serializers.CharField()
    department_id = serializers.UUIDField(allow_null=True)


class PortalSummarySerializer(serializers.Serializer):
    index = serializers.IntegerField()
    slug = serializers.SlugField()
    name = serializers.CharField()
    audience = serializers.CharField()
    accent = serializers.CharField()
    requires_grant = serializers.BooleanField()
