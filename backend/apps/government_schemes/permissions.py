from rest_framework.permissions import BasePermission

from apps.iam.permissions import check_portal_permission

GOV_READ_WORKSPACES = (
    "insurance",
    "billing",
    "finance",
    "administration",
    "management",
    "reception",
    "ipd",
    "medical-records",
    "quality",
    "patient",
)
GOV_STAFF_WRITE_WORKSPACES = (
    "insurance",
    "billing",
    "finance",
    "administration",
    "management",
    "reception",
)
GOV_CONFIG_WORKSPACES = ("insurance", "administration", "management", "billing", "finance")
GOV_FINANCE_REVIEW_WORKSPACES = ("insurance", "billing", "finance", "administration", "management")

GOV_READ_ROLES = ("R-01", "R-02", "R-05", "R-10", "R-11", "R-14", "R-15")
GOV_STAFF_WRITE_ROLES = ("R-01", "R-02", "R-05", "R-10", "R-11")
GOV_CONFIG_ROLES = ("R-01", "R-02", "R-10", "R-11")
GOV_FINANCE_ROLES = ("R-01", "R-02", "R-10", "R-11")


class GovSchemePortalPermission(BasePermission):
    """Method-aware RBAC and V4 portal authorization for FR-GOV Government Schemes."""

    def has_permission(self, request, view) -> bool:
        method = request.method.upper()
        perm_map = getattr(view, "permission_map", None) or {}
        required_permissions = perm_map.get(
            method, getattr(view, "required_permissions", None)
        )
        ws_map = getattr(view, "allowed_workspaces_map", None) or {}
        allowed_workspaces = ws_map.get(
            method, getattr(view, "allowed_workspaces", GOV_READ_WORKSPACES)
        )
        role_map = getattr(view, "allowed_role_codes_map", None) or {}
        allowed_role_codes = role_map.get(
            method, getattr(view, "allowed_role_codes", GOV_READ_ROLES)
        )
        check_portal_permission(
            request,
            required_permissions=required_permissions,
            allowed_workspaces=allowed_workspaces,
            allowed_role_codes=allowed_role_codes,
            audit_module_code="FR-GOV",
            audit_resource_type=getattr(view, "audit_resource_type", "GovSchemeClaim"),
        )
        return True
