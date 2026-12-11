from apps.iam.permissions import PortalPermission


class RadiologyPortalPermission(PortalPermission):
    audit_module_code = "FR-RAD"
    audit_resource_type = "Radiology"
