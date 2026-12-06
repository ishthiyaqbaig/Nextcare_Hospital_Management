from apps.iam.permissions import PortalPermission


class OpdEncounterPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-OPD Doctor workflows.

    View-level checks restrict entry to active `R-03` sessions inside the
    `doctor` workspace with required `FR-OPD` RBAC permissions. Every B4 OPD
    endpoint (`worklist`, `encounter list/detail`, `update`, `start`,
    `complete`) must additionally enforce assigned-doctor and active matching
    departmental workspace-grant ownership via `apps.opd.services`
    (`filter_encounters_for_doctor`, `get_authorized_encounter_for_doctor`,
    `authorize_doctor_encounter_access`).
    """

    allowed_workspaces = ("doctor",)
    allowed_role_codes = ("R-03",)
    audit_module_code = "FR-OPD"
    audit_resource_type = "Encounter"
