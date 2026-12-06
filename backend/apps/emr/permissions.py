from apps.iam.permissions import PortalPermission


class EmrPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-EMR Doctor workflows.

    Restricts HTTP entry to active `R-03` clinicians inside the `doctor` workspace
    with exact `FR-EMR` permissions. Service-layer checks additionally enforce
    assigned-doctor Encounter and assigned-patient clinical isolation.
    """

    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-EMR"
    audit_resource_type = "Encounter"
