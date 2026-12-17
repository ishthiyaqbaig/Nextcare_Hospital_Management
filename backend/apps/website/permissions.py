from rest_framework.permissions import BasePermission

from apps.iam.permissions import check_portal_permission

WEBSITE_CMS_WORKSPACES = ("administration",)
WEBSITE_TRIAGE_WORKSPACES = ("administration", "reception")

WEBSITE_CMS_ROLE_CODES = ("R-01", "R-02", "R-16")
WEBSITE_TRIAGE_ROLE_CODES = ("R-01", "R-02", "R-05", "R-15")


class WebsitePortalPermission(BasePermission):
    """Method-aware RBAC & workspace enforcement for FR-WEB management endpoints."""

    def has_permission(self, request, view) -> bool:
        method = request.method.upper()
        perm_map = getattr(view, "permission_map", None) or {}
        required_permissions = perm_map.get(
            method, getattr(view, "required_permissions", None)
        )
        ws_map = getattr(view, "allowed_workspaces_map", None) or {}
        allowed_workspaces = ws_map.get(
            method, getattr(view, "allowed_workspaces", WEBSITE_CMS_WORKSPACES)
        )
        role_map = getattr(view, "allowed_role_codes_map", None) or {}
        allowed_role_codes = role_map.get(
            method, getattr(view, "allowed_role_codes", WEBSITE_CMS_ROLE_CODES)
        )
        check_portal_permission(
            request,
            required_permissions=required_permissions,
            allowed_workspaces=allowed_workspaces,
            allowed_role_codes=allowed_role_codes,
            audit_module_code="FR-WEB",
            audit_resource_type=getattr(view, "audit_resource_type", "WebsitePage"),
        )
        return True
