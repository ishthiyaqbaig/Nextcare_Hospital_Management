from apps.iam.permissions import PortalPermission


class EmrPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-EMR Doctor & Nurse workflows.

    Views specify per-method `allowed_workspaces` / `allowed_workspaces_map` and
    `allowed_role_codes` / `allowed_role_codes_map`:
    - `R-03` (`doctor` workspace): scoped read/write clinical EMR workflows.
    - `R-04` (`nursing` workspace): strictly scoped read-only `GET` access.
    """

    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-EMR"
    audit_resource_type = "Encounter"
