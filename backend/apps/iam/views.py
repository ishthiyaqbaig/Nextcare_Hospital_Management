from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.common.exceptions import api_error
from apps.common.responses import api_success

from .constants import V4_PORTALS
from .models import Workspace
from .serializers import (
    LoginRequestSerializer,
    PortalSummarySerializer,
    WorkspaceGrantSummarySerializer,
    WorkspaceSelectSerializer,
)
from .services import (
    LoginError,
    active_grants_for_user,
    authenticate_portal_login,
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
