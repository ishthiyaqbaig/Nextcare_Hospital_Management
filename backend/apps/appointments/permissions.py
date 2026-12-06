from apps.iam.permissions import PortalPermission


class AppointmentPortalPermission(PortalPermission):
    """Consume centralized IAM PortalPermission with FR-APT defaults."""

    audit_module_code = "FR-APT"
    audit_resource_type = "Appointment"
