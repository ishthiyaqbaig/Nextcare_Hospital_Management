from rest_framework import serializers

from .models import (
    DischargeTrackingStatus,
    MedicalRecordIndex,
    MrdAccessAuditLog,
    MrdCompletenessCheck,
    MrdCompletenessDecision,
    MrdCompletenessStatus,
    MrdDocumentCategory,
    MrdDocumentRecord,
    MrdMortuaryClearance,
    MrdRecordAmendment,
    MrdRecordRequest,
    MrdRecordSourceType,
    MrdRecordStatus,
    MrdRequestPurpose,
    MrdRequestScope,
    MrdRetentionPolicy,
)


class MrdRetentionPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = MrdRetentionPolicy
        fields = [
            "id",
            "hospital",
            "policy_code",
            "name",
            "record_category",
            "retention_years",
            "policy_basis",
            "requires_legal_hold_review",
            "is_active",
            "version",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class MrdRetentionPolicyUpsertSerializer(serializers.Serializer):
    policy_code = serializers.CharField(max_length=40)
    name = serializers.CharField(max_length=160)
    record_category = serializers.ChoiceField(choices=MrdRecordSourceType.choices)
    retention_years = serializers.IntegerField(min_value=1, max_value=100)
    policy_basis = serializers.CharField(max_length=240)
    requires_legal_hold_review = serializers.BooleanField(default=True)
    is_active = serializers.BooleanField(default=True)

    def validate_policy_code(self, value: str) -> str:
        clean = value.strip().upper()
        if not clean:
            raise serializers.ValidationError("policy_code must be non-blank.")
        return clean

    def validate_name(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("name must be non-blank.")
        return clean

    def validate_policy_basis(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("policy_basis must be non-blank.")
        return clean


class MedicalRecordIndexSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)
    patient_name = serializers.SerializerMethodField()
    department_code = serializers.CharField(
        source="department.code", read_only=True, default=None
    )
    department_name = serializers.CharField(
        source="department.name", read_only=True, default=None
    )
    encounter_number = serializers.CharField(
        source="encounter.encounter_number", read_only=True, default=None
    )
    admission_number = serializers.CharField(
        source="admission.admission_number", read_only=True, default=None
    )
    retention_policy_code = serializers.CharField(
        source="retention_policy.policy_code", read_only=True, default=None
    )

    class Meta:
        model = MedicalRecordIndex
        fields = [
            "id",
            "record_number",
            "hospital",
            "patient",
            "patient_uhid",
            "patient_name",
            "encounter",
            "encounter_number",
            "admission",
            "admission_number",
            "department",
            "department_code",
            "department_name",
            "record_source_type",
            "record_status",
            "completeness_status",
            "discharge_tracking_status",
            "completeness_notes",
            "retention_policy",
            "retention_policy_code",
            "retention_until",
            "is_legal_hold",
            "legal_hold_reason",
            "legal_hold_set_at",
            "is_mlc",
            "mlc_number",
            "storage_location_label",
            "archived_at",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_patient_name(self, obj: MedicalRecordIndex) -> str:
        parts = [
            obj.patient.first_name or "",
            obj.patient.middle_name or "",
            obj.patient.last_name or "",
        ]
        return " ".join(p for p in parts if p).strip() or obj.patient.uhid


class MedicalRecordIndexCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    encounter_id = serializers.UUIDField(required=False, allow_null=True)
    admission_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    record_source_type = serializers.ChoiceField(
        choices=MrdRecordSourceType.choices, required=False
    )
    is_mlc = serializers.BooleanField(default=False)
    mlc_number = serializers.CharField(required=False, allow_blank=True, max_length=60)
    storage_location_label = serializers.CharField(
        required=False, allow_blank=True, max_length=120
    )
    completeness_notes = serializers.CharField(required=False, allow_blank=True)


class MrdDocumentRecordSerializer(serializers.ModelSerializer):
    classified_by_username = serializers.CharField(
        source="classified_by.username", read_only=True
    )

    class Meta:
        model = MrdDocumentRecord
        fields = [
            "id",
            "document_number",
            "record",
            "patient",
            "department",
            "document_category",
            "title",
            "classification_tags",
            "source_reference_type",
            "source_reference_id",
            "document_file_id",
            "storage_status",
            "original_filename",
            "mime_type",
            "file_size_bytes",
            "sha256_checksum",
            "is_confidential",
            "classified_by",
            "classified_by_username",
            "classified_at",
            "version",
            "created_at",
        ]
        read_only_fields = fields


class MrdDocumentCreateSerializer(serializers.Serializer):
    document_category = serializers.ChoiceField(choices=MrdDocumentCategory.choices)
    title = serializers.CharField(max_length=200)
    classification_tags = serializers.ListField(
        child=serializers.CharField(max_length=50),
        required=False,
        default=list,
    )
    source_reference_type = serializers.CharField(
        required=False, allow_blank=True, max_length=60
    )
    source_reference_id = serializers.UUIDField(required=False, allow_null=True)
    document_file_id = serializers.UUIDField(required=False, allow_null=True)
    is_confidential = serializers.BooleanField(default=False)

    def validate_title(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("title must be non-blank.")
        return clean


class MrdDocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField(required=True)
    document_category = serializers.ChoiceField(choices=MrdDocumentCategory.choices)
    title = serializers.CharField(max_length=200)
    classification_tags = serializers.CharField(required=False, allow_blank=True)
    is_confidential = serializers.BooleanField(default=False)
    sha256_checksum = serializers.CharField(
        required=False, allow_blank=True, max_length=64
    )

    def validate_title(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("title must be non-blank.")
        return clean


class MrdCompletenessCheckSerializer(serializers.ModelSerializer):
    checked_by_username = serializers.CharField(
        source="checked_by.username", read_only=True
    )

    class Meta:
        model = MrdCompletenessCheck
        fields = [
            "id",
            "check_number",
            "record",
            "patient",
            "decision",
            "checklist_snapshot",
            "missing_items",
            "deficiency_notes",
            "discharge_summary_present",
            "discharge_summary_finalized",
            "checked_by",
            "checked_by_username",
            "checked_at",
            "created_at",
        ]
        read_only_fields = fields


class MrdCompletenessCheckCreateSerializer(serializers.Serializer):
    deficiency_notes = serializers.CharField(required=False, allow_blank=True)
    override_decision = serializers.ChoiceField(
        choices=MrdCompletenessDecision.choices, required=False, allow_null=True
    )


class MrdRecordAmendmentSerializer(serializers.ModelSerializer):
    amended_by_username = serializers.CharField(
        source="amended_by.username", read_only=True
    )

    class Meta:
        model = MrdRecordAmendment
        fields = [
            "id",
            "amendment_number",
            "record",
            "patient",
            "version_number",
            "amendment_reason",
            "previous_snapshot",
            "new_snapshot",
            "emr_note_version",
            "amended_by",
            "amended_by_username",
            "amended_at",
            "created_at",
        ]
        read_only_fields = fields


class MrdRecordAmendmentCreateSerializer(serializers.Serializer):
    amendment_reason = serializers.CharField(min_length=3)
    storage_location_label = serializers.CharField(
        required=False, allow_blank=True, max_length=120
    )
    completeness_notes = serializers.CharField(required=False, allow_blank=True)
    is_mlc = serializers.BooleanField(required=False)
    mlc_number = serializers.CharField(required=False, allow_blank=True, max_length=60)
    emr_note_version_id = serializers.UUIDField(required=False, allow_null=True)

    def validate_amendment_reason(self, value: str) -> str:
        clean = value.strip()
        if len(clean) < 3:
            raise serializers.ValidationError("amendment_reason must be at least 3 characters.")
        return clean


class MrdRetentionActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=(
            ("assign_policy", "Assign Policy"),
            ("set_legal_hold", "Set Legal Hold"),
            ("release_legal_hold", "Release Legal Hold"),
            ("archive", "Archive"),
        )
    )
    retention_policy_id = serializers.UUIDField(required=False, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


class MrdRecordRequestSerializer(serializers.ModelSerializer):
    record_number = serializers.CharField(source="record.record_number", read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)

    class Meta:
        model = MrdRecordRequest
        fields = [
            "id",
            "request_number",
            "hospital",
            "record",
            "record_number",
            "patient",
            "patient_uhid",
            "department",
            "requester_user",
            "requester_name",
            "requester_type",
            "requested_scope",
            "justification",
            "consent_record",
            "identity_verified",
            "authority_verified",
            "status",
            "reviewed_by",
            "reviewed_at",
            "decision_notes",
            "released_by",
            "released_at",
            "release_notes",
            "export_count",
            "last_exported_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class MrdRecordRequestCreateSerializer(serializers.Serializer):
    record_id = serializers.UUIDField()
    requester_name = serializers.CharField(max_length=160)
    requester_type = serializers.ChoiceField(choices=MrdRequestPurpose.choices)
    requested_scope = serializers.ChoiceField(
        choices=MrdRequestScope.choices, default=MrdRequestScope.FULL_RECORD
    )
    justification = serializers.CharField(min_length=3)
    consent_record_id = serializers.UUIDField(required=False, allow_null=True)
    identity_verified = serializers.BooleanField(default=False)
    authority_verified = serializers.BooleanField(default=False)

    def validate_requester_name(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("requester_name must be non-blank.")
        return clean

    def validate_justification(self, value: str) -> str:
        clean = value.strip()
        if len(clean) < 3:
            raise serializers.ValidationError("justification must be at least 3 characters.")
        return clean


class MrdRecordRequestDecideSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=(("approve", "approve"), ("reject", "reject")))
    identity_verified = serializers.BooleanField(required=False)
    authority_verified = serializers.BooleanField(required=False)
    decision_notes = serializers.CharField(required=False, allow_blank=True)


class MrdRecordRequestReleaseSerializer(serializers.Serializer):
    identity_verified = serializers.BooleanField(required=False)
    authority_verified = serializers.BooleanField(required=False)
    release_notes = serializers.CharField(required=False, allow_blank=True)


class MrdAccessAuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor_user.username", read_only=True)
    record_number = serializers.CharField(
        source="record.record_number", read_only=True, default=None
    )
    patient_uhid = serializers.CharField(
        source="patient.uhid", read_only=True, default=None
    )

    class Meta:
        model = MrdAccessAuditLog
        fields = [
            "id",
            "record",
            "record_number",
            "patient",
            "patient_uhid",
            "actor_user",
            "actor_username",
            "actor_role_code",
            "workspace_slug",
            "access_type",
            "outcome",
            "details",
            "accessed_at",
        ]
        read_only_fields = fields


class MrdMortuaryClearanceSerializer(serializers.ModelSerializer):
    record_number = serializers.CharField(source="record.record_number", read_only=True)
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True)

    class Meta:
        model = MrdMortuaryClearance
        fields = [
            "id",
            "clearance_number",
            "hospital",
            "record",
            "record_number",
            "patient",
            "patient_uhid",
            "encounter",
            "admission",
            "emergency_visit",
            "clearance_status",
            "blocking_reasons",
            "death_documentation_verified",
            "identity_verified",
            "mlc_clearance_verified",
            "clearance_notes",
            "cleared_by",
            "cleared_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class MrdMortuaryClearanceCreateSerializer(serializers.Serializer):
    record_id = serializers.UUIDField()
    emergency_visit_id = serializers.UUIDField(required=False, allow_null=True)
    mlc_clearance_verified = serializers.BooleanField(default=False)
    clearance_notes = serializers.CharField(required=False, allow_blank=True)


class MrdMortuaryClearanceDecideSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(
        choices=(("clear", "clear"), ("block", "block"), ("revoke", "revoke"))
    )
    mlc_clearance_verified = serializers.BooleanField(required=False)
    clearance_notes = serializers.CharField(required=False, allow_blank=True)


class MedicalRecordDetailSerializer(serializers.Serializer):
    record = MedicalRecordIndexSerializer()
    patient_summary = serializers.DictField()
    merge_lineage = serializers.ListField(child=serializers.DictField())
    clinical_summary = serializers.DictField()
    documents = MrdDocumentRecordSerializer(many=True)
    latest_completeness_check = MrdCompletenessCheckSerializer(allow_null=True)
    amendments = MrdRecordAmendmentSerializer(many=True)
    mortuary_clearance = MrdMortuaryClearanceSerializer(allow_null=True)
    pending_dependencies = serializers.ListField(child=serializers.CharField())


class MrdRecordExportSerializer(serializers.Serializer):
    request = MrdRecordRequestSerializer()
    record = MedicalRecordIndexSerializer()
    patient_summary = serializers.DictField()
    clinical_summary = serializers.DictField()
    documents = MrdDocumentRecordSerializer(many=True)
    amendments = MrdRecordAmendmentSerializer(many=True)
    exported_at = serializers.DateTimeField()
    completeness_status = serializers.ChoiceField(choices=MrdCompletenessStatus.choices)
    discharge_tracking_status = serializers.ChoiceField(
        choices=DischargeTrackingStatus.choices
    )
    record_status = serializers.ChoiceField(choices=MrdRecordStatus.choices)
