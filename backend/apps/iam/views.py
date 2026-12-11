from django.db.models import Q
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.common.exceptions import api_error
from apps.common.queries import (
    paginate_queryset,
    parse_bool_param,
    parse_ordering_param,
)
from apps.common.responses import api_success

from .constants import V4_PORTALS
from .models import Permission, PermissionAction, Role, Workspace
from .permissions import PortalPermission
from .serializers import (
    LoginRequestSerializer,
    UnifiedLoginRequestSerializer,
    PermissionCatalogSerializer,
    PortalSummarySerializer,
    RoleCatalogSerializer,
    WorkspaceGrantSummarySerializer,
    WorkspaceSelectSerializer,
)
from .services import (
    LoginError,
    active_grants_for_user,
    authenticate_portal_login,
    authenticate_unified_login,
    logout_session,
    select_workspace_grant,
)


class PublicPortalCatalogView(APIView):
    """Non-sensitive V4 portal list for the gateway shell (no user grants exposed)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="List V4 portal definitions",
        responses={200: PortalSummarySerializer(many=True)},
        tags=["Auth"],
    )
    def get(self, request):
        get_token(request)
        if Workspace.objects.exists():
            portals = [
                {
                    "index": ws.portal_index,
                    "slug": ws.slug,
                    "name": ws.name,
                    "audience": ws.audience,
                    "accent": ws.accent_hex,
                    "requires_grant": ws.requires_grant,
                }
                for ws in Workspace.objects.filter(is_enabled=True).order_by("portal_index")
            ]
        else:
            portals = V4_PORTALS
        return api_success(portals, request=request)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    """Centralized authentication endpoint serving all V4 department-specific logins."""

    permission_classes = [AllowAny]

    @extend_schema(
        summary="Authenticate user into requested V4 portal",
        request=LoginRequestSerializer,
        responses={200: dict, 400: dict, 401: dict, 403: dict},
        tags=["Auth"],
    )
    def post(self, request):
        serializer = LoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user, matching_grant, _ = authenticate_portal_login(
                request,
                username=serializer.validated_data["username"],
                password=serializer.validated_data["password"],
                workspace_slug=serializer.validated_data["workspace_slug"],
            )
        except LoginError as exc:
            return api_error(
                code=exc.code,
                message=exc.message,
                status_code=exc.status_code,
                request=request,
            )

        workspace = matching_grant.workspace
        return api_success(
            {
                "user": {
                    "id": str(user.id),
                    "username": user.username,
                    "full_name": user.full_name,
                    "identity_type": user.identity_type,
                },
                "active_workspace": {
                    "grant_id": str(matching_grant.id),
                    "slug": workspace.slug,
                    "name": workspace.name,
                    "portal_index": workspace.portal_index,
                    "audience": workspace.audience,
                    "role_code": matching_grant.user_role.role.code,
                    "role_name": matching_grant.user_role.role.name,
                    "department_id": (
                        str(matching_grant.user_role.department_id)
                        if matching_grant.user_role.department_id
                        else None
                    ),
                    "department_name": (
                        matching_grant.user_role.department.name
                        if matching_grant.user_role.department
                        else None
                    ),
                },
            },
            request=request,
        )


@method_decorator(csrf_protect, name="dispatch")
class UnifiedLoginView(APIView):
    """Email/username login that resolves a user's authorised default workspace."""

    permission_classes = [AllowAny]

    @extend_schema(
        summary="Authenticate and resolve an authorised default workspace",
        request=UnifiedLoginRequestSerializer,
        responses={200: dict, 400: dict, 401: dict, 403: dict},
        tags=["Auth"],
    )
    def post(self, request):
        serializer = UnifiedLoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user, matching_grant, _ = authenticate_unified_login(
                request,
                identifier=serializer.validated_data["identifier"],
                password=serializer.validated_data["password"],
                audience=serializer.validated_data["audience"],
            )
        except LoginError as exc:
            return api_error(code=exc.code, message=exc.message, status_code=exc.status_code, request=request)
        workspace = matching_grant.workspace
        return api_success({
            "user": {"id": str(user.id), "username": user.username, "full_name": user.full_name, "identity_type": user.identity_type},
            "active_workspace": {"grant_id": str(matching_grant.id), "slug": workspace.slug, "name": workspace.name, "portal_index": workspace.portal_index, "audience": workspace.audience, "role_code": matching_grant.user_role.role.code},
        }, request=request)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="End authenticated session",
        request=None,
        responses={200: dict, 401: dict},
        tags=["Auth"],
    )
    def post(self, request):
        logout_session(request)
        return api_success({"logged_out": True}, request=request)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get current user and active workspace",
        responses={200: dict, 401: dict},
        tags=["Auth"],
    )
    def get(self, request):
        active_grant_id = request.session.get("active_grant_id")
        active_grant = None
        if active_grant_id:
            active_grant = (
                active_grants_for_user(request.user).filter(id=active_grant_id).first()
            )
        return api_success(
            {
                "id": str(request.user.id),
                "username": request.user.username,
                "full_name": request.user.full_name,
                "identity_type": request.user.identity_type,
                "active_workspace": (
                    {
                        "grant_id": str(active_grant.id),
                        "slug": active_grant.workspace.slug,
                        "name": active_grant.workspace.name,
                        "portal_index": active_grant.workspace.portal_index,
                        "audience": active_grant.workspace.audience,
                        "role_code": active_grant.user_role.role.code,
                        "role_name": active_grant.user_role.role.name,
                        "department_id": (
                            str(active_grant.user_role.department_id)
                            if active_grant.user_role.department_id
                            else None
                        ),
                        "department_name": (
                            active_grant.user_role.department.name
                            if active_grant.user_role.department
                            else None
                        ),
                    }
                    if active_grant
                    else None
                ),
            },
            request=request,
        )


class WorkspaceListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="List authorized workspace grants",
        responses={200: WorkspaceGrantSummarySerializer(many=True), 401: dict},
        tags=["Auth"],
    )
    def get(self, request):
        grants = active_grants_for_user(request.user)
        data = [
            {
                "grant_id": str(g.id),
                "workspace_slug": g.workspace.slug,
                "workspace_name": g.workspace.name,
                "portal_index": g.workspace.portal_index,
                "role_code": g.user_role.role.code,
                "department_id": (
                    str(g.user_role.department_id) if g.user_role.department_id else None
                ),
            }
            for g in grants
        ]
        return api_success(data, request=request)


class WorkspaceSelectView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Switch active workspace grant",
        request=WorkspaceSelectSerializer,
        responses={200: dict, 401: dict, 403: dict},
        tags=["Auth"],
    )
    def post(self, request):
        serializer = WorkspaceSelectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        grant = select_workspace_grant(
            request, grant_id=serializer.validated_data["grant_id"]
        )
        return api_success(
            {
                "grant_id": str(grant.id),
                "workspace_slug": grant.workspace.slug,
                "workspace_name": grant.workspace.name,
                "portal_index": grant.workspace.portal_index,
                "role_code": grant.user_role.role.code,
                "department_id": (
                    str(grant.user_role.department_id)
                    if grant.user_role.department_id
                    else None
                ),
            },
            request=request,
        )


class RoleListView(APIView):
    """List authoritative NextCare roles for IAM oversight (R-01, R-15, R-16)."""

    permission_classes = [PortalPermission]
    required_permissions = [("FR-IAM", "roles", PermissionAction.VIEW)]
    allowed_role_codes = ("R-01", "R-15", "R-16")
    audit_module_code = "FR-IAM"
    audit_resource_type = "Role"

    @extend_schema(
        summary="List IAM roles",
        responses={200: RoleCatalogSerializer(many=True), 401: dict, 403: dict},
        tags=["IAM"],
    )
    def get(self, request):
        queryset = Role.objects.all()
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(Q(code__icontains=search) | Q(name__icontains=search))
        is_active = parse_bool_param(request, "is_active")
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)
        ordering = parse_ordering_param(
            request,
            allowed=("code", "-code", "name", "-name"),
            default="code",
        )
        queryset = queryset.order_by(ordering)
        return paginate_queryset(queryset, request, RoleCatalogSerializer)


class PermissionListView(APIView):
    """List granular module/resource/action permissions for IAM oversight (R-01, R-15, R-16)."""

    permission_classes = [PortalPermission]
    required_permissions = [("FR-IAM", "permissions", PermissionAction.VIEW)]
    allowed_role_codes = ("R-01", "R-15", "R-16")
    audit_module_code = "FR-IAM"
    audit_resource_type = "Permission"

    @extend_schema(
        summary="List IAM permissions",
        responses={200: PermissionCatalogSerializer(many=True), 401: dict, 403: dict},
        tags=["IAM"],
    )
    def get(self, request):
        queryset = Permission.objects.all()
        module_code = (request.query_params.get("module_code") or "").strip()
        if module_code:
            queryset = queryset.filter(module_code=module_code)
        resource_code = (request.query_params.get("resource_code") or "").strip()
        if resource_code:
            queryset = queryset.filter(resource_code=resource_code)
        action = (request.query_params.get("action") or "").strip()
        if action:
            queryset = queryset.filter(action=action)
        ordering = parse_ordering_param(
            request,
            allowed=("module_code", "-module_code", "resource_code", "action"),
            default="module_code",
        )
        queryset = queryset.order_by(ordering, "resource_code", "action")
        return paginate_queryset(queryset, request, PermissionCatalogSerializer)
