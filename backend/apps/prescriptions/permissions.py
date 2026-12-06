from apps.iam.permissions import PortalPermission


class PrescriptionPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-RX Doctor & Pharmacy workflows."""

    audit_module_code = "FR-RX"
    audit_resource_type = "Prescription"
