from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.payments.models import PaymentMethod

from .models import (
    ClaimDocumentCategory,
    ClaimStatus,
    EligibilityStatus,
    EligibilityVerificationMode,
    InsuranceClaim,
    InsuranceClaimDocument,
    InsuranceClaimStatusEvent,
    InsuranceCopayTrace,
    InsuranceEligibilityRecord,
    InsurancePreAuthorization,
    InsuranceSettlement,
    InsurerMaster,
    InsurerType,
    PatientInsurancePolicy,
    PolicyHolderRelationship,
    PolicyStatus,
    PreAuthStatus,
    SettlementFinancePostingStatus,
    TpaMaster,
)


class InsurerMasterSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsurerMaster
        fields = [
            "id",
            "hospital",
            "insurer_code",
            "name",
            "insurer_type",
            "payer_category",
            "irdai_registration_no",
            "supports_cashless",
            "external_adapter_key",
            "contact_email",
            "helpline_number",
            "is_active",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class InsurerUpsertSerializer(serializers.Serializer):
    insurer_code = serializers.CharField(max_length=40)
    name = serializers.CharField(max_length=180)
    insurer_type = serializers.ChoiceField(
        choices=InsurerType.choices, default=InsurerType.PRIVATE_INSURER
    )
    payer_category = serializers.CharField(max_length=40, default="INSURANCE")
    irdai_registration_no = serializers.CharField(
        required=False, allow_blank=True, max_length=80, default=""
    )
    supports_cashless = serializers.BooleanField(default=True)
    external_adapter_key = serializers.CharField(max_length=60, default="fail_closed")
    contact_email = serializers.EmailField(required=False, allow_blank=True, default="")
    helpline_number = serializers.CharField(
        required=False, allow_blank=True, max_length=30, default=""
    )
    is_active = serializers.BooleanField(default=True)

    def validate_insurer_code(self, value: str) -> str:
        clean = value.strip().upper()
        if not clean:
            raise serializers.ValidationError("insurer_code must be non-blank.")
        return clean


class TpaMasterSerializer(serializers.ModelSerializer):
    insurer_code = serializers.SerializerMethodField()

    class Meta:
        model = TpaMaster
        fields = [
            "id",
            "hospital",
            "tpa_code",
            "name",
            "license_number",
            "insurer",
            "insurer_code",
            "helpline_number",
            "is_active",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_insurer_code(self, obj: TpaMaster) -> str | None:
        return obj.insurer.insurer_code if obj.insurer_id else None


class TpaUpsertSerializer(serializers.Serializer):
    tpa_code = serializers.CharField(max_length=40)
    name = serializers.CharField(max_length=180)
    license_number = serializers.CharField(
        required=False, allow_blank=True, max_length=80, default=""
    )
    insurer_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    helpline_number = serializers.CharField(
        required=False, allow_blank=True, max_length=30, default=""
    )
    is_active = serializers.BooleanField(default=True)

    def validate_tpa_code(self, value: str) -> str:
        clean = value.strip().upper()
        if not clean:
            raise serializers.ValidationError("tpa_code must be non-blank.")
        return clean


class PatientInsurancePolicySerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    insurer_code = serializers.CharField(source="insurer.insurer_code", read_only=True)
    tpa_code = serializers.SerializerMethodField()

    class Meta:
        model = PatientInsurancePolicy
        fields = [
            "id",
            "policy_record_number",
            "hospital",
            "patient",
            "patient_uhid",
            "insurer",
            "insurer_code",
            "tpa",
            "tpa_code",
            "policy_number",
            "member_id",
            "group_policy_name",
            "plan_name",
            "holder_relationship",
            "sum_insured",
            "copay_percentage",
            "valid_from",
            "valid_to",
            "cashless_eligible",
            "status",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_tpa_code(self, obj: PatientInsurancePolicy) -> str | None:
        return obj.tpa.tpa_code if obj.tpa_id else None


class PatientInsurancePolicyCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    insurer_id = serializers.UUIDField()
    tpa_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    policy_number = serializers.CharField(max_length=80)
    member_id = serializers.CharField(
        required=False, allow_blank=True, max_length=80, default=""
    )
    group_policy_name = serializers.CharField(
        required=False, allow_blank=True, max_length=160, default=""
    )
    plan_name = serializers.CharField(
        required=False, allow_blank=True, max_length=160, default=""
    )
    holder_relationship = serializers.ChoiceField(
        choices=PolicyHolderRelationship.choices, default=PolicyHolderRelationship.SELF
    )
    sum_insured = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00")
    )
    copay_percentage = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
        default=Decimal("0.00"),
    )
    valid_from = serializers.DateField()
    valid_to = serializers.DateField()
    cashless_eligible = serializers.BooleanField(default=True)

    def validate(self, attrs):
        if attrs["valid_to"] < attrs["valid_from"]:
            raise serializers.ValidationError({"valid_to": "valid_to must be on or after valid_from."})
        if not attrs["policy_number"].strip():
            raise serializers.ValidationError({"policy_number": "policy_number must be non-blank."})
        return attrs


class PatientInsurancePolicyUpdateSerializer(serializers.Serializer):
    tpa_id = serializers.UUIDField(required=False, allow_null=True)
    sum_insured = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.00"), required=False
    )
    copay_percentage = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
        required=False,
    )
    valid_to = serializers.DateField(required=False)
    cashless_eligible = serializers.BooleanField(required=False)
    status = serializers.ChoiceField(choices=PolicyStatus.choices, required=False)


class InsuranceEligibilitySerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    policy_number = serializers.CharField(source="policy.policy_number", read_only=True)

    class Meta:
        model = InsuranceEligibilityRecord
        fields = [
            "id",
            "eligibility_number",
            "hospital",
            "patient",
            "patient_uhid",
            "policy",
            "policy_number",
            "admission",
            "encounter",
            "verification_mode",
            "eligibility_status",
            "is_coverage_approved",
            "external_reference",
            "remarks",
            "checked_at",
            "checked_by",
            "created_at",
        ]
        read_only_fields = fields


class InsuranceEligibilityCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    policy_id = serializers.UUIDField()
    admission_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    encounter_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    verification_mode = serializers.ChoiceField(
        choices=EligibilityVerificationMode.choices,
        default=EligibilityVerificationMode.STAFF_DOCUMENTED,
    )
    eligibility_status = serializers.ChoiceField(
        choices=EligibilityStatus.choices,
        default=EligibilityStatus.DOCUMENTED_UNVERIFIED,
    )
    external_reference = serializers.CharField(
        required=False, allow_blank=True, max_length=120, default=""
    )
    remarks = serializers.CharField(required=False, allow_blank=True, default="")


class InsurancePreAuthSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    insurer_code = serializers.CharField(source="insurer.insurer_code", read_only=True)

    class Meta:
        model = InsurancePreAuthorization
        fields = [
            "id",
            "preauth_number",
            "hospital",
            "patient",
            "patient_uhid",
            "policy",
            "insurer",
            "insurer_code",
            "tpa",
            "admission",
            "encounter",
            "eligibility_record",
            "is_cashless_requested",
            "requested_amount",
            "approved_amount",
            "insurer_auth_reference",
            "clinical_justification",
            "status",
            "submitted_at",
            "decided_at",
            "decided_by",
            "decision_notes",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class InsurancePreAuthCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    policy_id = serializers.UUIDField()
    admission_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    encounter_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    eligibility_record_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    is_cashless_requested = serializers.BooleanField(default=True)
    requested_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01")
    )
    clinical_justification = serializers.CharField(min_length=3)


class InsurancePreAuthDecideSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(
        choices=(
            ("query_raised", "Query Raised"),
            ("approved", "Approved"),
            ("partially_approved", "Partially Approved"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        )
    )
    approved_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    insurer_auth_reference = serializers.CharField(
        required=False, allow_blank=True, max_length=120, default=""
    )
    decision_notes = serializers.CharField(required=False, allow_blank=True, default="")


class InsuranceClaimDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsuranceClaimDocument
        fields = [
            "id",
            "document_number",
            "claim",
            "patient",
            "document_category",
            "title",
            "file_name",
            "mime_type",
            "emr_clinical_note_id",
            "mrd_record_index_id",
            "external_document_file_id",
            "uploaded_by",
            "created_at",
        ]
        read_only_fields = fields


class InsuranceClaimDocumentCreateSerializer(serializers.Serializer):
    document_category = serializers.ChoiceField(choices=ClaimDocumentCategory.choices)
    title = serializers.CharField(max_length=180, min_length=2)
    file_name = serializers.CharField(
        required=False, allow_blank=True, max_length=200, default=""
    )
    mime_type = serializers.CharField(
        required=False, allow_blank=True, max_length=80, default=""
    )
    emr_clinical_note_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    mrd_record_index_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    external_document_file_id = serializers.UUIDField(
        required=False, allow_null=True, default=None
    )


class InsuranceClaimStatusEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsuranceClaimStatusEvent
        fields = [
            "id",
            "from_status",
            "to_status",
            "event_type",
            "actor",
            "notes",
            "snapshot_json",
            "occurred_at",
        ]
        read_only_fields = fields


class InsuranceSettlementSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsuranceSettlement
        fields = [
            "id",
            "settlement_number",
            "claim",
            "invoice",
            "insurer",
            "approved_amount_snapshot",
            "settled_amount",
            "tds_deducted_amount",
            "disallowed_amount",
            "patient_copay_amount",
            "payment_reference",
            "settlement_date",
            "finance_posting_status",
            "outbox_event_id",
            "notes",
            "created_at",
        ]
        read_only_fields = fields


class InsuranceCopayTraceSerializer(serializers.ModelSerializer):
    payment_number = serializers.CharField(source="payment.payment_number", read_only=True)
    receipt_number = serializers.CharField(source="payment.receipt_number", read_only=True)

    class Meta:
        model = InsuranceCopayTrace
        fields = [
            "id",
            "payment",
            "payment_number",
            "receipt_number",
            "amount",
            "created_at",
        ]
        read_only_fields = fields


class InsuranceClaimSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    insurer_code = serializers.CharField(source="insurer.insurer_code", read_only=True)
    documents = InsuranceClaimDocumentSerializer(many=True, read_only=True)
    history_events = InsuranceClaimStatusEventSerializer(many=True, read_only=True)
    copay_traces = InsuranceCopayTraceSerializer(many=True, read_only=True)
    settlement = serializers.SerializerMethodField()

    class Meta:
        model = InsuranceClaim
        fields = [
            "id",
            "claim_number",
            "hospital",
            "patient",
            "patient_uhid",
            "policy",
            "insurer",
            "insurer_code",
            "tpa",
            "admission",
            "encounter",
            "invoice",
            "invoice_number",
            "preauth",
            "is_cashless",
            "claimed_amount",
            "approved_amount",
            "patient_copay_amount",
            "copay_collected_amount",
            "disallowed_amount",
            "settled_amount",
            "receivable_amount",
            "status",
            "resubmission_count",
            "payer_claim_reference",
            "rejection_reason",
            "submitted_at",
            "settled_at",
            "version",
            "documents",
            "history_events",
            "copay_traces",
            "settlement",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    @extend_schema_field(InsuranceSettlementSerializer(allow_null=True))
    def get_settlement(self, obj: InsuranceClaim):
        try:
            settlement = obj.settlement
        except InsuranceSettlement.DoesNotExist:
            return None
        return InsuranceSettlementSerializer(settlement).data if settlement else None


class InsuranceClaimCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    policy_id = serializers.UUIDField()
    invoice_id = serializers.UUIDField()
    admission_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    encounter_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    preauth_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    is_cashless = serializers.BooleanField(default=True)
    claimed_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01")
    )


class InsuranceClaimSubmitSerializer(serializers.Serializer):
    payer_claim_reference = serializers.CharField(
        required=False, allow_blank=True, max_length=120, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class InsuranceClaimReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(
        choices=(
            ("under_review", "Under Review"),
            ("query_raised", "Query Raised"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        )
    )
    approved_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    patient_copay_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    disallowed_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    payer_claim_reference = serializers.CharField(
        required=False, allow_blank=True, max_length=120, default=""
    )
    reason_or_notes = serializers.CharField(required=False, allow_blank=True, default="")


class InsuranceClaimResubmitSerializer(serializers.Serializer):
    claimed_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01"), required=False
    )
    payer_claim_reference = serializers.CharField(
        required=False, allow_blank=True, max_length=120, default=""
    )
    notes = serializers.CharField(min_length=3)


class InsuranceCopayCollectSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01")
    )
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices)
    transaction_reference = serializers.CharField(
        required=False, allow_blank=True, max_length=120, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, max_length=250, default="")


class InsuranceClaimSettleSerializer(serializers.Serializer):
    settled_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01")
    )
    tds_deducted_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    disallowed_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.00"),
        required=False,
        default=Decimal("0.00"),
    )
    payment_reference = serializers.CharField(max_length=120, min_length=2)
    settlement_date = serializers.DateField()
    post_to_finance = serializers.BooleanField(default=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class InsuranceEnumSchemaCoverageSerializer(serializers.Serializer):
    """Explicit OpenAPI enum coverage anchor for FR-INS model choices."""

    claim_status = serializers.ChoiceField(choices=ClaimStatus.choices)
    preauth_status = serializers.ChoiceField(choices=PreAuthStatus.choices)
    finance_posting_status = serializers.ChoiceField(
        choices=SettlementFinancePostingStatus.choices
    )
