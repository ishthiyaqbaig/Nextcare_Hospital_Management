from apps.iam.permissions import PortalPermission


class OtPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-OT Operation Theatre."""

    audit_module_code = "FR-OT"
    audit_resource_type = "OtSurgery"
