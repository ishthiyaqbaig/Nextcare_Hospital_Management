from apps.iam.permissions import PortalPermission


class IcuPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-ICU Intensive Care Unit."""

    audit_module_code = "FR-ICU"
    audit_resource_type = "IcuStay"
