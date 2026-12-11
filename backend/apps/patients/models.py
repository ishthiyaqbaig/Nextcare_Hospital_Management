import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.administration.models import HospitalProfile


class AppendOnlyDeleteGuardQuerySet(models.QuerySet):
    """Block bulk physical deletion of patient identity and consent records."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-PAT)."
        )


class NonDeletableManager(models.Manager):
    def get_queryset(self):
        return AppendOnlyDeleteGuardQuerySet(self.model, using=self._db)


class NonDeletableModelMixin(models.Model):
    """Enforce non-destructive retention on patient identity and related records."""

    objects = NonDeletableManager()

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        raise PermissionError(
            f"{self.__class__.__name__} records cannot be hard-deleted (POL-11 / FR-PAT)."
        )


class PatientType(models.TextChoices):
    REGULAR = "regular", "Regular"
    TEMPORARY = "temporary", "Temporary"


class SexAtRegistration(models.TextChoices):
    MALE = "male", "Male"
    FEMALE = "female", "Female"
    OTHER = "other", "Other"
    UNSPECIFIED = "unspecified", "Unspecified"


class PreferredLanguage(models.TextChoices):
    EN = "en", "English"
    TE = "te", "Telugu"


class IdentityStatus(models.TextChoices):
    UNVERIFIED = "unverified", "Unverified"
    VERIFIED = "verified", "Verified"
    MERGED = "merged", "Merged"


class RegistrationSource(models.TextChoices):
    COUNTER = "counter", "Counter"
    RURAL = "rural", "Rural Outreach"
    ER = "er", "Emergency"
    PORTAL = "portal", "Patient Portal"
    IMPORT = "import", "Approved Import"


class BloodGroup(models.TextChoices):
    A_POS = "A+", "A+"
    A_NEG = "A-", "A-"
    B_POS = "B+", "B+"
    B_NEG = "B-", "B-"
    AB_POS = "AB+", "AB+"
    AB_NEG = "AB-", "AB-"
    O_POS = "O+", "O+"
    O_NEG = "O-", "O-"


class ConsentStatus(models.TextChoices):
    GRANTED = "granted", "Granted"
    DENIED = "denied", "Denied"
    WITHDRAWN = "withdrawn", "Withdrawn"


class MergeStatus(models.TextChoices):
    APPROVED = "approved", "Approved"
    EXECUTED = "executed", "Executed"
    REVERSED = "reversed", "Reversed"


class ReferralSourceType(models.TextChoices):
    SELF = "self", "Self / Walk-in"
    DOCTOR = "doctor", "Referring Doctor"
    CLINIC_HOSPITAL = "clinic_hospital", "Referring Clinic / Hospital"
    OUTREACH_CAMP = "outreach_camp", "Rural / Health Camp"
    GOVERNMENT_SCHEME = "government_scheme", "Government Scheme / Programme"
    OTHER = "other", "Other"


class IdentifierVerificationSource(models.TextChoices):
    NONE = "none", "Unverified"
    MANUAL_STAFF_SIGHTING = "manual_staff_sighting", "Manual Staff Sighting"
    EXTERNAL_ABDM = "external_abdm", "External ABDM Verification"


class Patient(NonDeletableModelMixin):
    """Canonical permanent patient identity across all hospital encounters (`FR-PAT`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hospital = models.ForeignKey(
        HospitalProfile, on_delete=models.PROTECT, related_name="patients"
    )
    uhid = models.CharField(max_length=30)
    patient_type = models.CharField(
        max_length=20, choices=PatientType.choices, default=PatientType.REGULAR
    )
    first_name = models.CharField(max_length=100, null=True, blank=True)
    middle_name = models.CharField(max_length=100, null=True, blank=True)
    last_name = models.CharField(max_length=100, null=True, blank=True)
    normalized_name = models.CharField(max_length=310, blank=True, default="")
    date_of_birth = models.DateField(null=True, blank=True)
    age_years_estimate = models.PositiveSmallIntegerField(null=True, blank=True)
    sex_at_registration = models.CharField(
        max_length=20, choices=SexAtRegistration.choices, null=True, blank=True
    )
    gender_identity = models.CharField(max_length=40, null=True, blank=True)
    blood_group = models.CharField(
        max_length=5, choices=BloodGroup.choices, null=True, blank=True
    )
    mobile_primary = models.CharField(max_length=20, null=True, blank=True)
    mobile_secondary = models.CharField(max_length=20, null=True, blank=True)
    email = models.EmailField(max_length=254, null=True, blank=True)
    preferred_language = models.CharField(
        max_length=10, choices=PreferredLanguage.choices, default=PreferredLanguage.EN
    )
    address_line_1 = models.CharField(max_length=200, null=True, blank=True)
    address_line_2 = models.CharField(max_length=200, null=True, blank=True)
    village_or_locality = models.CharField(max_length=120, null=True, blank=True)
    mandal_or_taluk = models.CharField(max_length=120, null=True, blank=True)
    district = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    pin_code = models.CharField(max_length=6, null=True, blank=True)
    identity_status = models.CharField(
        max_length=20, choices=IdentityStatus.choices, default=IdentityStatus.UNVERIFIED
    )
    merged_into_patient = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="merged_sources",
    )
    registered_at = models.DateTimeField(default=timezone.now)
    registration_source = models.CharField(
        max_length=30,
        choices=RegistrationSource.choices,
        default=RegistrationSource.COUNTER,
    )
    is_assisted_registration = models.BooleanField(default=False)
    shared_phone_belongs_to = models.CharField(max_length=80, null=True, blank=True)
    referral_source_type = models.CharField(
        max_length=40,
        choices=ReferralSourceType.choices,
        null=True,
        blank=True,
    )
    referring_party_name = models.CharField(max_length=160, null=True, blank=True)
    referring_contact = models.CharField(max_length=20, null=True, blank=True)
    referral_notes = models.TextField(null=True, blank=True)
    portal_user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="patient_profile",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by_id = models.UUIDField(null=True, blank=True, db_index=True)
    updated_by_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "patients"
        ordering = ["-registered_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "uhid"],
                name="uq_patients_hospital_uhid",
            ),
            models.CheckConstraint(
                condition=Q(merged_into_patient__isnull=True)
                | ~Q(merged_into_patient=F("id")),
                name="ck_patients_no_self_merge",
            ),
            models.CheckConstraint(
                condition=~Q(patient_type=PatientType.REGULAR)
                | Q(date_of_birth__isnull=False)
                | Q(age_years_estimate__isnull=False),
                name="ck_patients_regular_dob_or_age",
            ),
            models.CheckConstraint(
                condition=~Q(patient_type=PatientType.REGULAR)
                | (Q(first_name__isnull=False) & ~Q(first_name="")),
                name="ck_patients_regular_first_name",
            ),
            models.CheckConstraint(
                condition=Q(age_years_estimate__isnull=True)
                | (Q(age_years_estimate__gte=0) & Q(age_years_estimate__lte=130)),
                name="ck_patients_age_range",
            ),
            models.CheckConstraint(
                condition=Q(pin_code__isnull=True)
                | Q(pin_code="")
                | Q(pin_code__regex=r"^[0-9]{6}$"),
                name="ck_patients_pin_code_format",
            ),
        ]
        indexes = [
            models.Index(fields=["normalized_name"], name="idx_patients_norm_name"),
            models.Index(fields=["mobile_primary"], name="idx_patients_mobile"),
            models.Index(
                fields=["district", "village_or_locality"],
                name="idx_patients_geo",
            ),
            models.Index(fields=["merged_into_patient"], name="idx_patients_merged_to"),
        ]

    @property
    def full_name(self) -> str:
        parts = [self.first_name or "", self.middle_name or "", self.last_name or ""]
        return " ".join(p.strip() for p in parts if p and p.strip())

    def clean(self):
        super().clean()
        if self.patient_type == PatientType.REGULAR:
            if not (self.first_name and self.first_name.strip()):
                raise ValidationError({"first_name": "First name is required for regular registration."})
            if self.date_of_birth is None and self.age_years_estimate is None:
                raise ValidationError(
                    {"date_of_birth": "Provide date_of_birth or approximate_age for regular registration."}
                )
        if self.date_of_birth and self.date_of_birth > timezone.localdate():
            raise ValidationError({"date_of_birth": "Date of birth cannot be in the future."})
        if self.age_years_estimate is not None and not (0 <= self.age_years_estimate <= 130):
            raise ValidationError({"age_years_estimate": "Approximate age must be between 0 and 130."})
        if self.merged_into_patient_id and self.merged_into_patient_id == self.id:
            raise ValidationError({"merged_into_patient": "Patient cannot merge into itself."})
        if self.portal_user_id is not None:
            from apps.iam.models import IdentityType

            if getattr(self.portal_user, "identity_type", None) != IdentityType.PATIENT:
                raise ValidationError(
                    {"portal_user": "Only patient accounts may be linked to a Patient record."}
                )

    def save(self, *args, **kwargs):
        self.normalized_name = " ".join(self.full_name.lower().split())[:310]
        return super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.uhid} - {self.full_name or 'Unnamed'}"


class PatientIdentifier(NonDeletableModelMixin):
    """Verified or alias external identifiers preserved across merges."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="identifiers"
    )
    identifier_type = models.CharField(max_length=30)
    identifier_value = models.CharField(max_length=100)
    issuing_authority = models.CharField(max_length=100, null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    verification_source = models.CharField(
        max_length=40,
        choices=IdentifierVerificationSource.choices,
        default=IdentifierVerificationSource.NONE,
    )
    verified_by_id = models.UUIDField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "patient_identifiers"
        constraints = [
            models.UniqueConstraint(
                F("identifier_type"),
                Coalesce("issuing_authority", Value("")),
                F("identifier_value"),
                condition=~Q(identifier_value="") & Q(is_active=True),
                name="uq_pat_identifier_active",
            )
        ]
        indexes = [
            models.Index(
                fields=["patient", "identifier_type"], name="idx_pat_ident_pat_type"
            )
        ]


class PatientGuardian(NonDeletableModelMixin):
    """Patient guardian / attendant record created ONLY when supplied (`CR-02`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="guardians"
    )
    guardian_name = models.CharField(max_length=160)
    relationship = models.CharField(max_length=40, null=True, blank=True)
    mobile = models.CharField(max_length=20, null=True, blank=True)
    email = models.EmailField(max_length=254, null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    is_primary = models.BooleanField(default=False)
    is_legal_guardian = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "patient_guardians"
        constraints = [
            models.CheckConstraint(
                condition=~Q(guardian_name=""),
                name="ck_pat_guardian_name_nonempty",
            )
        ]
        indexes = [
            models.Index(
                fields=["patient", "is_primary"], name="idx_pat_guardian_primary"
            )
        ]


class PatientEmergencyContact(NonDeletableModelMixin):
    """Emergency notification contact distinct from guardian & legal consent (`CR-02`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="emergency_contacts"
    )
    contact_name = models.CharField(max_length=160)
    relationship = models.CharField(max_length=40, null=True, blank=True)
    phone = models.CharField(max_length=20, null=True, blank=True)
    priority_order = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "patient_emergency_contacts"
        ordering = ["priority_order", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(contact_name=""),
                name="ck_pat_ec_name_nonempty",
            ),
            models.CheckConstraint(
                condition=Q(priority_order__gte=1),
                name="ck_pat_ec_priority_pos",
            ),
        ]
        indexes = [
            models.Index(
                fields=["patient", "priority_order"], name="idx_pat_ec_priority"
            )
        ]


class PatientConsent(NonDeletableModelMixin):
    """Explicit auditable consent record (never inferred from contacts/guardians)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="consents"
    )
    consent_type = models.CharField(max_length=50)
    consent_status = models.CharField(max_length=20, choices=ConsentStatus.choices)
    captured_at = models.DateTimeField(default=timezone.now)
    captured_by_id = models.UUIDField(null=True, blank=True)
    witness_name = models.CharField(max_length=160, null=True, blank=True)
    document_id = models.UUIDField(null=True, blank=True)
    valid_until = models.DateTimeField(null=True, blank=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawal_reason = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "patient_consents"
        constraints = [
            models.CheckConstraint(
                condition=Q(consent_status__in=ConsentStatus.values),
                name="ck_pat_consent_status_valid",
            )
        ]
        indexes = [
            models.Index(
                fields=["patient", "consent_type", "captured_at"],
                name="idx_pat_consent_type_time",
            )
        ]


class PatientIdentityMerge(NonDeletableModelMixin):
    """Non-destructive segregated-duty patient merge lineage (Phase 6 FR-MRD execution)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="merge_as_source"
    )
    target_patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="merge_as_target"
    )
    match_reason = models.CharField(max_length=40)
    evidence_summary = models.TextField()
    requested_by_id = models.UUIDField()
    approved_by_id = models.UUIDField()
    approved_at = models.DateTimeField()
    merge_status = models.CharField(max_length=20, choices=MergeStatus.choices)
    executed_at = models.DateTimeField(null=True, blank=True)
    reversal_of = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversals",
    )
    reversal_reason = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "patient_identity_merges"
        constraints = [
            models.CheckConstraint(
                condition=~Q(source_patient=F("target_patient")),
                name="ck_pat_merge_distinct_patients",
            ),
            models.CheckConstraint(
                condition=~Q(requested_by_id=F("approved_by_id")),
                name="ck_pat_merge_distinct_actors",
            ),
            models.UniqueConstraint(
                fields=["source_patient"],
                condition=Q(merge_status__in=[MergeStatus.APPROVED, MergeStatus.EXECUTED]),
                name="uq_pat_merge_active_source",
            ),
        ]
