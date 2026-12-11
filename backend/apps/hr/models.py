import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.administration.models import Department
from apps.common.models import BaseUUIDModel, DecoupledAuditableModel


class Gender(models.TextChoices):
    FEMALE = "female", "Female"
    MALE = "male", "Male"
    OTHER = "other", "Other"
    PREFER_NOT_TO_SAY = "prefer_not_to_say", "Prefer Not to Say"


class DesignationCategory(models.TextChoices):
    MEDICAL = "medical", "Medical"
    NURSING = "nursing", "Nursing"
    ALLIED_HEALTH = "allied_health", "Allied Health"
    ADMINISTRATIVE = "administrative", "Administrative"
    SUPPORT = "support", "Support Services"
    MANAGEMENT = "management", "Management"


class EmploymentStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    PROBATION = "probation", "Probation"
    ON_LEAVE = "on_leave", "On Leave"
    SUSPENDED = "suspended", "Suspended"
    NOTICE_PERIOD = "notice_period", "Notice Period"
    RESIGNED = "resigned", "Resigned"
    TERMINATED = "terminated", "Terminated"
    RETIRED = "retired", "Retired"
    INACTIVE = "inactive", "Inactive"


class DocumentClassification(models.TextChoices):
    IDENTITY = "identity", "Identity Proof"
    QUALIFICATION = "qualification", "Educational / Qualification Certificate"
    REGISTRATION_LICENSE = "registration_license", "Professional Registration / License"
    OFFER_LETTER = "offer_letter", "Offer Letter"
    APPOINTMENT_LETTER = "appointment_letter", "Appointment Letter"
    CONTRACT = "contract", "Employment Contract"
    EXPERIENCE_LETTER = "experience_letter", "Experience / Relieving Letter"
    BACKGROUND_CHECK = "background_check", "Background Verification"
    MEDICAL_FITNESS = "medical_fitness", "Medical Fitness Certificate"
    OTHER = "other", "Other"


class RecruitmentStatus(models.TextChoices):
    APPLIED = "applied", "Applied"
    SCREENING = "screening", "Screening"
    INTERVIEW = "interview", "Interview"
    OFFERED = "offered", "Offered"
    ACCEPTED = "accepted", "Accepted"
    REJECTED = "rejected", "Rejected"
    WITHDRAWN = "withdrawn", "Withdrawn"
    HIRED = "hired", "Hired"


class OnboardingStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class QualificationType(models.TextChoices):
    EDUCATIONAL = "educational", "Educational"
    PROFESSIONAL = "professional", "Professional"
    FELLOWSHIP = "fellowship", "Fellowship"
    CERTIFICATION = "certification", "Certification"


class VerificationStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    VERIFIED = "verified", "Verified"
    REJECTED = "rejected", "Rejected"
    EXPIRED = "expired", "Expired"


class LifecycleEventType(models.TextChoices):
    JOINED = "joined", "Joined"
    STATUS_CHANGE = "status_change", "Employment Status Change"
    DEPARTMENT_TRANSFER = "department_transfer", "Department Transfer"
    DESIGNATION_CHANGE = "designation_change", "Designation Change"
    EMPLOYMENT_TYPE_CHANGE = "employment_type_change", "Employment Type Change"
    RESIGNATION = "resignation", "Resignation"
    TERMINATION = "termination", "Termination"
    RETIREMENT = "retirement", "Retirement"
    DEACTIVATION = "deactivation", "Deactivation"
    REACTIVATION = "reactivation", "Reactivation"
    PROFILE_UPDATE = "profile_update", "Profile Update"


class LeaveType(models.TextChoices):
    CASUAL = "casual", "Casual Leave"
    SICK = "sick", "Sick Leave"
    EARNED = "earned", "Earned / Privilege Leave"
    MATERNITY = "maternity", "Maternity Leave"
    PATERNITY = "paternity", "Paternity Leave"
    COMPENSATORY = "compensatory", "Compensatory Off"
    STUDY = "study", "Study Leave"
    UNPAID = "unpaid", "Loss of Pay / Unpaid"
    OTHER = "other", "Other"


class LeaveRecordStatus(models.TextChoices):
    RECORDED = "recorded", "Recorded"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"
    COMPLETED = "completed", "Completed"


class TrainingStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
    EXPIRED = "expired", "Expired"


class PerformanceReviewStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    ACKNOWLEDGED = "acknowledged", "Acknowledged"
    FINALIZED = "finalized", "Finalized"


def private_hr_document_path(instance: "EmployeeDocument", filename: str) -> str:
    """Build private non-guessable storage path for employee documents."""
    ext = ""
    if "." in filename:
        ext = "." + filename.rsplit(".", 1)[-1].lower()[:10]
    return f"private/hr/employees/{instance.employee_id}/{uuid.uuid4().hex}{ext}"


class Designation(DecoupledAuditableModel):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=120)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hr_designations",
    )
    category = models.CharField(
        max_length=30,
        choices=DesignationCategory.choices,
        default=DesignationCategory.ADMINISTRATIVE,
    )
    grade_level = models.CharField(max_length=30, blank=True, default="")
    description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_designations"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class EmploymentType(DecoupledAuditableModel):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_employment_types"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Employee(DecoupledAuditableModel):
    """Canonical staff/employee record linked to Administration departments and IAM user."""

    employee_code = models.CharField(max_length=30, unique=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hr_employee",
    )
    doctor_profile_id = models.UUIDField(null=True, blank=True, db_index=True)

    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=True, default="")
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=24, choices=Gender.choices, default=Gender.PREFER_NOT_TO_SAY
    )
    blood_group = models.CharField(max_length=10, blank=True, default="")

    work_email = models.EmailField(max_length=254, blank=True, default="")
    personal_email = models.EmailField(max_length=254, blank=True, default="")
    phone = models.CharField(max_length=20)
    alternate_phone = models.CharField(max_length=20, blank=True, default="")

    address_line = models.TextField(blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    district = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    pin_code = models.CharField(max_length=12, blank=True, default="")

    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="employees"
    )
    designation = models.ForeignKey(
        Designation, on_delete=models.PROTECT, related_name="employees"
    )
    employment_type = models.ForeignKey(
        EmploymentType, on_delete=models.PROTECT, related_name="employees"
    )
    reporting_manager = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_reports",
    )
    employment_status = models.CharField(
        max_length=24,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE,
        db_index=True,
    )
    joining_date = models.DateField()
    confirmation_date = models.DateField(null=True, blank=True)
    separation_date = models.DateField(null=True, blank=True)
    separation_reason = models.TextField(blank=True, default="")

    # Confidential HR fields (filtered at serializer/view layer by permission)
    pan_number = models.CharField(max_length=20, blank=True, default="")
    aadhaar_last4 = models.CharField(max_length=4, blank=True, default="")
    bank_account_last4 = models.CharField(max_length=4, blank=True, default="")
    confidential_notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_employees"
        ordering = ["employee_code"]
        indexes = [
            models.Index(
                fields=["department", "employment_status"],
                name="idx_hr_emp_dept_status",
            ),
            models.Index(
                fields=["last_name", "first_name"],
                name="idx_hr_emp_name",
            ),
        ]

    @property
    def full_name(self) -> str:
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join(p.strip() for p in parts if p and p.strip())

    def clean(self):
        super().clean()
        if self.reporting_manager_id and self.reporting_manager_id == self.id:
            raise ValidationError(
                {"reporting_manager": "Employee cannot be their own reporting manager."}
            )
        if self.separation_date and self.joining_date and self.separation_date < self.joining_date:
            raise ValidationError(
                {"separation_date": "Separation date cannot precede joining date."}
            )

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "Employee records cannot be hard-deleted; use deactivation or separation lifecycle."
        )

    def __str__(self) -> str:
        return f"{self.employee_code} - {self.full_name}"


class EmployeeDocument(BaseUUIDModel):
    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="documents"
    )
    document_type = models.CharField(
        max_length=32,
        choices=DocumentClassification.choices,
        default=DocumentClassification.OTHER,
    )
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to=private_hr_document_path, max_length=500)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=120)
    file_size_bytes = models.PositiveBigIntegerField()
    sha256_checksum = models.CharField(max_length=64)
    version = models.PositiveIntegerField(default=1)
    replaces_document = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replaced_by",
    )
    is_latest = models.BooleanField(default=True, db_index=True)
    is_confidential = models.BooleanField(default=True)
    uploaded_by_id = models.UUIDField(null=True, blank=True, db_index=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_employee_documents"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["employee", "document_type", "is_latest"],
                name="idx_hr_doc_emp_type_latest",
            )
        ]

    def __str__(self) -> str:
        return f"{self.employee_id}:{self.document_type}:v{self.version}"


class RecruitmentRecord(DecoupledAuditableModel):
    requisition_code = models.CharField(max_length=30, unique=True)
    candidate_name = models.CharField(max_length=160)
    candidate_email = models.EmailField(max_length=254, blank=True, default="")
    candidate_phone = models.CharField(max_length=20)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="recruitment_records"
    )
    designation = models.ForeignKey(
        Designation, on_delete=models.PROTECT, related_name="recruitment_records"
    )
    employment_type = models.ForeignKey(
        EmploymentType, on_delete=models.PROTECT, related_name="recruitment_records"
    )
    status = models.CharField(
        max_length=24,
        choices=RecruitmentStatus.choices,
        default=RecruitmentStatus.APPLIED,
        db_index=True,
    )
    source = models.CharField(max_length=80, blank=True, default="")
    applied_date = models.DateField()
    expected_joining_date = models.DateField(null=True, blank=True)
    interviewer_notes = models.TextField(blank=True, default="")
    hired_employee = models.OneToOneField(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recruitment_record",
    )

    class Meta:
        db_table = "hr_recruitment_records"
        ordering = ["-applied_date", "-created_at"]


class OnboardingRecord(DecoupledAuditableModel):
    employee = models.OneToOneField(
        Employee, on_delete=models.PROTECT, related_name="onboarding_record"
    )
    recruitment_record = models.ForeignKey(
        RecruitmentRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="onboarding_records",
    )
    joining_date = models.DateField()
    status = models.CharField(
        max_length=24,
        choices=OnboardingStatus.choices,
        default=OnboardingStatus.PENDING,
        db_index=True,
    )
    checklist = models.JSONField(default=dict)
    iam_access_requested = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by_id = models.UUIDField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_onboarding_records"
        ordering = ["-joining_date", "-created_at"]


class EmployeeQualification(DecoupledAuditableModel):
    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="qualifications"
    )
    qualification_type = models.CharField(
        max_length=24,
        choices=QualificationType.choices,
        default=QualificationType.EDUCATIONAL,
    )
    degree_or_certificate = models.CharField(max_length=160)
    specialization = models.CharField(max_length=160, blank=True, default="")
    institution = models.CharField(max_length=200)
    year_completed = models.PositiveSmallIntegerField(null=True, blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )
    verified_by_id = models.UUIDField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "hr_employee_qualifications"
        ordering = ["-year_completed", "degree_or_certificate"]


class ProfessionalCredential(DecoupledAuditableModel):
    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="credentials"
    )
    credential_name = models.CharField(max_length=160)
    registration_number = models.CharField(max_length=100)
    issuing_authority = models.CharField(max_length=200)
    issued_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )
    verified_by_id = models.UUIDField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_professional_credentials"
        ordering = ["expiry_date", "credential_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "registration_number", "issuing_authority"],
                name="uq_hr_cred_emp_reg_auth",
            )
        ]

    def clean(self):
        super().clean()
        if self.issued_date and self.expiry_date and self.expiry_date < self.issued_date:
            raise ValidationError(
                {"expiry_date": "Expiry date cannot precede issued date."}
            )


class EmployeeLifecycleEvent(BaseUUIDModel):
    """Immutable append-only history of employee lifecycle changes."""

    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="lifecycle_events"
    )
    event_type = models.CharField(max_length=32, choices=LifecycleEventType.choices)
    effective_date = models.DateField()
    from_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    to_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    from_designation = models.ForeignKey(
        Designation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    to_designation = models.ForeignKey(
        Designation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    from_status = models.CharField(max_length=30, blank=True, default="")
    to_status = models.CharField(max_length=30, blank=True, default="")
    reason = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict)
    recorded_by_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "hr_employee_lifecycle_events"
        ordering = ["-effective_date", "-created_at"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Lifecycle history events are immutable.")


class EmployeeLeaveRecord(DecoupledAuditableModel):
    """HR leave record & history coordinating with FR-ATT (no competing approval engine)."""

    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="leave_records"
    )
    leave_type = models.CharField(
        max_length=24, choices=LeaveType.choices, default=LeaveType.CASUAL
    )
    start_date = models.DateField()
    end_date = models.DateField()
    days_count = models.DecimalField(max_digits=5, decimal_places=1)
    status = models.CharField(
        max_length=24,
        choices=LeaveRecordStatus.choices,
        default=LeaveRecordStatus.RECORDED,
        db_index=True,
    )
    external_att_reference = models.CharField(max_length=80, blank=True, default="")
    reason = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")
    recorded_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "hr_employee_leave_records"
        ordering = ["-start_date", "-created_at"]

    def clean(self):
        super().clean()
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date cannot precede start date."})
        if self.days_count is not None and self.days_count <= 0:
            raise ValidationError({"days_count": "Days count must be greater than zero."})


class EmployeeTrainingRecord(DecoupledAuditableModel):
    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="training_records"
    )
    program_name = models.CharField(max_length=200)
    category = models.CharField(max_length=80, blank=True, default="")
    provider = models.CharField(max_length=160, blank=True, default="")
    start_date = models.DateField()
    completion_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=TrainingStatus.choices,
        default=TrainingStatus.SCHEDULED,
    )
    certificate_reference = models.CharField(max_length=100, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_employee_training_records"
        ordering = ["-start_date", "-created_at"]


class EmployeePerformanceReview(DecoupledAuditableModel):
    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="performance_reviews"
    )
    review_period = models.CharField(max_length=60)
    review_date = models.DateField()
    reviewer_employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviews_conducted",
    )
    reviewer_name = models.CharField(max_length=160, blank=True, default="")
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=PerformanceReviewStatus.choices,
        default=PerformanceReviewStatus.DRAFT,
    )
    summary = models.TextField()
    goals = models.TextField(blank=True, default="")

    class Meta:
        db_table = "hr_employee_performance_reviews"
        ordering = ["-review_date", "-created_at"]

    def clean(self):
        super().clean()
        if self.rating is not None and not (1 <= self.rating <= 5):
            raise ValidationError({"rating": "Rating must be between 1 and 5."})


class EmployeeEmergencyContact(DecoupledAuditableModel):
    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="emergency_contacts"
    )
    contact_name = models.CharField(max_length=160)
    relationship = models.CharField(max_length=60)
    phone = models.CharField(max_length=20)
    alternate_phone = models.CharField(max_length=20, blank=True, default="")
    address = models.TextField(blank=True, default="")
    is_primary = models.BooleanField(default=False)

    class Meta:
        db_table = "hr_employee_emergency_contacts"
        ordering = ["-is_primary", "contact_name"]
