from apps.iam.permissions import PortalPermission


class MaternityPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-MAT Maternity & Newborn."""

    audit_module_code = "FR-MAT"
    audit_resource_type = "MaternityEpisode"
