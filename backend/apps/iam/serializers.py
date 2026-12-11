from rest_framework import serializers


class LoginRequestSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    workspace_slug = serializers.SlugField(max_length=60)


class UnifiedLoginRequestSerializer(serializers.Serializer):
    """Email/username sign-in that lets the server select an authorised grant."""

    identifier = serializers.CharField(max_length=254)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    audience = serializers.ChoiceField(
        choices=("patient", "staff"), required=False, default="patient"
    )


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


class RoleCatalogSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    code = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)


class PermissionCatalogSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    module_code = serializers.CharField(read_only=True)
    resource_code = serializers.CharField(read_only=True)
    action = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
