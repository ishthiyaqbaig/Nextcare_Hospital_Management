from apps.iam.permissions import PortalPermission
from apps.iam.services import active_grants_for_user


class LaboratoryPortalPermission(PortalPermission):
    audit_module_code = "FR-LAB"
    audit_resource_type = "Laboratory"

    def get_permission_department_id(self, request):
        user = getattr(request, "user", None)
        session = getattr(request, "auth", None)
        if not user or not getattr(user, "is_authenticated", False) or not session:
            return None
        grant = active_grants_for_user(user).filter(id=getattr(session, "active_grant_id", None)).first()
        return grant.user_role.department_id if grant else None


class PatientLaboratoryPermission(PortalPermission):
    allowed_workspaces = ("patient",)
    allowed_role_codes = ("R-14",)
    required_permissions = [("FR-LAB", "lab_report", "view")]
    audit_module_code = "FR-LAB"
    audit_resource_type = "LabReport"

    def get_permission_department_id(self, request):
        return None
