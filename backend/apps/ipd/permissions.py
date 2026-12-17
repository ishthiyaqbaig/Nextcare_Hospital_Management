from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission


class IpdPortalPermission(PortalPermission):
    """Fail-closed RBAC + active workspace grant enforcement for FR-IPD."""

    permission_map = {
        "GET": [("FR-IPD", "admission", PermissionAction.VIEW)],
        "POST": [("FR-IPD", "admission", PermissionAction.CREATE)],
        "PATCH": [("FR-IPD", "admission", PermissionAction.UPDATE)],
    }
    allowed_workspaces_map = {
        "GET": (
            "ipd",
            "nursing",
            "doctor",
            "emergency",
            "icu",
            "operation-theatre",
            "maternity",
            "billing",
            "administration",
            "management",
        ),
        "POST": ("ipd", "doctor", "nursing", "emergency", "administration"),
        "PATCH": ("ipd", "doctor", "nursing", "administration"),
    }
    allowed_role_codes_map = {
        "GET": ("R-01", "R-02", "R-03", "R-04", "R-05", "R-10"),
        "POST": ("R-01", "R-03", "R-04", "R-05"),
        "PATCH": ("R-01", "R-03", "R-04"),
    }
