
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import Department, HospitalProfile, ServiceCatalog
from apps.common.models import BaseUUIDModel
from apps.opd.models import Encounter
from apps.patients.models import Patient


class LabOrderPriority(models.TextChoices):
    ROUTINE = "routine", "Routine"
    URGENT = "urgent", "Urgent"
    STAT = "stat", "STAT"


class LabOrderStatus(models.TextChoices):
    ORDERED = "ordered", "Ordered"
    COLLECTED = "collected", "Collected"
    PROCESSING = "processing", "Processing"
    RESULT_ENTERED = "result_entered", "Result Entered"
    VERIFIED = "verified", "Verified"
    APPROVED = "approved", "Approved"
    RELEASED = "released", "Released"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class LabItemStatus(models.TextChoices):
    ORDERED = "ordered", "Ordered"
    COLLECTED = "collected", "Collected"
    PROCESSING = "processing", "Processing"
    RESULT_ENTERED = "result_entered", "Result Entered"
    VERIFIED = "verified", "Verified"
    APPROVED = "approved", "Approved"
    RELEASED = "released", "Released"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class LabSampleStatus(models.TextChoices):
    PENDING_COLLECTION = "pending_collection", "Pending Collection"
    COLLECTED = "collected", "Collected"
    RECEIVED = "received", "Received"
    ACCEPTED = "accepted", "Accepted"
    REJECTED = "rejected", "Rejected"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"


class LabResultStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    VERIFIED = "verified", "Verified"
    APPROVED = "approved", "Approved"
    RELEASED = "released", "Released"
    AMENDED = "amended", "Amended"


class LabAbnormalFlag(models.TextChoices):
    NORMAL = "normal", "Normal"
    LOW = "low", "Low"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class LabReportStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    APPROVED = "approved", "Approved"
    RELEASED = "released", "Released"
    CORRECTED = "corrected", "Corrected"


class LabTestCategory(BaseUUIDModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="lab_test_categories")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_lab_categories")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="updated_lab_categories")

    class Meta:
        db_table = "lab_test_categories"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["hospital", "code"], name="uq_lab_category_hospital_code")]


class LabTestResultType(models.TextChoices):
    NUMERIC = "numeric", "Numeric"
    TEXT = "text", "Text"
    QUALITATIVE = "qualitative", "Qualitative"


class LabTest(BaseUUIDModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="lab_tests")
    category = models.ForeignKey(LabTestCategory, on_delete=models.PROTECT, related_name="tests")
    service = models.ForeignKey(ServiceCatalog, on_delete=models.PROTECT, related_name="lab_tests")
    test_code = models.CharField(max_length=60)
    test_name = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    sample_type = models.CharField(max_length=80)
    container_requirement = models.CharField(max_length=120, blank=True, default="")
    preparation_instructions = models.TextField(blank=True, default="")
    processing_instructions = models.TextField(blank=True, default="")
    unit = models.CharField(max_length=40, blank=True, default="")
    result_type = models.CharField(max_length=20, choices=LabTestResultType.choices, default=LabTestResultType.NUMERIC)
    result_options = models.JSONField(default=list, blank=True)
    reference_range = models.JSONField(default=dict, blank=True)
    is_critical_capable = models.BooleanField(default=False)
    turnaround_minutes = models.PositiveIntegerField(null=True, blank=True)
    samples_required = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_lab_tests")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="updated_lab_tests")

    class Meta:
        db_table = "lab_tests"
        ordering = ["test_code"]
        constraints = [
            models.UniqueConstraint(fields=["hospital", "test_code"], name="uq_lab_test_hospital_code"),
            models.CheckConstraint(condition=Q(turnaround_minutes__isnull=True) | Q(turnaround_minutes__gt=0), name="ck_lab_test_tat_positive"),
            models.CheckConstraint(condition=Q(samples_required__gte=1), name="ck_lab_test_samples_positive"),
        ]
        indexes = [models.Index(fields=["hospital", "is_active", "category"], name="idx_lab_test_active_cat")]

    def clean(self):
        super().clean()
        if self.category_id and self.hospital_id and self.category.hospital_id != self.hospital_id:
            raise ValidationError({"category": "Category must belong to the same hospital."})
        if (
            self.service_id
            and self.hospital_id
            and self.service.department_id
            and self.service.department.hospital_id != self.hospital_id
        ):
            raise ValidationError({"service": "Billing service must belong to the same hospital."})
        if not isinstance(self.reference_range, dict):
            raise ValidationError({"reference_range": "Reference range configuration must be an object."})


class LabTestPackage(BaseUUIDModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="lab_test_packages")
    package_code = models.CharField(max_length=60)
    package_name = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_lab_packages")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="updated_lab_packages")

    class Meta:
        db_table = "lab_test_packages"
        ordering = ["package_code"]
        constraints = [models.UniqueConstraint(fields=["hospital", "package_code"], name="uq_lab_package_hospital_code")]


class LabTestPackageItem(BaseUUIDModel):
    package = models.ForeignKey(LabTestPackage, on_delete=models.PROTECT, related_name="items")
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name="package_items")
    sequence = models.PositiveSmallIntegerField(default=1)

    class Meta:
        db_table = "lab_test_package_items"
        ordering = ["sequence", "id"]
        constraints = [
            models.UniqueConstraint(fields=["package", "test"], name="uq_lab_package_test"),
            models.UniqueConstraint(fields=["package", "sequence"], name="uq_lab_package_sequence"),
        ]


class LabOrder(BaseUUIDModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="lab_orders")
    order_number = models.CharField(max_length=40)
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="lab_orders")
    encounter = models.ForeignKey(Encounter, on_delete=models.PROTECT, null=True, blank=True, related_name="lab_orders")
    ordered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="placed_lab_orders")
    ordering_department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="ordered_lab_orders")
    lab_department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="received_lab_orders")
    priority = models.CharField(max_length=20, choices=LabOrderPriority.choices, default=LabOrderPriority.ROUTINE)
    status = models.CharField(max_length=24, choices=LabOrderStatus.choices, default=LabOrderStatus.ORDERED)
    ordered_at = models.DateTimeField(default=timezone.now)
    clinical_notes = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(max_length=120)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_lab_orders")
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="cancelled_lab_orders")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "lab_orders"
        ordering = ["-ordered_at", "order_number"]
        constraints = [
            models.UniqueConstraint(fields=["hospital", "order_number"], name="uq_lab_order_hospital_number"),
            models.UniqueConstraint(fields=["hospital", "idempotency_key"], name="uq_lab_order_hospital_idempotency"),
            models.CheckConstraint(condition=(Q(status="cancelled", cancelled_at__isnull=False) & ~Q(cancellation_reason="")) | (~Q(status="cancelled") & Q(cancelled_at__isnull=True)), name="ck_lab_order_cancel_metadata"),
        ]
        indexes = [
            models.Index(fields=["hospital", "lab_department", "status", "ordered_at"], name="idx_lab_order_worklist"),
            models.Index(fields=["patient", "ordered_at"], name="idx_lab_order_patient_date"),
            models.Index(fields=["ordering_department", "ordered_at"], name="idx_lab_order_source_dept"),
        ]

    def clean(self):
        super().clean()
        if self.patient_id and self.hospital_id and self.patient.hospital_id != self.hospital_id:
            raise ValidationError({"patient": "Patient must belong to the order hospital."})
        if self.encounter_id and self.patient_id:
            if self.encounter.patient_id != self.patient_id:
                raise ValidationError({"encounter": "Encounter must belong to the selected patient."})
            if self.encounter.department.hospital_id != self.hospital_id:
                raise ValidationError({"encounter": "Encounter must belong to the order hospital."})
            if self.encounter.department_id != self.ordering_department_id:
                raise ValidationError({"encounter": "Encounter department must match the ordering department."})
        for field in ("ordering_department", "lab_department"):
            dept = getattr(self, field, None)
            if dept and self.hospital_id and dept.hospital_id != self.hospital_id:
                raise ValidationError({field: "Department must belong to the order hospital."})


class LabOrderItem(BaseUUIDModel):
    order = models.ForeignKey(LabOrder, on_delete=models.PROTECT, related_name="items")
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name="order_items")
    sequence = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=24, choices=LabItemStatus.choices, default=LabItemStatus.ORDERED)
    assigned_technician = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="assigned_lab_order_items")
    processing_started_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="started_lab_processing_items")
    processing_started_at = models.DateTimeField(null=True, blank=True)
    test_code_snapshot = models.CharField(max_length=60)
    test_name_snapshot = models.CharField(max_length=180)
    sample_type_snapshot = models.CharField(max_length=80)
    container_snapshot = models.CharField(max_length=120, blank=True, default="")
    unit_snapshot = models.CharField(max_length=40, blank=True, default="")
    service_code_snapshot = models.CharField(max_length=60)
    turnaround_minutes_snapshot = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "lab_order_items"
        ordering = ["sequence", "created_at"]
        constraints = [models.UniqueConstraint(fields=["order", "sequence"], name="uq_lab_order_item_sequence")]


class LabSample(BaseUUIDModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="lab_samples")
    order_item = models.ForeignKey(LabOrderItem, on_delete=models.PROTECT, related_name="samples")
    sample_number = models.CharField(max_length=40, unique=True)
    barcode = models.CharField(max_length=64, unique=True)
    specimen_type = models.CharField(max_length=80)
    container_requirement = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(max_length=24, choices=LabSampleStatus.choices, default=LabSampleStatus.PENDING_COLLECTION)
    collected_at = models.DateTimeField(null=True, blank=True)
    collected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="collected_lab_samples")
    received_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="received_lab_samples")
    accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="accepted_lab_samples")
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="rejected_lab_samples")
    rejection_reason = models.TextField(blank=True, default="")
    collection_notes = models.TextField(blank=True, default="")
    recollects_sample = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="recollections")

    class Meta:
        db_table = "lab_samples"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["hospital", "status", "created_at"], name="idx_lab_sample_worklist")]
        constraints = [models.CheckConstraint(condition=~Q(status="rejected") | ~Q(rejection_reason=""), name="ck_lab_sample_reject_reason")]


class LabSampleEvent(BaseUUIDModel):
    sample = models.ForeignKey(LabSample, on_delete=models.PROTECT, related_name="events")
    from_status = models.CharField(max_length=24, blank=True, default="")
    to_status = models.CharField(max_length=24, choices=LabSampleStatus.choices)
    event_type = models.CharField(max_length=40)
    reason = models.TextField(blank=True, default="")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    occurred_at = models.DateTimeField(default=timezone.now)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "lab_sample_events"
        ordering = ["occurred_at", "id"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Laboratory sample events are append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Laboratory sample events are append-only.")


class LabResult(BaseUUIDModel):
    order_item = models.ForeignKey(LabOrderItem, on_delete=models.PROTECT, related_name="results")
    sample = models.ForeignKey(LabSample, on_delete=models.PROTECT, related_name="results")
    result_value = models.CharField(max_length=240)
    numeric_value = models.DecimalField(max_digits=16, decimal_places=5, null=True, blank=True)
    unit = models.CharField(max_length=40, blank=True, default="")
    reference_range_snapshot = models.JSONField(default=dict, blank=True)
    abnormal_flag = models.CharField(max_length=20, choices=LabAbnormalFlag.choices, blank=True, default="")
    is_critical = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=LabResultStatus.choices, default=LabResultStatus.DRAFT)
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="entered_lab_results")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="updated_lab_results")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="verified_lab_results")
    verified_at = models.DateTimeField(null=True, blank=True)
    entered_at = models.DateTimeField(default=timezone.now)
    processing_notes = models.TextField(blank=True, default="")
    result_version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "lab_results"
        ordering = ["-entered_at"]
        constraints = [
            models.UniqueConstraint(fields=["order_item", "sample"], name="uq_lab_result_item_sample"),
            models.CheckConstraint(condition=Q(result_version__gte=1), name="ck_lab_result_version_positive"),
            models.CheckConstraint(condition=Q(is_critical=False) | Q(abnormal_flag="critical"), name="ck_lab_result_critical_flag"),
        ]
        indexes = [models.Index(fields=["status", "entered_at"], name="idx_lab_result_verify_queue")]

    def clean(self):
        super().clean()
        if self.sample_id and self.order_item_id and self.sample.order_item_id != self.order_item_id:
            raise ValidationError({"sample": "Sample must belong to the selected order item."})

    def save(self, *args, **kwargs):
        if not self._state.adding:
            previous = type(self).objects.filter(pk=self.pk).values("status", "result_version").first()
            if previous:
                prior_status = previous["status"]
                allowed = {
                    LabResultStatus.VERIFIED: {
                        LabResultStatus.APPROVED,
                        LabResultStatus.RELEASED,
                    },
                    LabResultStatus.RELEASED: {LabResultStatus.AMENDED},
                    LabResultStatus.AMENDED: {LabResultStatus.VERIFIED, LabResultStatus.DRAFT},
                    LabResultStatus.APPROVED: {LabResultStatus.RELEASED},
                }
                if prior_status in allowed and self.status not in allowed[prior_status]:
                    raise PermissionError("Released or verified laboratory results require a controlled amendment workflow.")
                if prior_status == LabResultStatus.RELEASED and self.result_version <= previous["result_version"]:
                    raise PermissionError("A released result amendment must increment the result version.")
        super().save(*args, **kwargs)


class LabResultRevision(BaseUUIDModel):
    result = models.ForeignKey(LabResult, on_delete=models.PROTECT, related_name="revisions")
    revision_number = models.PositiveIntegerField()
    snapshot = models.JSONField()
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "lab_result_revisions"
        constraints = [models.UniqueConstraint(fields=["result", "revision_number"], name="uq_lab_result_revision")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Laboratory result revisions are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Laboratory result revisions are immutable.")


class LabResultApproval(BaseUUIDModel):
    class Decision(models.TextChoices):
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    result = models.ForeignKey(LabResult, on_delete=models.PROTECT, related_name="approvals")
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    decision = models.CharField(max_length=20, choices=Decision.choices)
    decision_reason = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "lab_result_approvals"
        ordering = ["decided_at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Laboratory result approval records are append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Laboratory result approval records are append-only.")


class LabReport(BaseUUIDModel):
    hospital = models.ForeignKey(HospitalProfile, on_delete=models.PROTECT, related_name="lab_reports")
    order = models.OneToOneField(LabOrder, on_delete=models.PROTECT, related_name="report")
    report_number = models.CharField(max_length=40, unique=True)
    status = models.CharField(max_length=20, choices=LabReportStatus.choices, default=LabReportStatus.DRAFT)
    current_version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_lab_reports")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="approved_lab_reports")
    approved_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="released_lab_reports")
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "lab_reports"
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(current_version__gte=1), name="ck_lab_report_version_positive")]


class LabReportVersion(BaseUUIDModel):
    report = models.ForeignKey(LabReport, on_delete=models.PROTECT, related_name="versions")
    version = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=LabReportStatus.choices, default=LabReportStatus.DRAFT)
    snapshot = models.JSONField(default=dict)
    correction_reason = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_lab_report_versions")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="approved_lab_report_versions")
    approved_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="released_lab_report_versions")
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "lab_report_versions"
        ordering = ["version"]
        constraints = [models.UniqueConstraint(fields=["report", "version"], name="uq_lab_report_version")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            existing = type(self).objects.filter(pk=self.pk).values("released_at").first()
            if existing and existing["released_at"] is not None:
                raise PermissionError("Released laboratory report versions are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Laboratory report versions cannot be deleted.")


class LabReportApproval(BaseUUIDModel):
    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    report_version = models.ForeignKey(LabReportVersion, on_delete=models.PROTECT, related_name="approvals")
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    decision = models.CharField(max_length=20, choices=Decision.choices)
    reason = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "lab_report_approvals"
        ordering = ["decided_at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Laboratory report approval records are append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Laboratory report approval records are append-only.")


class LabCriticalAcknowledgement(BaseUUIDModel):
    result = models.ForeignKey(LabResult, on_delete=models.PROTECT, related_name="critical_acknowledgements")
    acknowledged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    acknowledged_at = models.DateTimeField(default=timezone.now)
    note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "lab_critical_acknowledgements"
        constraints = [models.UniqueConstraint(fields=["result", "acknowledged_by"], name="uq_lab_critical_ack_actor")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Critical-result acknowledgements are append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Critical-result acknowledgements are append-only.")
