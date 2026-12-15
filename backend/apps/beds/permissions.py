from apps.iam.permissions import PortalPermission


class BedPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-BED workflows."""

    allowed_workspaces = (
        "ipd",
        "administration",
        "nursing",
        "doctor",
        "reception",
        "emergency",
        "management",
    )
    allowed_role_codes = ("R-01", "R-02", "R-03", "R-04", "R-05")
    audit_module_code = "FR-BED"
    audit_resource_type = "Bed"
