from rest_framework import serializers

from apps.patients.models import PreferredLanguage, SexAtRegistration

from .models import (
    AssistedTelemedicineRequest,
    ConcessionCategory,
    ConcessionVerificationStatus,
    DowntimeBatchStatus,
    DowntimeItemStatus,
    DowntimeItemType,
    DowntimeSyncBatch,
    DowntimeSyncItem,
    GovernmentSchemeInfo,
    HealthCamp,
    HealthCampRegistration,
    HealthCampStatus,
    RuralConcessionTag,
    RuralReferralStatus,
    RuralReferralTrack,
)


class AssistedGuardianInputSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=160)
    relationship = serializers.CharField(required=False, allow_blank=True, max_length=60)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=20)
    is_legal_guardian = serializers.BooleanField(default=False)


class AssistedRuralPatientCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100)
    middle_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    approximate_age = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, max_value=130
    )
    sex = serializers.ChoiceField(
        choices=SexAtRegistration.choices, required=False, default=SexAtRegistration.UNSPECIFIED
    )
    phone = serializers.CharField(required=False, allow_blank=True, max_length=20)
    shared_phone_belongs_to = serializers.CharField(
        required=False, allow_blank=True, max_length=80
    )
    preferred_language = serializers.ChoiceField(
        choices=PreferredLanguage.choices, default=PreferredLanguage.TE
    )
    address_line = serializers.CharField(required=False, allow_blank=True, max_length=200)
    village = serializers.CharField(max_length=120)
    mandal = serializers.CharField(required=False, allow_blank=True, max_length=120)
    district = serializers.CharField(max_length=100)
    state = serializers.CharField(required=False, default="Andhra Pradesh", max_length=100)
    pin_code = serializers.CharField(required=False, allow_blank=True, max_length=6)
    referring_party_name = serializers.CharField(
        required=False, allow_blank=True, max_length=160
    )
    guardian = AssistedGuardianInputSerializer(required=False, allow_null=True)
    camp_id = serializers.UUIDField(required=False, allow_null=True)
    chief_complaint = serializers.CharField(required=False, allow_blank=True, max_length=300)
    concession_category = serializers.ChoiceField(
        choices=ConcessionCategory.choices, required=False, allow_null=True
    )
    scheme_info_id = serializers.UUIDField(required=False, allow_null=True)
    supporting_reference_number = serializers.CharField(
        required=False, allow_blank=True, max_length=80
    )

    def validate(self, attrs):
        if not attrs.get("first_name", "").strip():
            raise serializers.ValidationError({"first_name": "first_name is required."})
        if attrs.get("date_of_birth") is None and attrs.get("approximate_age") is None:
            raise serializers.ValidationError(
                {"date_of_birth": "Provide date_of_birth or approximate_age."}
            )
        if not attrs.get("village", "").strip():
            raise serializers.ValidationError({"village": "village is required."})
        if not attrs.get("district", "").strip():
            raise serializers.ValidationError({"district": "district is required."})
        return attrs


class AssistedRuralPatientResponseSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    uhid = serializers.CharField()
    full_name = serializers.CharField()
    preferred_language = serializers.ChoiceField(choices=PreferredLanguage.choices)
    is_assisted_registration = serializers.BooleanField()
    shared_phone_belongs_to = serializers.CharField(allow_null=True)
    village = serializers.CharField(allow_null=True)
    mandal = serializers.CharField(allow_null=True)
    district = serializers.CharField(allow_null=True)
    state = serializers.CharField(allow_null=True)
    camp_registration_number = serializers.CharField(allow_null=True)
    concession_tag_number = serializers.CharField(allow_null=True)
    advisory_duplicates = serializers.ListField(child=serializers.DictField())


class GovernmentSchemeInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = GovernmentSchemeInfo
        fields = [
            "id",
            "hospital",
            "scheme_code",
            "name_en",
            "name_te",
            "official_authority",
            "eligibility_summary_en",
            "eligibility_summary_te",
            "required_documents",
            "helpline_number",
            "is_active",
            "version",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class GovernmentSchemeInfoUpsertSerializer(serializers.Serializer):
    scheme_code = serializers.CharField(max_length=40)
    name_en = serializers.CharField(max_length=180)
    name_te = serializers.CharField(required=False, allow_blank=True, max_length=180)
    official_authority = serializers.CharField(max_length=160)
    eligibility_summary_en = serializers.CharField()
    eligibility_summary_te = serializers.CharField(required=False, allow_blank=True)
    required_documents = serializers.ListField(
        child=serializers.CharField(max_length=120),
        required=False,
        default=list,
    )
    helpline_number = serializers.CharField(required=False, allow_blank=True, max_length=30)
    is_active = serializers.BooleanField(default=True)

    def validate_scheme_code(self, value: str) -> str:
        clean = value.strip().upper()
        if not clean:
            raise serializers.ValidationError("scheme_code must be non-blank.")
        return clean


class HealthCampSerializer(serializers.ModelSerializer):
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = HealthCamp
        fields = [
            "id",
            "camp_code",
            "hospital",
            "department",
            "department_code",
            "department_name",
            "title_en",
            "title_te",
            "village_or_locality",
            "mandal_or_taluk",
            "district",
            "state",
            "scheduled_date",
            "lead_user",
            "status",
            "is_downtime_enabled",
            "notes",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class HealthCampCreateSerializer(serializers.Serializer):
    department_id = serializers.UUIDField()
    title_en = serializers.CharField(max_length=180)
    title_te = serializers.CharField(required=False, allow_blank=True, max_length=180)
    village_or_locality = serializers.CharField(max_length=120)
    mandal_or_taluk = serializers.CharField(required=False, allow_blank=True, max_length=120)
    district = serializers.CharField(max_length=100)
    state = serializers.CharField(required=False, default="Andhra Pradesh", max_length=100)
    scheduled_date = serializers.DateField()
    lead_user_id = serializers.UUIDField(required=False, allow_null=True)
    is_downtime_enabled = serializers.BooleanField(default=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class HealthCampUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=(
            ("active", "Active"),
            ("completed", "Completed"),
            ("cancelled", "Cancelled"),
        ),
        required=False,
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class HealthCampRegistrationSerializer(serializers.ModelSerializer):
    camp_code = serializers.CharField(source="camp.camp_code", read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)

    class Meta:
        model = HealthCampRegistration
        fields = [
            "id",
            "registration_number",
            "hospital",
            "camp",
            "camp_code",
            "patient",
            "patient_uhid",
            "department",
            "encounter",
            "preferred_language",
            "is_assisted",
            "chief_complaint",
            "registered_at",
            "created_via_batch_id",
            "created_at",
        ]
        read_only_fields = fields


class HealthCampEnrollSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    preferred_language = serializers.ChoiceField(
        choices=PreferredLanguage.choices, required=False
    )
    is_assisted = serializers.BooleanField(default=True)
    chief_complaint = serializers.CharField(required=False, allow_blank=True, max_length=300)


class RuralReferralTrackSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    target_department_name = serializers.CharField(
        source="target_department.name", read_only=True
    )

    class Meta:
        model = RuralReferralTrack
        fields = [
            "id",
            "tracking_number",
            "hospital",
            "patient",
            "patient_uhid",
            "camp",
            "department",
            "target_department",
            "target_department_name",
            "opd_referral",
            "linked_appointment",
            "linked_encounter",
            "referral_reason",
            "instructions_en",
            "instructions_te",
            "preferred_visit_date",
            "status",
            "arrived_at",
            "outcome_notes",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class RuralReferralCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    camp_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    target_department_id = serializers.UUIDField()
    opd_referral_id = serializers.UUIDField(required=False, allow_null=True)
    referral_reason = serializers.CharField(min_length=3)
    instructions_en = serializers.CharField(required=False, allow_blank=True)
    instructions_te = serializers.CharField(required=False, allow_blank=True)
    preferred_visit_date = serializers.DateField(required=False, allow_null=True)


class RuralReferralUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RuralReferralStatus.choices)
    linked_appointment_id = serializers.UUIDField(required=False, allow_null=True)
    linked_encounter_id = serializers.UUIDField(required=False, allow_null=True)
    outcome_notes = serializers.CharField(required=False, allow_blank=True)


class RuralConcessionTagSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    scheme_code = serializers.SerializerMethodField()

    class Meta:
        model = RuralConcessionTag
        fields = [
            "id",
            "tag_number",
            "hospital",
            "patient",
            "patient_uhid",
            "camp",
            "department",
            "scheme_info",
            "scheme_code",
            "concession_category",
            "supporting_reference_number",
            "verification_status",
            "notes",
            "tagged_by",
            "reviewed_by",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_scheme_code(self, obj: RuralConcessionTag) -> str | None:
        return obj.scheme_info.scheme_code if obj.scheme_info_id else None


class RuralConcessionTagCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    camp_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    scheme_info_id = serializers.UUIDField(required=False, allow_null=True)
    concession_category = serializers.ChoiceField(choices=ConcessionCategory.choices)
    supporting_reference_number = serializers.CharField(
        required=False, allow_blank=True, max_length=80
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class RuralConcessionReviewSerializer(serializers.Serializer):
    verification_status = serializers.ChoiceField(
        choices=(
            ("documented_pending_billing", "documented_pending_billing"),
            ("rejected", "rejected"),
            ("verified_external_gov", "verified_external_gov"),
        )
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class AssistedTelemedicineRequestSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)

    class Meta:
        model = AssistedTelemedicineRequest
        fields = [
            "id",
            "request_number",
            "hospital",
            "patient",
            "patient_uhid",
            "camp",
            "department",
            "preferred_doctor",
            "consent_record",
            "preferred_language",
            "clinical_summary",
            "coordinator_user",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class AssistedTelemedicineCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    camp_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField()
    preferred_doctor_id = serializers.UUIDField(required=False, allow_null=True)
    consent_record_id = serializers.UUIDField()
    preferred_language = serializers.ChoiceField(
        choices=PreferredLanguage.choices, required=False
    )
    clinical_summary = serializers.CharField(min_length=3)


class RegionalAnnouncementRequestSerializer(serializers.Serializer):
    queue_token_id = serializers.UUIDField(required=False, allow_null=True)
    patient_id = serializers.UUIDField(required=False, allow_null=True)
    deliver_external_sms = serializers.BooleanField(default=False)


class DowntimeSyncEntryInputSerializer(serializers.Serializer):
    client_entry_id = serializers.CharField(max_length=80)
    item_type = serializers.ChoiceField(choices=DowntimeItemType.choices)
    payload = serializers.DictField()

    def validate_client_entry_id(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("client_entry_id must be non-blank.")
        return clean


class DowntimeSyncBatchCreateSerializer(serializers.Serializer):
    batch_client_id = serializers.CharField(max_length=80)
    camp_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    source_device_label = serializers.CharField(max_length=120)
    captured_offline_at = serializers.DateTimeField()
    entries = DowntimeSyncEntryInputSerializer(many=True, min_length=1, max_length=100)


class DowntimeSyncItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = DowntimeSyncItem
        fields = [
            "id",
            "batch",
            "client_entry_id",
            "item_type",
            "status",
            "reconciled_patient",
            "candidate_patient_ids",
            "conflict_reason",
            "created_camp_registration",
            "created_referral",
            "reconciled_by",
            "reconciled_at",
            "created_at",
        ]
        read_only_fields = fields


class DowntimeSyncBatchSerializer(serializers.ModelSerializer):
    items = DowntimeSyncItemSerializer(many=True, read_only=True)

    class Meta:
        model = DowntimeSyncBatch
        fields = [
            "id",
            "batch_number",
            "batch_client_id",
            "hospital",
            "camp",
            "department",
            "source_device_label",
            "captured_offline_at",
            "status",
            "total_items",
            "created_new_count",
            "reconciled_existing_count",
            "conflict_count",
            "items",
            "created_at",
        ]
        read_only_fields = fields


class DowntimeItemReconcileSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=(
            ("link_existing_patient", "Link Existing Patient"),
            ("create_distinct_patient", "Create Distinct Patient"),
            ("reject_duplicate", "Reject Duplicate"),
        )
    )
    existing_patient_id = serializers.UUIDField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class VillageReportRowSerializer(serializers.Serializer):
    village_or_locality = serializers.CharField()
    mandal_or_taluk = serializers.CharField(allow_blank=True)
    district = serializers.CharField()
    state = serializers.CharField()
    total_patients = serializers.IntegerField()
    assisted_patients = serializers.IntegerField()
    patients_without_email = serializers.IntegerField()
    camp_registrations = serializers.IntegerField()
    active_referrals = serializers.IntegerField()
    completed_referrals = serializers.IntegerField()
    concession_tags = serializers.IntegerField()


class RuralEnumSchemaCoverageMixin(serializers.Serializer):
    """Unused directly; helps verify enum references if needed."""

    camp_status = serializers.ChoiceField(choices=HealthCampStatus.choices)
    batch_status = serializers.ChoiceField(choices=DowntimeBatchStatus.choices)
    item_status = serializers.ChoiceField(choices=DowntimeItemStatus.choices)
    concession_status = serializers.ChoiceField(choices=ConcessionVerificationStatus.choices)
