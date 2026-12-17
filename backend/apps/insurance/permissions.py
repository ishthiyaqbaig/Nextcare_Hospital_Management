from rest_framework.permissions import BasePermission

from apps.iam.permissions import check_portal_permission

INS_READ_WORKSPACES = (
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
INS_STAFF_WRITE_WORKSPACES = (
    "insurance",
    "billing",
    "finance",
    "administration",
    "management",
    "reception",
)
INS_CONFIG_WORKSPACES = ("insurance", "administration", "management", "billing", "finance")
INS_FINANCE_REVIEW_WORKSPACES = ("insurance", "billing", "finance", "administration", "management")

INS_READ_ROLES = ("R-01", "R-02", "R-05", "R-10", "R-11", "R-14", "R-15")
INS_STAFF_WRITE_ROLES = ("R-01", "R-02", "R-05", "R-10", "R-11")
INS_CONFIG_ROLES = ("R-01", "R-02", "R-10", "R-11")
INS_FINANCE_ROLES = ("R-01", "R-02", "R-10", "R-11")


class InsurancePortalPermission(BasePermission):
    """Method-aware RBAC and V4 portal authorization for FR-INS Insurance & TPA."""

    def has_permission(self, request, view) -> bool:
        method = request.method.upper()
        perm_map = getattr(view, "permission_map", None) or {}
        required_permissions = perm_map.get(
            method, getattr(view, "required_permissions", None)
        )
        ws_map = getattr(view, "allowed_workspaces_map", None) or {}
        allowed_workspaces = ws_map.get(
            method, getattr(view, "allowed_workspaces", INS_READ_WORKSPACES)
        )
        role_map = getattr(view, "allowed_role_codes_map", None) or {}
        allowed_role_codes = role_map.get(
            method, getattr(view, "allowed_role_codes", INS_READ_ROLES)
        )
        check_portal_permission(
            request,
            required_permissions=required_permissions,
            allowed_workspaces=allowed_workspaces,
            allowed_role_codes=allowed_role_codes,
            audit_module_code="FR-INS",
            audit_resource_type=getattr(view, "audit_resource_type", "InsuranceClaim"),
        )
        return True
