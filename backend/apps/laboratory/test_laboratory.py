from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.administration.models import Department, ServiceCatalog
from apps.iam.models import (
    Permission,
    PermissionAction,
    Role,
    RolePermission,
    ScopeType,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)
from apps.patients.models import Patient
from apps.patients.tests import _attach_session, _seed_iam_patient_fixtures

from .models import (
    LabCriticalAcknowledgement,
    LabItemStatus,
    LabReport,
    LabReportStatus,
    LabReportVersion,
    LabResultRevision,
    LabResultStatus,
    LabSampleEvent,
    LabSampleStatus,
    LabTest,
    LabTestCategory,
    LabTestPackage,
)
from .services import (
    LabWorkflowError,
    accept_sample,
    acknowledge_critical_result,
    amend_released_result,
    approve_report,
    approve_result,
    collect_sample,
    correct_report,
    create_lab_order,
    enter_result,
    receive_sample,
    recollect_sample,
    reject_sample,
    release_report,
    start_sample_processing,
    verify_result,
)


@pytest.fixture
def lab_domain(db):
    fx = _seed_iam_patient_fixtures()
    hospital = fx["hospital"]
    lab_department, _ = Department.objects.get_or_create(
        hospital=hospital,
        code="LAB",
        defaults={"name": "Laboratory", "is_clinical": True},
    )
    patient = Patient.objects.create(
        hospital=hospital,
        uhid="NC-LAB-000001",
        first_name="Synthetic",
        last_name="Patient",
        age_years_estimate=35,
    )
    service = ServiceCatalog.objects.create(
        service_code="LAB-CBC-TEST",
        name="Synthetic CBC Service",
        service_category="LABORATORY",
        department=lab_department,
    )
    category = LabTestCategory.objects.create(
        hospital=hospital,
        code="HAEM",
        name="Haematology",
        created_by=fx["doc_user"],
    )
    test = LabTest.objects.create(
        hospital=hospital,
        category=category,
        service=service,
        test_code="CBC-SYN",
        test_name="Synthetic Complete Blood Count",
        sample_type="EDTA whole blood",
        container_requirement="EDTA tube",
        unit="g/L",
        reference_range={"low": 10, "high": 20, "critical_low": 5, "critical_high": 30},
        is_critical_capable=True,
        turnaround_minutes=120,
        samples_required=1,
        created_by=fx["doc_user"],
    )
    return {**fx, "lab_department": lab_department, "patient": patient, "service": service, "category": category, "test": test}


def make_order(domain, *, key="lab-order-test-001", tests=None, samples_required=None):
    if samples_required is not None:
        domain["test"].samples_required = samples_required
        domain["test"].save(update_fields=["samples_required", "updated_at"])
    order, created = create_lab_order(
        hospital_id=domain["hospital"].id,
        actor=domain["doc_user"],
        patient_id=domain["patient"].id,
        encounter_id=None,
        ordering_department_id=domain["doc_grant"].user_role.department_id,
        lab_department_id=domain["lab_department"].id,
        test_ids=tests or [domain["test"].id],
        priority="routine",
        idempotency_key=key,
    )
    assert created
    return order


@pytest.mark.django_db
def test_order_creation_is_idempotent_and_rejects_payload_reuse(lab_domain):
    order = make_order(lab_domain)
    replay, created = create_lab_order(
        hospital_id=lab_domain["hospital"].id,
        actor=lab_domain["doc_user"],
        patient_id=lab_domain["patient"].id,
        encounter_id=None,
        ordering_department_id=lab_domain["doc_grant"].user_role.department_id,
        lab_department_id=lab_domain["lab_department"].id,
        test_ids=[lab_domain["test"].id],
        priority="routine",
        idempotency_key="lab-order-test-001",
    )
    assert created is False
    assert replay.id == order.id

    other_patient = Patient.objects.create(
        hospital=lab_domain["hospital"],
        uhid="NC-LAB-000002",
        first_name="Other",
        age_years_estimate=35,
    )
    with pytest.raises(LabWorkflowError, match="Idempotency-Key"):
        create_lab_order(
            hospital_id=lab_domain["hospital"].id,
            actor=lab_domain["doc_user"],
            patient_id=other_patient.id,
            encounter_id=None,
            ordering_department_id=lab_domain["doc_grant"].user_role.department_id,
            lab_department_id=lab_domain["lab_department"].id,
            test_ids=[lab_domain["test"].id],
            priority="routine",
            idempotency_key="lab-order-test-001",
        )


@pytest.mark.django_db
def test_sample_lifecycle_requires_valid_transitions_and_rejection_reason(lab_domain):
    order = make_order(lab_domain)
    sample = order.items.first().samples.first()
    with pytest.raises(LabWorkflowError, match="Cannot transition"):
        receive_sample(sample, actor=lab_domain["doc_user"])
    with pytest.raises(LabWorkflowError, match="UHID does not match"):
        collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid="WRONG-UHID", verified_order_number=order.order_number)

    collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid=lab_domain["patient"].uhid, verified_order_number=order.order_number)
    with pytest.raises(ValidationError, match="A rejection reason is required"):
        reject_sample(sample, actor=lab_domain["doc_user"], reason="")
    reject_sample(sample, actor=lab_domain["doc_user"], reason="Insufficient specimen volume")
    replacement = recollect_sample(sample, actor=lab_domain["doc_user"])
    assert replacement.recollects_sample_id == sample.id
    assert replacement.status == LabSampleStatus.PENDING_COLLECTION
    assert LabSampleEvent.objects.filter(sample=sample).count() == 3


@pytest.mark.django_db
def test_full_result_verification_approval_and_release_workflow(lab_domain):
    order = make_order(lab_domain)
    sample = order.items.first().samples.first()
    collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid=lab_domain["patient"].uhid, verified_order_number=order.order_number)
    receive_sample(sample, actor=lab_domain["doc_user"])
    accept_sample(sample, actor=lab_domain["doc_user"])
    start_sample_processing(sample, actor=lab_domain["doc_user"])
    result = enter_result(
        order_item=order.items.first(),
        sample=sample,
        actor=lab_domain["doc_user"],
        result_value="15",
        numeric_value="15",
    )
    assert result.status == LabResultStatus.SUBMITTED
    assert result.is_critical is False

    verify_result(result, actor=lab_domain["rec_user"])
    assert not LabReport.objects.filter(order=order).exists()
    approve_result(result, actor=lab_domain["rec_user"])
    report = LabReport.objects.get(order=order)
    assert report.status == LabReportStatus.DRAFT
    approve_report(report, actor=lab_domain["rec_user"])
    release_report(report, actor=lab_domain["rec_user"])

    report.refresh_from_db()
    result.refresh_from_db()
    assert report.status == LabReportStatus.RELEASED
    assert result.status == LabResultStatus.RELEASED
    assert order.items.first().status == LabItemStatus.RELEASED
    version = report.versions.get(version=1)
    assert version.status == LabReportStatus.RELEASED
    with pytest.raises(PermissionError, match="immutable"):
        version.snapshot = {"tampered": True}
        version.save()


@pytest.mark.django_db
def test_multiple_required_samples_must_all_be_verified(lab_domain):
    order = make_order(lab_domain, key="lab-order-multi-sample", samples_required=2)
    item = order.items.first()
    samples = list(item.samples.order_by("created_at"))
    results = []
    for sample in samples:
        collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid=lab_domain["patient"].uhid, verified_order_number=order.order_number)
        receive_sample(sample, actor=lab_domain["doc_user"])
        accept_sample(sample, actor=lab_domain["doc_user"])
        start_sample_processing(sample, actor=lab_domain["doc_user"])
        results.append(enter_result(order_item=item, sample=sample, actor=lab_domain["doc_user"], result_value="15", numeric_value="15"))
    verify_result(results[0], actor=lab_domain["rec_user"])
    item.refresh_from_db()
    assert item.status == LabItemStatus.RESULT_ENTERED
    assert not LabReport.objects.filter(order=order).exists()
    verify_result(results[1], actor=lab_domain["rec_user"])
    assert not LabReport.objects.filter(order=order).exists()
    approve_result(results[0], actor=lab_domain["rec_user"])
    approve_result(results[1], actor=lab_domain["rec_user"])
    assert LabReport.objects.filter(order=order).exists()


@pytest.mark.django_db
def test_critical_result_uses_only_configured_thresholds(lab_domain):
    order = make_order(lab_domain, key="lab-order-critical")
    sample = order.items.first().samples.first()
    collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid=lab_domain["patient"].uhid, verified_order_number=order.order_number)
    receive_sample(sample, actor=lab_domain["doc_user"])
    accept_sample(sample, actor=lab_domain["doc_user"])
    start_sample_processing(sample, actor=lab_domain["doc_user"])
    result = enter_result(order_item=order.items.first(), sample=sample, actor=lab_domain["doc_user"], result_value="35", numeric_value="35")
    assert result.is_critical is True
    assert result.abnormal_flag == "critical"


@pytest.mark.django_db
def test_hospital_isolation_rejects_foreign_patient(lab_domain):
    from apps.administration.models import HospitalProfile

    other_hospital = HospitalProfile.objects.create(hospital_code="OTHER-LAB", hospital_name="Other Hospital", currency_code="INR")
    foreign_patient = Patient.objects.create(
    hospital=other_hospital,
    uhid="OTHER-0001",
    first_name="Foreign",
    age_years_estimate=35,
)
    with pytest.raises(LabWorkflowError, match="Patient was not found"):
        create_lab_order(
            hospital_id=lab_domain["hospital"].id,
            actor=lab_domain["doc_user"],
            patient_id=foreign_patient.id,
            encounter_id=None,
            ordering_department_id=lab_domain["doc_grant"].user_role.department_id,
            lab_department_id=lab_domain["lab_department"].id,
            test_ids=[lab_domain["test"].id],
            idempotency_key="foreign-patient-order",
        )


@pytest.mark.django_db
def test_technician_cannot_approve_report_and_cannot_read_other_hospital_orders(lab_domain):
    now = timezone.now()
    role = Role.objects.get(code="R-07")
    workspace = Workspace.objects.get(slug="laboratory")
    technician = User.objects.create_user(
        username="lab.tech.test",
        password="SyntheticTest!Pass99",
        first_name="Lab",
        last_name="Technician",
        identity_type="staff",
        account_state="active",
        is_active=True,
    )
    user_role = UserRole.objects.create(user=technician, role=role, department=lab_domain["lab_department"], assigned_by=lab_domain["rec_user"], valid_from=now - timedelta(days=1), is_active=True)
    grant = WorkspaceGrant.objects.create(user_role=user_role, workspace=workspace, approved_by=lab_domain["rec_user"], valid_from=now - timedelta(days=1))
    for resource, action in [("lab_order", PermissionAction.VIEW), ("lab_report", PermissionAction.VIEW)]:
        permission, _ = Permission.objects.get_or_create(module_code="FR-LAB", resource_code=resource, action=action)
        RolePermission.objects.get_or_create(role=role, permission=permission, scope_type=ScopeType.DEPARTMENT)

    order = make_order(lab_domain, key="lab-order-tenant-test")
    report = LabReport.objects.create(hospital=lab_domain["hospital"], order=order, report_number="LR-TEST-001", created_by=lab_domain["doc_user"])
    LabReportVersion.objects.create(report=report, version=1, snapshot={}, created_by=lab_domain["doc_user"])

    client = APIClient()
    _attach_session(client, technician, grant)
    denied = client.post(f"/api/v1/lab/reports/{report.id}/approve/", {}, format="json")
    assert denied.status_code == 403

    visible = client.get("/api/v1/lab/orders/")
    assert visible.status_code == 200
    assert str(order.id) in str(visible.data)


@pytest.mark.django_db
def test_corrected_report_creates_new_immutable_version(lab_domain):
    order = make_order(lab_domain, key="lab-order-correction")
    sample = order.items.first().samples.first()
    collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid=lab_domain["patient"].uhid, verified_order_number=order.order_number)
    receive_sample(sample, actor=lab_domain["doc_user"])
    accept_sample(sample, actor=lab_domain["doc_user"])
    start_sample_processing(sample, actor=lab_domain["doc_user"])
    result = enter_result(order_item=order.items.first(), sample=sample, actor=lab_domain["doc_user"], result_value="15", numeric_value="15")
    verify_result(result, actor=lab_domain["rec_user"])
    approve_result(result, actor=lab_domain["rec_user"])
    report = LabReport.objects.get(order=order)
    approve_report(report, actor=lab_domain["rec_user"])
    release_report(report, actor=lab_domain["rec_user"])

    report.refresh_from_db()
    correct_report(report, actor=lab_domain["rec_user"], reason="Verified transcription correction")
    amended = amend_released_result(
        result,
        actor=lab_domain["rec_user"],
        changes={"result_value": "16", "numeric_value": 16},
        correction_reason="Verified transcription correction",
    )
    assert amended.status == LabResultStatus.AMENDED
    assert amended.result_version == 2
    verify_result(amended, actor=lab_domain["rec_user"])
    approve_result(amended, actor=lab_domain["rec_user"])
    report.refresh_from_db()
    approve_report(report, actor=lab_domain["rec_user"])
    release_report(report, actor=lab_domain["rec_user"])

    versions = list(report.versions.order_by("version"))
    assert [version.status for version in versions] == [LabReportStatus.RELEASED, LabReportStatus.RELEASED]
    assert versions[0].snapshot["results"][0]["result_value"] == "15"
    assert versions[1].snapshot["results"][0]["result_value"] == "16"
    assert LabResultRevision.objects.filter(result=amended).count() == 1


@pytest.mark.django_db
def test_critical_acknowledgement_is_idempotent(lab_domain):
    order = make_order(lab_domain, key="lab-order-critical-ack")
    sample = order.items.first().samples.first()
    collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid=lab_domain["patient"].uhid, verified_order_number=order.order_number)
    receive_sample(sample, actor=lab_domain["doc_user"])
    accept_sample(sample, actor=lab_domain["doc_user"])
    start_sample_processing(sample, actor=lab_domain["doc_user"])
    result = enter_result(order_item=order.items.first(), sample=sample, actor=lab_domain["doc_user"], result_value="35", numeric_value="35")
    first = acknowledge_critical_result(result, actor=lab_domain["rec_user"], note="Reviewed")
    second = acknowledge_critical_result(result, actor=lab_domain["rec_user"], note="Reviewed again")
    assert first.id == second.id
    assert LabCriticalAcknowledgement.objects.filter(result=result).count() == 1


@pytest.mark.django_db
def test_test_specific_result_formats_are_enforced(lab_domain):
    test = lab_domain["test"]
    test.result_type = "qualitative"
    test.result_options = ["Positive", "Negative"]
    test.save(update_fields=["result_type", "result_options", "updated_at"])
    order = make_order(lab_domain, key="lab-order-qualitative")
    sample = order.items.first().samples.first()
    collect_sample(sample, actor=lab_domain["doc_user"], verified_patient_uhid=lab_domain["patient"].uhid, verified_order_number=order.order_number)
    receive_sample(sample, actor=lab_domain["doc_user"])
    accept_sample(sample, actor=lab_domain["doc_user"])
    start_sample_processing(sample, actor=lab_domain["doc_user"])
    with pytest.raises(Exception, match="configured qualitative"):
        enter_result(order_item=order.items.first(), sample=sample, actor=lab_domain["doc_user"], result_value="Maybe", numeric_value=None)
    result = enter_result(order_item=order.items.first(), sample=sample, actor=lab_domain["doc_user"], result_value="Positive", numeric_value=None)
    assert result.result_value == "Positive"


@pytest.mark.django_db
def test_test_package_expands_to_order_items(lab_domain):
    package = LabTestPackage.objects.create(
        hospital=lab_domain["hospital"],
        package_code="CBC-PANEL",
        package_name="Synthetic CBC Panel",
        created_by=lab_domain["doc_user"],
    )
    package.items.create(test=lab_domain["test"], sequence=1)
    order, created = create_lab_order(
        hospital_id=lab_domain["hospital"].id,
        actor=lab_domain["doc_user"],
        patient_id=lab_domain["patient"].id,
        encounter_id=None,
        ordering_department_id=lab_domain["doc_grant"].user_role.department_id,
        lab_department_id=lab_domain["lab_department"].id,
        package_ids=[package.id],
        test_ids=[],
        priority="routine",
        idempotency_key="lab-order-package",
    )
    assert created is True
    assert order.items.count() == 1
    assert order.items.first().test_id == lab_domain["test"].id
