from rest_framework.permissions import BasePermission

from apps.iam.permissions import check_portal_permission

COM_READ_WORKSPACES = (
    "administration",
    "management",
    "reception",
    "billing",
    "finance",
    "quality",
    "doctor",
    "nursing",
    "ipd",
    "pharmacy",
    "laboratory",
    "radiology",
    "supply-chain",
    "facilities",
    "patient",
)
COM_STAFF_WORKSPACES = (
    "administration",
    "management",
    "reception",
    "billing",
    "finance",
    "quality",
    "supply-chain",
    "facilities",
)
COM_ADMIN_WORKSPACES = ("administration", "management", "quality")

COM_READ_ROLES = (
    "R-01",
    "R-02",
    "R-03",
    "R-04",
    "R-05",
    "R-06",
    "R-07",
    "R-08",
    "R-09",
    "R-10",
    "R-11",
    "R-12",
    "R-13",
    "R-14",
    "R-15",
)
COM_STAFF_ROLES = ("R-01", "R-02", "R-05", "R-10", "R-11", "R-13")
COM_ADMIN_ROLES = ("R-01", "R-02", "R-05", "R-10")


class ComPortalPermission(BasePermission):
    """Method-aware RBAC and workspace checks for FR-COM Communication extensions."""

    def has_permission(self, request, view) -> bool:
        method = request.method.upper()
        perm_map = getattr(view, "permission_map", None) or {}
        required_permissions = perm_map.get(
            method, getattr(view, "required_permissions", None)
        )
        ws_map = getattr(view, "allowed_workspaces_map", None) or {}
        allowed_workspaces = ws_map.get(
            method, getattr(view, "allowed_workspaces", COM_READ_WORKSPACES)
        )
        role_map = getattr(view, "allowed_role_codes_map", None) or {}
        allowed_role_codes = role_map.get(
            method, getattr(view, "allowed_role_codes", COM_READ_ROLES)
        )
        check_portal_permission(
            request,
            required_permissions=required_permissions,
            allowed_workspaces=allowed_workspaces,
            allowed_role_codes=allowed_role_codes,
            audit_module_code="FR-COM",
            audit_resource_type=getattr(view, "audit_resource_type", "CommunicationDispatch"),
        )
        return True
