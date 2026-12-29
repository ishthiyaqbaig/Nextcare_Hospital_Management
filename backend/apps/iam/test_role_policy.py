import pytest
from django.utils import timezone
from apps.iam.models import Permission, PermissionAction, RolePermission, ScopeType, UserSession
from apps.iam.services import has_scoped_permission
from apps.iam.test_security_integration import iam_fixture, iam_admin_client


@pytest.mark.db
def test_hospital_role_policy_requires_mfa_and_changes_effective_binding(iam_fixture, iam_admin_client):
    f = iam_fixture
    for resource in ("roles", "test_resource"):
        permission, _ = Permission.objects.get_or_create(module_code="FR-IAM", resource_code=resource, action=PermissionAction.CONFIGURE)
        RolePermission.objects.get_or_create(role=f["role_iam_admin"], permission=permission, scope_type=ScopeType.HOSPITAL)
    path = "/api/v1/auth/role-policy/"
    body = {"role": str(f["role_rec"].id), "permission": str(permission.id), "scope": ScopeType.HOSPITAL,
            "enabled": True, "reason": "Synthetic test"}
    assert iam_admin_client.put(path, body, format="json").status_code == 403
    UserSession.objects.filter(user=f["admin_user"]).update(auth_strength="mfa")
    assert iam_admin_client.put(path, body, format="json").status_code == 200
    grant = f["grant_rec"]
    assert has_scoped_permission(f["rec_user"], grant, module_code="FR-IAM", resource_code="test_resource", action=PermissionAction.CONFIGURE)
    assert iam_admin_client.put(path, {**body, "enabled": False}, format="json").status_code == 200
    assert not has_scoped_permission(f["rec_user"], grant, module_code="FR-IAM", resource_code="test_resource", action=PermissionAction.CONFIGURE)
    assert iam_admin_client.put(path, {**body, "role": str(f["role_iam_admin"].id)}, format="json").status_code == 403
