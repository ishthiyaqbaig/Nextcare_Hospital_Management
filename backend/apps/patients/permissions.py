from rest_framework.permissions import BasePermission

from apps.audit.models import AuditOutcome
from apps.iam.models import PermissionAction, UserSession
from apps.iam.services import active_grants_for_user, has_scoped_permission

from .dependencies import record_patient_audit


class PatientRegistrationPermission(BasePermission):
    """Enforce centralized IAM authentication, Reception grant, and FR-PAT create scope."""

    message = "You do not have permission to register patients in this workspace."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        auth_session = getattr(request, "auth", None)
        if not user or not user.is_authenticated:
            return False

        if not isinstance(auth_session, UserSession):
            record_patient_audit(
                request,
                actor_user=user,
                action="patient.registration_denied",
                resource_type="Patient",
                outcome=AuditOutcome.DENIED,
                reason="missing_user_session",
            )
            return False

        grant = auth_session.active_grant
        if grant is None or grant.workspace.slug != "reception":
            record_patient_audit(
                request,
                actor_user=user,
                actor_role_code=grant.user_role.role.code if grant else "",
                action="patient.registration_denied",
                resource_type="Patient",
                outcome=AuditOutcome.DENIED,
                reason="workspace_not_reception",
            )
            return False

        if not active_grants_for_user(user).filter(id=grant.id).exists():
            record_patient_audit(
                request,
                actor_user=user,
                actor_role_code=grant.user_role.role.code,
                action="patient.registration_denied",
                resource_type="Patient",
                outcome=AuditOutcome.DENIED,
                reason="grant_or_role_inactive",
            )
            return False

        allowed = has_scoped_permission(
            user,
            grant,
            module_code="FR-PAT",
            resource_code="patient",
            action=PermissionAction.CREATE,
        )
        if not allowed:
            record_patient_audit(
                request,
                actor_user=user,
                actor_role_code=grant.user_role.role.code,
                action="patient.registration_denied",
                resource_type="Patient",
                outcome=AuditOutcome.DENIED,
                reason="missing_fr_pat_create_permission",
            )
        return allowed
