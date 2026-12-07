from apps.iam.permissions import PortalPermission


class NursingPortalPermission(PortalPermission):
    """Centralized IAM PortalPermission configured for FR-NUR outpatient Nursing workflows.

    Worklist, draft creation, draft editing, and assessment completion are restricted to
    active `R-04` (Nurse) sessions inside the `nursing` workspace.
    Read endpoints also permit active `R-03` (Doctor) sessions inside the `doctor`
    workspace, with service-layer enforcement restricting doctors strictly to
    completed assessments on their own assigned department Encounters.
    """

    audit_module_code = "FR-NUR"
    audit_resource_type = "NursingAssessment"
