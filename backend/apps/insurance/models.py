from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.administration.models import HospitalProfile
from apps.billing.models import Invoice
from apps.common.models import BaseUUIDModel
from apps.ipd.models import Admission
from apps.opd.models import Encounter
from apps.patients.models import Patient
from apps.payments.models import Payment


class NonDeletableInsQuerySet(models.QuerySet):
    """Block bulk physical deletion of auditable FR-INS insurance & financial records (POL-11)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class NonDeletableInsManager(models.Manager):
    def get_queryset(self):
        return NonDeletableInsQuerySet(self.model, using=self._db)


class InsurerType(models.TextChoices):
    PRIVATE_INSURER = "private_insurer", "Private Health Insurer"
    TPA = "tpa", "Third-Party Administrator (TPA)"
    CORPORATE_PAYER = "corporate_payer", "Corporate Employer Payer"
    GOVT_SCHEME_PARTNER = "govt_scheme_partner", "Government Scheme Partner"


class PolicyHolderRelationship(models.TextChoices):
    SELF = "self", "Self"
    SPOUSE = "spouse", "Spouse"
    CHILD = "child", "Child"
    PARENT = "parent", "Parent"
    OTHER = "other", "Other"


class PolicyStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    EXPIRED = "expired", "Expired"
    SUSPENDED = "suspended", "Suspended"
    INACTIVE = "inactive", "Inactive"


class EligibilityVerificationMode(models.TextChoices):
    MANUAL_CARD_SIGHTING = "manual_card_sighting", "Manual Card / Policy Sighting"
    STAFF_DOCUMENTED = "staff_documented", "Staff Documented Coverage Details"
    EXTERNAL_PAYER_API = "external_payer_api", "External Payer / TPA API"


class EligibilityStatus(models.TextChoices):
    DOCUMENTED_UNVERIFIED = "documented_unverified", "Documented (Unverified)"
    MANUAL_SIGHTING_RECORDED = "manual_sighting_recorded", "Manual Card Sighting Recorded"
    PENDING_PAYER_VERIFICATION = "pending_payer_verification", "Pending External Payer Verification"
    VERIFIED_EXTERNAL_PAYER = "verified_external_payer", "Verified via External Payer"
    REJECTED = "rejected", "Rejected"


class PreAuthStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted to Insurer / TPA"
    QUERY_RAISED = "query_raised", "Query Raised"
    APPROVED = "approved", "Approved"
    PARTIALLY_APPROVED = "partially_approved", "Partially Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class ClaimStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under Insurer / TPA Review"
    QUERY_RAISED = "query_raised", "Query Raised"
    APPROVED = "approved", "Approved for Settlement"
    REJECTED = "rejected", "Rejected"
    RESUBMITTED = "resubmitted", "Resubmitted"
    SETTLED = "settled", "Settled"


class ClaimDocumentCategory(models.TextChoices):
    POLICY_CARD = "policy_card", "Insurance Policy / E-Card"
    ID_PROOF = "id_proof", "Government Identity Proof"
    PREAUTH_FORM = "preauth_form", "Pre-Authorization Form"
    DISCHARGE_SUMMARY = "discharge_summary", "Discharge Summary"
    FINAL_INVOICE = "final_invoice", "Itemized Final Invoice"
    CLINICAL_NOTE = "clinical_note", "Clinical / Doctor Notes"
    DIAGNOSTIC_REPORT = "diagnostic_report", "Lab / Radiology Report"
    QUERY_RESPONSE = "query_response", "Insurer Query Response"


class SettlementFinancePostingStatus(models.TextChoices):
    PENDING_FR_FIN_POSTING = "pending_fr_fin_posting", "Pending FR-FIN Ledger Posting"
    POSTED = "posted", "Posted to Finance Ledger"


class InsurerMaster(BaseUUIDModel):
    """Hospital master of authorized insurance companies / payers (`FR-INS`)."""

    objects = NonDeletableInsManager()

    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="insurers",
    )
    insurer_code = models.CharField(max_length=40)
    name = models.CharField(max_length=180)
    insurer_type = models.CharField(
        max_length=24,
        choices=InsurerType.choices,
        default=InsurerType.PRIVATE_INSURER,
    )
    payer_category = models.CharField(max_length=40, default="INSURANCE")
    irdai_registration_no = models.CharField(max_length=80, blank=True, default="")
    supports_cashless = models.BooleanField(default=True)
    external_adapter_key = models.CharField(max_length=60, default="fail_closed")
    contact_email = models.EmailField(blank=True, default="")
    helpline_number = models.CharField(max_length=30, blank=True, default="")
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_insurers",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_insurers",
    )

    class Meta:
        db_table = "ins_insurers"
        ordering = ["insurer_code", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "insurer_code"],
                name="uq_ins_insurer_hosp_code",
            ),
            models.CheckConstraint(
                condition=~Q(insurer_code="") & ~Q(name="") & ~Q(payer_category=""),
                name="ck_ins_insurer_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsurerMaster records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class TpaMaster(BaseUUIDModel):
    """Third-Party Administrator (TPA) master linked optionally to an Insurer (`FR-INS`)."""

    objects = NonDeletableInsManager()

    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="tpas",
    )
    tpa_code = models.CharField(max_length=40)
    name = models.CharField(max_length=180)
    license_number = models.CharField(max_length=80, blank=True, default="")
    insurer = models.ForeignKey(
        InsurerMaster,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="tpas",
    )
    helpline_number = models.CharField(max_length=30, blank=True, default="")
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_tpas",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_tpas",
    )

    class Meta:
        db_table = "ins_tpas"
        ordering = ["tpa_code", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "tpa_code"],
                name="uq_ins_tpa_hosp_code",
            ),
            models.CheckConstraint(
                condition=~Q(tpa_code="") & ~Q(name=""),
                name="ck_ins_tpa_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("TpaMaster records cannot be hard-deleted (POL-11 / FR-INS).")


class PatientInsurancePolicy(BaseUUIDModel):
    """Patient insurance policy & validity dates linked strictly to canonical Patient."""

    objects = NonDeletableInsManager()

    policy_record_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="patient_insurance_policies",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="insurance_policies",
    )
    insurer = models.ForeignKey(
        InsurerMaster,
        on_delete=models.PROTECT,
        related_name="patient_policies",
    )
    tpa = models.ForeignKey(
        TpaMaster,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="patient_policies",
    )
    policy_number = models.CharField(max_length=80)
    member_id = models.CharField(max_length=80, blank=True, default="")
    group_policy_name = models.CharField(max_length=160, blank=True, default="")
    plan_name = models.CharField(max_length=160, blank=True, default="")
    holder_relationship = models.CharField(
        max_length=20,
        choices=PolicyHolderRelationship.choices,
        default=PolicyHolderRelationship.SELF,
    )
    sum_insured = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    copay_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00")
    )
    valid_from = models.DateField()
    valid_to = models.DateField()
    cashless_eligible = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20,
        choices=PolicyStatus.choices,
        default=PolicyStatus.ACTIVE,
    )
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_patient_policies",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_patient_policies",
    )

    class Meta:
        db_table = "ins_patient_policies"
        ordering = ["-valid_to", "policy_number", "id"]
        indexes = [
            models.Index(fields=["hospital", "patient", "status"], name="idx_ins_pol_pat_stat"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["hospital", "insurer", "policy_number", "patient"],
                name="uq_ins_hosp_insurer_pol_pat",
            ),
            models.CheckConstraint(
                condition=~Q(policy_number="")
                & Q(valid_to__gte=F("valid_from"))
                & Q(sum_insured__gte=Decimal("0.00"))
                & Q(copay_percentage__gte=Decimal("0.00"))
                & Q(copay_percentage__lte=Decimal("100.00")),
                name="ck_ins_policy_validity_and_amounts",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "PatientInsurancePolicy records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class InsuranceEligibilityRecord(BaseUUIDModel):
    """Auditable eligibility documentation (never represents unverified as approved coverage)."""

    objects = NonDeletableInsManager()

    eligibility_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="insurance_eligibility_checks",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="insurance_eligibility_checks",
    )
    policy = models.ForeignKey(
        PatientInsurancePolicy,
        on_delete=models.PROTECT,
        related_name="eligibility_checks",
    )
    admission = models.ForeignKey(
        Admission,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="insurance_eligibility_checks",
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="insurance_eligibility_checks",
    )
    verification_mode = models.CharField(
        max_length=32,
        choices=EligibilityVerificationMode.choices,
        default=EligibilityVerificationMode.STAFF_DOCUMENTED,
    )
    eligibility_status = models.CharField(
        max_length=32,
        choices=EligibilityStatus.choices,
        default=EligibilityStatus.DOCUMENTED_UNVERIFIED,
    )
    is_coverage_approved = models.BooleanField(default=False)
    external_reference = models.CharField(max_length=120, blank=True, default="")
    remarks = models.TextField(blank=True, default="")
    checked_at = models.DateTimeField()
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="checked_insurance_eligibilities",
    )

    class Meta:
        db_table = "ins_eligibility_checks"
        ordering = ["-checked_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(is_coverage_approved=False)
                | Q(eligibility_status=EligibilityStatus.VERIFIED_EXTERNAL_PAYER),
                name="ck_ins_elg_no_unverified_approval",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsuranceEligibilityRecord records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class InsurancePreAuthorization(BaseUUIDModel):
    """Pre-authorization & cashless approved-limit tracking (`FR-INS`)."""

    objects = NonDeletableInsManager()

    preauth_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="insurance_preauths",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="insurance_preauths",
    )
    policy = models.ForeignKey(
        PatientInsurancePolicy,
        on_delete=models.PROTECT,
        related_name="preauths",
    )
    insurer = models.ForeignKey(
        InsurerMaster,
        on_delete=models.PROTECT,
        related_name="preauths",
    )
    tpa = models.ForeignKey(
        TpaMaster,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="preauths",
    )
    admission = models.ForeignKey(
        Admission,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="insurance_preauths",
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="insurance_preauths",
    )
    eligibility_record = models.ForeignKey(
        InsuranceEligibilityRecord,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="preauths",
    )
    is_cashless_requested = models.BooleanField(default=True)
    requested_amount = models.DecimalField(max_digits=14, decimal_places=2)
    approved_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    insurer_auth_reference = models.CharField(max_length=120, blank=True, default="")
    clinical_justification = models.TextField()
    status = models.CharField(
        max_length=24,
        choices=PreAuthStatus.choices,
        default=PreAuthStatus.DRAFT,
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="decided_insurance_preauths",
    )
    decision_notes = models.TextField(blank=True, default="")
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_insurance_preauths",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_insurance_preauths",
    )

    class Meta:
        db_table = "ins_preauthorizations"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["hospital", "patient", "status"], name="idx_ins_pa_pat_stat"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(requested_amount__gt=Decimal("0.00"))
                & Q(approved_amount__gte=Decimal("0.00"))
                & ~Q(clinical_justification=""),
                name="ck_ins_preauth_amounts_nonblank",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=(PreAuthStatus.APPROVED, PreAuthStatus.PARTIALLY_APPROVED))
                | (Q(approved_amount__gt=Decimal("0.00")) & ~Q(insurer_auth_reference="")),
                name="ck_ins_preauth_approved_ref",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsurancePreAuthorization records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class InsuranceClaim(BaseUUIDModel):
    """End-to-end insurance claim, cashless, co-pay, receivable & invoice tracking (`FR-INS`)."""

    objects = NonDeletableInsManager()

    claim_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="insurance_claims",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="insurance_claims",
    )
    policy = models.ForeignKey(
        PatientInsurancePolicy,
        on_delete=models.PROTECT,
        related_name="claims",
    )
    insurer = models.ForeignKey(
        InsurerMaster,
        on_delete=models.PROTECT,
        related_name="claims",
    )
    tpa = models.ForeignKey(
        TpaMaster,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="claims",
    )
    admission = models.ForeignKey(
        Admission,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="insurance_claims",
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="insurance_claims",
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="insurance_claims",
    )
    preauth = models.ForeignKey(
        InsurancePreAuthorization,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="claims",
    )
    is_cashless = models.BooleanField(default=True)
    claimed_amount = models.DecimalField(max_digits=14, decimal_places=2)
    approved_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    patient_copay_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    copay_collected_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    disallowed_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    settled_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    receivable_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=24,
        choices=ClaimStatus.choices,
        default=ClaimStatus.DRAFT,
    )
    resubmission_count = models.PositiveIntegerField(default=0)
    payer_claim_reference = models.CharField(max_length=120, blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")
    submitted_at = models.DateTimeField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_insurance_claims",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_insurance_claims",
    )

    class Meta:
        db_table = "ins_claims"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["hospital", "patient", "status"], name="idx_ins_clm_pat_stat"),
            models.Index(fields=["hospital", "insurer", "status"], name="idx_ins_clm_ins_stat"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["invoice"],
                name="uq_ins_one_claim_per_invoice",
            ),
            models.CheckConstraint(
                condition=(
                    Q(claimed_amount__gt=Decimal("0.00"))
                    & Q(approved_amount__gte=Decimal("0.00"))
                    & Q(patient_copay_amount__gte=Decimal("0.00"))
                    & Q(copay_collected_amount__gte=Decimal("0.00"))
                    & Q(disallowed_amount__gte=Decimal("0.00"))
                    & Q(settled_amount__gte=Decimal("0.00"))
                    & Q(receivable_amount__gte=Decimal("0.00"))
                ),
                name="ck_ins_claim_amounts_non_negative",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsuranceClaim records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class InsuranceClaimStatusEvent(BaseUUIDModel):
    """Immutable append-only history log of every claim submission/query/rejection/settlement."""

    objects = NonDeletableInsManager()

    claim = models.ForeignKey(
        InsuranceClaim,
        on_delete=models.PROTECT,
        related_name="history_events",
    )
    from_status = models.CharField(max_length=24, blank=True, default="")
    to_status = models.CharField(max_length=24)
    event_type = models.CharField(max_length=40)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="insurance_claim_history_events",
    )
    notes = models.TextField(blank=True, default="")
    snapshot_json = models.JSONField(default=dict)
    occurred_at = models.DateTimeField()

    class Meta:
        db_table = "ins_claim_history"
        ordering = ["occurred_at", "id"]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsuranceClaimStatusEvent records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class InsuranceClaimDocument(BaseUUIDModel):
    """Claim supporting document metadata linked to EMR/MRD (external DocumentFile fail-closed)."""

    objects = NonDeletableInsManager()

    document_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="insurance_claim_documents",
    )
    claim = models.ForeignKey(
        InsuranceClaim,
        on_delete=models.PROTECT,
        related_name="documents",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="insurance_claim_documents",
    )
    document_category = models.CharField(
        max_length=32, choices=ClaimDocumentCategory.choices
    )
    title = models.CharField(max_length=180)
    file_name = models.CharField(max_length=200, blank=True, default="")
    mime_type = models.CharField(max_length=80, blank=True, default="")
    emr_clinical_note_id = models.UUIDField(null=True, blank=True)
    mrd_record_index_id = models.UUIDField(null=True, blank=True)
    external_document_file_id = models.UUIDField(null=True, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_insurance_claim_documents",
    )

    class Meta:
        db_table = "ins_claim_documents"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(title=""),
                name="ck_ins_doc_title_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsuranceClaimDocument records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class InsuranceSettlement(BaseUUIDModel):
    """Single atomic settlement ledger per claim preventing duplicate settlements (`FR-INS`)."""

    objects = NonDeletableInsManager()

    settlement_number = models.CharField(max_length=40, unique=True)
    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="insurance_settlements",
    )
    claim = models.OneToOneField(
        InsuranceClaim,
        on_delete=models.PROTECT,
        related_name="settlement",
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="insurance_settlements",
    )
    insurer = models.ForeignKey(
        InsurerMaster,
        on_delete=models.PROTECT,
        related_name="settlements",
    )
    approved_amount_snapshot = models.DecimalField(max_digits=14, decimal_places=2)
    settled_amount = models.DecimalField(max_digits=14, decimal_places=2)
    tds_deducted_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    disallowed_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    patient_copay_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    payment_reference = models.CharField(max_length=120)
    settlement_date = models.DateField()
    finance_posting_status = models.CharField(
        max_length=32,
        choices=SettlementFinancePostingStatus.choices,
        default=SettlementFinancePostingStatus.PENDING_FR_FIN_POSTING,
    )
    outbox_event_id = models.UUIDField()
    settled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="settled_insurance_claims",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "ins_settlements"
        ordering = ["-settlement_date", "-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(settled_amount__gt=Decimal("0.00"))
                    & Q(approved_amount_snapshot__gte=F("settled_amount"))
                    & Q(tds_deducted_amount__gte=Decimal("0.00"))
                    & Q(disallowed_amount__gte=Decimal("0.00"))
                    & Q(patient_copay_amount__gte=Decimal("0.00"))
                    & ~Q(payment_reference="")
                ),
                name="ck_ins_settlement_amounts_and_ref",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsuranceSettlement records cannot be hard-deleted (POL-11 / FR-INS)."
        )


class InsuranceCopayTrace(BaseUUIDModel):
    """Links patient co-payment receipts 1:1 to canonical FR-PAY Payment records."""

    objects = NonDeletableInsManager()

    hospital = models.ForeignKey(
        HospitalProfile,
        on_delete=models.PROTECT,
        related_name="insurance_copay_traces",
    )
    claim = models.ForeignKey(
        InsuranceClaim,
        on_delete=models.PROTECT,
        related_name="copay_traces",
    )
    payment = models.OneToOneField(
        Payment,
        on_delete=models.PROTECT,
        related_name="insurance_copay_trace",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_insurance_copay_traces",
    )

    class Meta:
        db_table = "ins_copay_traces"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="ck_ins_copay_amount_positive",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "InsuranceCopayTrace records cannot be hard-deleted (POL-11 / FR-INS)."
        )
