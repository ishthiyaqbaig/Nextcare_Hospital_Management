from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission, check_portal_permission


class ScopedPortalPermission(PortalPermission):
    """PortalPermission subclass that reads policy attrs from view or permission instance."""

    required_permissions = None
    allowed_workspaces = None
    allowed_role_codes = None
    audit_module_code = "FR-PAT"
    audit_resource_type = "Patient"

    def has_permission(self, request, view) -> bool:
        method = request.method.upper()
        perm_map = getattr(view, "permission_map", None) or getattr(self, "permission_map", None) or {}
        required_permissions = perm_map.get(
            method,
            getattr(view, "required_permissions", None) or getattr(self, "required_permissions", None),
        )

        ws_map = getattr(view, "allowed_workspaces_map", None) or getattr(self, "allowed_workspaces_map", None) or {}
        allowed_workspaces = ws_map.get(
            method,
            getattr(view, "allowed_workspaces", None) or getattr(self, "allowed_workspaces", None),
        )

        role_map = getattr(view, "allowed_role_codes_map", None) or getattr(self, "allowed_role_codes_map", None) or {}
        allowed_role_codes = role_map.get(
            method,
            getattr(view, "allowed_role_codes", None) or getattr(self, "allowed_role_codes", None),
        )

        dept_id = None
        dept_getter = getattr(view, "get_permission_department_id", None)
        if callable(dept_getter):
            dept_id = dept_getter(request)

        check_portal_permission(
            request,
            required_permissions=required_permissions,
            allowed_workspaces=allowed_workspaces,
            allowed_role_codes=allowed_role_codes,
            department_id=dept_id,
            audit_module_code=getattr(view, "audit_module_code", self.audit_module_code),
            audit_resource_type=getattr(view, "audit_resource_type", self.audit_resource_type),
        )
        return True


class PatientRegistrationPermission(ScopedPortalPermission):
    """Consume centralized IAM `PortalPermission` for FR-PAT Reception registration."""

    allowed_workspaces = ("reception",)
    allowed_role_codes = ("R-05",)
    required_permissions = [("FR-PAT", "patient", PermissionAction.CREATE)]
    audit_module_code = "FR-PAT"
    audit_resource_type = "Patient"
