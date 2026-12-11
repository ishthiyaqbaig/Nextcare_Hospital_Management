from typing import Any

from rest_framework import serializers

from .models import (
    AllergyStatus,
    ClinicalDiagnosis,
    ClinicalNote,
    ClinicalNoteVersion,
    DiagnosisStatus,
    DiagnosisType,
    NoteType,
    PatientAllergy,
)

FORBIDDEN_INPUT_KEYS = frozenset(
    {
        "id",
        "recorded_by",
        "recorded_by_id",
        "verified_by",
        "verified_by_id",
        "recorded_at",
        "created_by",
        "created_by_id",
        "finalized_by",
        "finalized_by_id",
        "finalized_at",
        "current_version",
        "version",
        "version_number",
        "supersedes_version",
        "supersedes_version_id",
        "approval_status",
        "created_at",
        "updated_at",
    }
)


def _display_user_name(user) -> str:
    if user is None:
        return ""
    full = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}".strip()
    return full or getattr(user, "username", "") or str(user.id)


def _reject_forbidden_keys(raw_data: Any) -> None:
    if not isinstance(raw_data, dict):
        return
    blocked = sorted(FORBIDDEN_INPUT_KEYS.intersection(raw_data.keys()))
    if blocked:
        raise serializers.ValidationError(
            {
                key: [f"Server-controlled field '{key}' cannot be supplied by client."]
                for key in blocked
            }
        )


def _validate_note_content(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or not value:
        raise serializers.ValidationError(
            "Clinical note content must be a non-empty JSON object."
        )
    has_text = False
    for key, item in value.items():
        if not isinstance(key, str) or not key.strip():
            raise serializers.ValidationError(
                "Clinical note content keys must be non-blank strings."
            )
        if (isinstance(item, str) and item.strip()) or (
            isinstance(item, (list, dict)) and item
        ):
            has_text = True
    if not has_text:
        raise serializers.ValidationError(
            "Clinical note content must contain at least one non-blank clinical entry."
        )
    return value


class PatientAllergySerializer(serializers.ModelSerializer):
    patient_id = serializers.UUIDField(read_only=True)
    encounter_id = serializers.UUIDField(read_only=True, allow_null=True)
    recorded_by_id = serializers.UUIDField(read_only=True)
    recorded_by_name = serializers.SerializerMethodField()
    verified_by_id = serializers.UUIDField(read_only=True, allow_null=True)
    verified_by_name = serializers.SerializerMethodField()

    class Meta:
        model = PatientAllergy
        fields = [
            "id",
            "patient_id",
            "encounter_id",
            "substance",
            "reaction",
            "severity",
            "status",
            "onset_date",
            "recorded_by_id",
            "recorded_by_name",
            "verified_by_id",
            "verified_by_name",
            "created_at",
            "updated_at",
        ]

    def get_recorded_by_name(self, obj: PatientAllergy) -> str:
        return _display_user_name(obj.recorded_by)

    def get_verified_by_name(self, obj: PatientAllergy) -> str | None:
        return _display_user_name(obj.verified_by) if obj.verified_by_id else None


class PatientAllergyCreateSerializer(serializers.Serializer):
    encounter_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    substance = serializers.CharField(
        max_length=160, allow_blank=False, trim_whitespace=True
    )
    reaction = serializers.CharField(
        max_length=240,
        required=False,
        allow_blank=True,
        allow_null=True,
        default=None,
        trim_whitespace=True,
    )
    severity = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        allow_null=True,
        default=None,
        trim_whitespace=True,
    )
    status = serializers.ChoiceField(
        choices=AllergyStatus.choices, required=False, default=AllergyStatus.ACTIVE
    )
    onset_date = serializers.DateField(required=False, allow_null=True, default=None)

    def validate_substance(self, value: str) -> str:
        clean = (value or "").strip()
        if not clean:
            raise serializers.ValidationError("Allergy substance cannot be blank.")
        return clean

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        _reject_forbidden_keys(self.initial_data)
        if attrs.get("reaction") == "":
            attrs["reaction"] = None
        if attrs.get("severity") == "":
            attrs["severity"] = None
        return attrs


class ClinicalDiagnosisSerializer(serializers.ModelSerializer):
    encounter_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    recorded_by_id = serializers.UUIDField(read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ClinicalDiagnosis
        fields = [
            "id",
            "encounter_id",
            "patient_id",
            "code_system",
            "diagnosis_code",
            "diagnosis_text",
            "diagnosis_type",
            "is_primary",
            "status",
            "recorded_by_id",
            "recorded_by_name",
            "recorded_at",
            "created_at",
            "updated_at",
        ]

    def get_recorded_by_name(self, obj: ClinicalDiagnosis) -> str:
        return _display_user_name(obj.recorded_by)


class ClinicalDiagnosisCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    code_system = serializers.CharField(
        max_length=30,
        required=False,
        allow_blank=True,
        allow_null=True,
        default=None,
        trim_whitespace=True,
    )
    diagnosis_code = serializers.CharField(
        max_length=40,
        required=False,
        allow_blank=True,
        allow_null=True,
        default=None,
        trim_whitespace=True,
    )
    diagnosis_text = serializers.CharField(
        max_length=300, allow_blank=False, trim_whitespace=True
    )
    diagnosis_type = serializers.ChoiceField(
        choices=DiagnosisType.choices, required=False, default=DiagnosisType.PROVISIONAL
    )
    is_primary = serializers.BooleanField(required=False, default=False)
    status = serializers.ChoiceField(
        choices=DiagnosisStatus.choices, required=False, default=DiagnosisStatus.ACTIVE
    )

    def validate_diagnosis_text(self, value: str) -> str:
        clean = (value or "").strip()
        if not clean:
            raise serializers.ValidationError("Diagnosis text cannot be blank.")
        return clean

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        _reject_forbidden_keys(self.initial_data)
        if attrs.get("code_system") == "":
            attrs["code_system"] = None
        if attrs.get("diagnosis_code") == "":
            attrs["diagnosis_code"] = None
        return attrs


class ClinicalNoteVersionSerializer(serializers.ModelSerializer):
    clinical_note_id = serializers.UUIDField(read_only=True)
    author_id = serializers.UUIDField(read_only=True)
    author_name = serializers.SerializerMethodField()
    supersedes_version_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = ClinicalNoteVersion
        fields = [
            "id",
            "clinical_note_id",
            "version_number",
            "content",
            "amendment_reason",
            "author_id",
            "author_name",
            "recorded_at",
            "supersedes_version_id",
            "approval_status",
            "created_at",
        ]

    def get_author_name(self, obj: ClinicalNoteVersion) -> str:
        return _display_user_name(obj.author)


class ClinicalNoteSerializer(serializers.ModelSerializer):
    encounter_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    created_by_id = serializers.UUIDField(read_only=True)
    created_by_name = serializers.SerializerMethodField()
    finalized_by_id = serializers.UUIDField(read_only=True, allow_null=True)
    finalized_by_name = serializers.SerializerMethodField()
    versions = ClinicalNoteVersionSerializer(many=True, read_only=True)
    latest_content = serializers.SerializerMethodField()

    class Meta:
        model = ClinicalNote
        fields = [
            "id",
            "encounter_id",
            "patient_id",
            "note_type",
            "note_status",
            "current_version",
            "version",
            "created_by_id",
            "created_by_name",
            "finalized_by_id",
            "finalized_by_name",
            "finalized_at",
            "latest_content",
            "versions",
            "created_at",
            "updated_at",
        ]

    def get_created_by_name(self, obj: ClinicalNote) -> str:
        return _display_user_name(obj.created_by)

    def get_finalized_by_name(self, obj: ClinicalNote) -> str | None:
        return _display_user_name(obj.finalized_by) if obj.finalized_by_id else None

    def get_latest_content(self, obj: ClinicalNote) -> dict[str, Any] | None:
        versions = list(obj.versions.all())
        if not versions:
            return None
        versions.sort(key=lambda v: v.version_number)
        return versions[-1].content


class ClinicalNoteCreateSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    note_type = serializers.ChoiceField(
        choices=[
            (NoteType.CONSULTATION, NoteType.CONSULTATION.label),
            (NoteType.PROGRESS, NoteType.PROGRESS.label),
            (NoteType.DISCHARGE, NoteType.DISCHARGE.label),
        ],
        required=False,
        default=NoteType.CONSULTATION,
    )
    note_status = serializers.ChoiceField(
        choices=[("draft", "Draft"), ("final", "Final")],
        required=False,
        default="final",
    )
    content = serializers.DictField(child=serializers.JSONField())

    def validate_content(self, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_note_content(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        _reject_forbidden_keys(self.initial_data)
        return attrs


class ClinicalNoteAmendSerializer(serializers.Serializer):
    content = serializers.DictField(child=serializers.JSONField())
    amendment_reason = serializers.CharField(
        max_length=1000, allow_blank=False, trim_whitespace=True
    )
    expected_version = serializers.IntegerField(
        min_value=1, required=False, allow_null=True, default=None
    )

    def validate_content(self, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_note_content(value)

    def validate_amendment_reason(self, value: str) -> str:
        clean = (value or "").strip()
        if not clean:
            raise serializers.ValidationError("amendment_reason is required.")
        return clean

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        _reject_forbidden_keys(self.initial_data)
        return attrs


class ClinicalNoteFinalizeSerializer(serializers.Serializer):
    expected_version = serializers.IntegerField(
        min_value=1, required=False, allow_null=True, default=None
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        _reject_forbidden_keys(self.initial_data)
        return attrs


class EmrIntegrationFeedSerializer(serializers.Serializer):
    integration_status = serializers.CharField()
    dependency = serializers.CharField(allow_null=True)
    items = serializers.ListField(child=serializers.DictField())


class EmrLaboratoryReportSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    report_number = serializers.CharField()
    order_number = serializers.CharField()
    encounter_id = serializers.UUIDField(allow_null=True)
    status = serializers.CharField()
    released_at = serializers.DateTimeField()
    results = serializers.ListField(child=serializers.DictField())


class EmrTimelineEncounterSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    encounter_number = serializers.CharField()
    patient_id = serializers.UUIDField()
    uhid = serializers.CharField()
    patient_name = serializers.CharField()
    doctor_id = serializers.UUIDField(allow_null=True)
    doctor_name = serializers.CharField(allow_null=True)
    department_id = serializers.UUIDField()
    department_code = serializers.CharField()
    department_name = serializers.CharField()
    consultation_service_code = serializers.CharField(allow_null=True)
    consultation_service_name = serializers.CharField(allow_null=True)
    consultation_service_snapshot_status = serializers.CharField()
    visit_type = serializers.CharField()
    status = serializers.CharField()
    reason = serializers.CharField()
    follow_up = serializers.CharField()
    started_at = serializers.DateTimeField(allow_null=True)
    completed_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    diagnoses = ClinicalDiagnosisSerializer(many=True)
    clinical_notes = ClinicalNoteSerializer(many=True)


class EmrPatientTimelineSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()
    uhid = serializers.CharField()
    patient_name = serializers.CharField()
    identity_status = serializers.CharField()
    has_active_allergies = serializers.BooleanField()
    allergies = PatientAllergySerializer(many=True)
    encounters = EmrTimelineEncounterSerializer(many=True)
    nursing_integration = EmrIntegrationFeedSerializer()
    prescription_integration = EmrIntegrationFeedSerializer()
    radiology_integration = EmrIntegrationFeedSerializer()
    laboratory_integration = EmrIntegrationFeedSerializer()
    opd_documents_integration = EmrIntegrationFeedSerializer()
    follow_up_history = serializers.ListField(child=serializers.DictField())
    referrals = serializers.ListField(child=serializers.DictField())
    admission_recommendations = serializers.ListField(child=serializers.DictField())
    medical_certificates = serializers.ListField(child=serializers.DictField())
