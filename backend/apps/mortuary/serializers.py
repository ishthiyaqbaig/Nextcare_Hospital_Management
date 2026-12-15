from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.patients.models import Patient

from .models import (
    AuthorizedContact,
    MortuaryDocumentReference,
    MortuaryRecord,
    MortuaryTransfer,
    PersonalBelonging,
    PreservationInspection,
    ReleaseRequest,
    StorageAllocation,
    StorageUnit,
)


class MortuaryPatientLookupSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    approximate_age = serializers.IntegerField(source="age_years_estimate", allow_null=True)
    sex = serializers.CharField(source="sex_at_registration", allow_null=True)

    class Meta:
        model = Patient
        fields = ["id", "uhid", "full_name", "date_of_birth", "approximate_age", "sex", "identity_status"]

    def get_full_name(self, obj) -> str:
        parts = (obj.first_name, obj.middle_name, obj.last_name)
        return " ".join(part for part in parts if part).strip() or obj.uhid


class MortuaryRecordSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source="patient.uhid", read_only=True, default=None)
    active_storage_code = serializers.SerializerMethodField()
    mrd_clearance = serializers.SerializerMethodField()

    class Meta:
        model = MortuaryRecord
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "hospital"]

    def get_active_storage_code(self, obj) -> str | None:
        allocation = obj.storage_allocations.filter(is_active=True).select_related("storage_unit").first()
        return allocation.storage_unit.code if allocation else None

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_mrd_clearance(self, obj):
        if not obj.patient_id:
            return {"status": "external_identity_review_required", "is_cleared": False}
        from apps.medical_records.contracts import (
            get_mrd_clearance_for_patient_or_encounter,
        )

        clearance = get_mrd_clearance_for_patient_or_encounter(
            patient_id=obj.patient_id,
            admission_id=obj.admission_id,
            encounter_id=obj.source_encounter_id,
        )
        return {
            "status": clearance["clearance_status"],
            "is_cleared": clearance["is_cleared"],
            "blocking_reasons": clearance["blocking_reasons"],
        }

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        grant = getattr(request, "active_grant", None) if request else None
        role_code = grant.user_role.role.code if grant else ""
        if role_code not in ("R-01", "R-02", "R-15"):
            for field in ("case_reference", "responsible_authority", "restriction_details"):
                data.pop(field, None)
        return data


class MortuaryRecordCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MortuaryRecord
        fields = [
            "patient", "admission", "external_identity_name", "external_identity_reference",
            "date_of_birth_snapshot", "age_years_snapshot", "gender_snapshot",
            "source_facility", "received_at", "transferred_by_reference", "identification_tag",
            "identification_status", "identification_remarks", "case_status", "case_reference",
            "responsible_authority", "restriction_details", "remarks",
        ]

    def validate(self, attrs):
        patient = attrs.get("patient")
        if not patient and not attrs.get("external_identity_name", "").strip():
            raise serializers.ValidationError({"external_identity_name": "Required for an external deceased registration."})
        if patient and attrs.get("external_identity_name"):
            raise serializers.ValidationError({"external_identity_name": "Use the canonical patient identity for linked records."})
        admission = attrs.get("admission")
        if admission and (not patient or admission.patient_id != patient.id):
            raise serializers.ValidationError({"admission": "Admission must belong to the selected patient."})
        if attrs.get("case_status") in ("restricted", "awaiting_clearance", "authority_hold") and not attrs.get("case_reference", "").strip():
            raise serializers.ValidationError({"case_reference": "Restricted cases require an authority or case reference."})
        if attrs.get("case_status") == "cleared":
            raise serializers.ValidationError({"case_status": "A record cannot be registered as cleared; clearance requires a separately verified authority document."})
        return attrs


class StorageUnitSerializer(serializers.ModelSerializer):
    occupied_count = serializers.SerializerMethodField()

    class Meta:
        model = StorageUnit
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "hospital"]

    @extend_schema_field(OpenApiTypes.INT)
    def get_occupied_count(self, obj):
        return obj.allocations.filter(is_active=True).count()


class StorageAllocationSerializer(serializers.ModelSerializer):
    storage_unit_code = serializers.CharField(source="storage_unit.code", read_only=True)

    class Meta:
        model = StorageAllocation
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "record", "storage_unit", "allocated_at", "allocated_by", "released_at", "released_by", "release_reason", "is_active"]


class PreservationInspectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PreservationInspection
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "inspected_by"]

    def validate(self, attrs):
        if attrs.get("reading_source", "manual") == "sensor":
            raise serializers.ValidationError({"reading_source": "No connected sensor integration is configured; enter an authorized manual reading."})
        if attrs.get("result") in (PreservationInspection.Result.ALERT, PreservationInspection.Result.FAILED) and not attrs.get("corrective_action", "").strip():
            raise serializers.ValidationError({"corrective_action": "Required for alert or failed inspection results."})
        return attrs


class PersonalBelongingSerializer(serializers.ModelSerializer):
    class Meta:
        model = PersonalBelonging
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "received_by"]


class AuthorizedContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuthorizedContact
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "verified_at", "verified_by", "authorization_status"]


class ContactDecisionSerializer(serializers.Serializer):
    authorization_status = serializers.ChoiceField(choices=["authorized", "rejected", "revoked"])
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ExternalDeathVerificationSerializer(serializers.Serializer):
    verification_status = serializers.ChoiceField(choices=["verified", "rejected", "additional_documentation"])
    death_at = serializers.DateTimeField()
    death_location = serializers.CharField(required=False, allow_blank=True, max_length=160)
    death_declaration_reference = serializers.CharField(max_length=100)
    declaring_professional_reference = serializers.CharField(max_length=100)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class StorageUnitStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["available", "reserved", "maintenance", "unavailable"])
    maintenance_notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class MortuaryDocumentReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = MortuaryDocumentReference
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "verified_by", "verified_at"]

    def validate(self, attrs):
        if not attrs.get("external_document_file_id"):
            raise serializers.ValidationError({"external_document_file_id": "A secure document-file reference is required. Binary uploads are not supported until the secure document service is integrated."})
        return attrs


class DocumentDecisionSerializer(serializers.Serializer):
    verification_status = serializers.ChoiceField(choices=["verified", "rejected", "expired"])
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ReleaseRequestCreateSerializer(serializers.Serializer):
    recipient_contact_id = serializers.UUIDField()
    recipient_identity_reference = serializers.CharField(required=False, allow_blank=True, max_length=100)


class ReleaseRequestSerializer(serializers.ModelSerializer):
    mortuary_number = serializers.CharField(source="record.mortuary_number", read_only=True)
    recipient_name = serializers.CharField(source="recipient_contact.full_name", read_only=True)

    class Meta:
        model = ReleaseRequest
        fields = "__all__"


class ReleaseDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "reject", "hold"])
    reason = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ReleaseHandoverSerializer(serializers.Serializer):
    witness_reference = serializers.CharField(required=False, allow_blank=True, max_length=120)
    acknowledgement = serializers.CharField(max_length=2000)


class MortuaryTransferCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MortuaryTransfer
        fields = ["destination", "reason", "authorization_reference", "receiving_authority"]


class MortuaryTransferSerializer(serializers.ModelSerializer):
    class Meta:
        model = MortuaryTransfer
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "record", "transfer_reference", "transferred_at", "responsible_staff", "handover_acknowledgement", "status"]


class TransferCompleteSerializer(serializers.Serializer):
    handover_acknowledgement = serializers.CharField(max_length=2000)
    receiving_authority = serializers.CharField(required=False, allow_blank=True, max_length=180)


class DisposalSerializer(serializers.Serializer):
    authorization_reference = serializers.CharField(max_length=120)
    responsible_authority = serializers.CharField(max_length=180)
    handover_acknowledgement = serializers.CharField(max_length=2000)
