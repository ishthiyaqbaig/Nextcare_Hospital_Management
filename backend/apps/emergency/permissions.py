from apps.iam.permissions import PortalPermission


class EmergencyPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-ER Emergency & Casualty."""

    audit_module_code = "FR-ER"
    audit_resource_type = "EmergencyVisit"
