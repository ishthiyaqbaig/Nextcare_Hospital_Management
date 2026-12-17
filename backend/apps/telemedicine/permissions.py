from rest_framework.permissions import BasePermission

from apps.iam.permissions import check_portal_permission

TEL_READ_WORKSPACES = (
    "doctor",
    "reception",
    "administration",
    "management",
    "nursing",
    "billing",
    "medical-records",
    "quality",
    "patient",
)
TEL_BOOKING_WORKSPACES = (
    "reception",
    "administration",
    "management",
    "doctor",
    "patient",
)
TEL_ADMIN_WORKSPACES = ("administration", "management")
TEL_STAFF_BOOKING_WORKSPACES = ("reception", "administration", "management")
TEL_DOCTOR_WORKSPACE = ("doctor",)
TEL_PARTICIPANT_WORKSPACES = ("doctor", "patient", "nursing", "reception")

TEL_READ_ROLES = ("R-01", "R-02", "R-03", "R-04", "R-05", "R-10", "R-14", "R-15")
TEL_BOOKING_ROLES = ("R-01", "R-02", "R-03", "R-05", "R-14")
TEL_STAFF_APPROVE_ROLES = ("R-01", "R-02", "R-05")
TEL_CONFIG_ROLES = ("R-01", "R-02")
TEL_DOCTOR_ROLES = ("R-03",)
TEL_PARTICIPANT_ROLES = ("R-03", "R-14", "R-04", "R-05")


class TelemedicinePortalPermission(BasePermission):
    """Method-aware RBAC and workspace check across staff and patient telemedicine portals."""

    def has_permission(self, request, view) -> bool:
        method = request.method.upper()
        perm_map = getattr(view, "permission_map", None) or {}
        required_permissions = perm_map.get(
            method, getattr(view, "required_permissions", None)
        )
        ws_map = getattr(view, "allowed_workspaces_map", None) or {}
        allowed_workspaces = ws_map.get(
            method, getattr(view, "allowed_workspaces", TEL_READ_WORKSPACES)
        )
        role_map = getattr(view, "allowed_role_codes_map", None) or {}
        allowed_role_codes = role_map.get(
            method, getattr(view, "allowed_role_codes", TEL_READ_ROLES)
        )
        check_portal_permission(
            request,
            required_permissions=required_permissions,
            allowed_workspaces=allowed_workspaces,
            allowed_role_codes=allowed_role_codes,
            audit_module_code="FR-TEL",
            audit_resource_type=getattr(view, "audit_resource_type", "TelemedicineConsultation"),
        )
        return True
