from rest_framework.permissions import BasePermission

from apps.iam.permissions import check_portal_permission

MORTUARY_ROLE_CODES = ("R-01", "R-02", "R-03", "R-04", "R-13", "R-15")
MORTUARY_STAFF_ROLE_CODES = ("R-01", "R-02", "R-04", "R-13")
MORTUARY_APPROVER_ROLE_CODES = ("R-02",)
MORTUARY_HANDOVER_ROLE_CODES = ("R-01", "R-02", "R-04")
MORTUARY_AUDIT_ROLE_CODES = ("R-01", "R-02", "R-15")


class MortuaryPortalPermission(BasePermission):
    """FR-MOR uses the existing Facilities grant with explicit module permissions."""

    def has_permission(self, request, view) -> bool:
        method = request.method.upper()
        required = (getattr(view, "permission_map", None) or {}).get(
            method, getattr(view, "required_permissions", None)
        )
        roles = (getattr(view, "allowed_role_codes_map", None) or {}).get(
            method, getattr(view, "allowed_role_codes", MORTUARY_ROLE_CODES)
        )
        workspaces = getattr(view, "allowed_workspaces", ("facilities",))
        check_portal_permission(
            request,
            required_permissions=required,
            allowed_workspaces=workspaces,
            allowed_role_codes=roles,
            audit_module_code="FR-MOR",
            audit_resource_type=getattr(view, "audit_resource_type", "MortuaryWorkspace"),
        )
        return True
