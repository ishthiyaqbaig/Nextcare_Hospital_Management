from types import SimpleNamespace

import pytest
from rest_framework.exceptions import ValidationError

from apps.administration.models import Department, DepartmentSpecialization, ServiceCatalog, Specialization
from apps.administration.services import update_department, update_specialization
from apps.iam.test_security_integration import iam_fixture


@pytest.mark.db
def test_active_catalog_prevents_department_deactivation(iam_fixture):
    dept = Department.objects.create(hospital=iam_fixture["dept_opd"].hospital, code="SYNTH-EMPTY", name="Synthetic department")
    request = SimpleNamespace(user=iam_fixture["admin_user"], active_grant=iam_fixture["grant_admin"], META={})
    service = ServiceCatalog.objects.create(service_code="SYNTH-MASTER", name="Synthetic service")
    service.departments.add(dept)
    with pytest.raises(ValidationError):
        update_department(request=request, dept=dept, validated_data={"is_active": False})
    dept.refresh_from_db()
    assert dept.is_active
    service.is_active = False
    service.save(update_fields=["is_active"])
    assert not update_department(request=request, dept=dept, validated_data={"is_active": False}).is_active


@pytest.mark.db
def test_linked_specialization_cannot_be_deactivated(iam_fixture):
    request = SimpleNamespace(user=iam_fixture["admin_user"], active_grant=iam_fixture["grant_admin"], META={})
    spec = Specialization.objects.create(code="SYNTH-MASTER", name="Synthetic specialization")
    link = DepartmentSpecialization.objects.create(department=iam_fixture["dept_opd"], specialization=spec)
    with pytest.raises(ValidationError):
        update_specialization(request=request, specialization_id=spec.id, validated_data={"is_active": False})
    link.delete()
    assert not update_specialization(request=request, specialization_id=spec.id, validated_data={"is_active": False}).is_active
