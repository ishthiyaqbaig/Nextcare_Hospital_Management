import csv
import uuid

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.administration.models import HospitalProfile
from apps.audit.models import AuditEvent
from apps.common.audit import record_audit_event
from apps.iam.models import PermissionAction
from apps.medical_records.contracts import get_mrd_clearance_for_patient_or_encounter
from apps.notifications.models import NotificationPriority
from apps.notifications.services import notify_scoped_recipients

from .models import (
    IdentificationStatus,
    MortuaryRecord,
    MortuaryRecordStatus,
    MortuaryTransfer,
    PreservationInspection,
    ReleaseRequest,
    RestrictedCaseStatus,
    StorageAllocation,
    StorageUnit,
    StorageUnitStatus,
)


def hospital_for_request(request):
    hospital = HospitalProfile.objects.filter(
        hospital_code=getattr(settings, "NEXTCARE_HOSPITAL_CODE", "LKSH"), is_active=True
    ).first()
    if hospital is None:
        raise ValidationError("No active hospital profile is configured for mortuary operations.")
    return hospital


def records_for_request(request):
    return MortuaryRecord.objects.filter(hospital=hospital_for_request(request)).select_related(
        "patient", "admission", "received_by", "identification_verified_by"
    )


def get_record(request, record_id):
    try:
        return records_for_request(request).get(id=record_id)
    except (MortuaryRecord.DoesNotExist, ValueError) as exc:
        raise NotFound("Mortuary record was not found.") from exc


def audit(request, *, action, resource_type, resource_id=None, before=None, after=None, reason="", actor_user=None):
    record_audit_event(
        request=request,
        actor_user=actor_user,
        action=action,
        module_code="FR-MOR",
        resource_type=resource_type,
        resource_id=resource_id,
        before_snapshot=before,
        after_snapshot=after,
        reason=reason,
    )


def alert_operations(request, *, event_key, event_type, title, message, resource_type, resource_id, priority=NotificationPriority.NORMAL):
    try:
        notify_scoped_recipients(
            workspace_slug="facilities",
            event_type=event_type,
            event_key=event_key,
            title=title,
            message=message,
            resource_type=resource_type,
            resource_id=resource_id,
            module_code="FR-MOR",
            role_codes=("R-01", "R-02", "R-04", "R-13"),
            required_permission=("FR-MOR", "records", PermissionAction.VIEW),
            priority=priority,
            action_path="/portal/facilities",
            created_by=request.user,
        )
    except ValueError:
        # Notification delivery is supplementary; the domain transaction remains authoritative.
        return


def register_record(request, validated_data):
    hospital = hospital_for_request(request)
    patient = validated_data.get("patient")
    if patient:
        if patient.hospital_id != hospital.id:
            raise ValidationError({"patient": "Patient belongs to a different hospital."})
        if patient.merged_into_patient_id:
            raise ValidationError({"patient": "Use the canonical patient identity after an identity merge."})
        validated_data["patient_name_snapshot"] = " ".join(
            part for part in (patient.first_name, patient.middle_name, patient.last_name) if part
        )
        validated_data["hospital_number_snapshot"] = patient.uhid
        validated_data["date_of_birth_snapshot"] = patient.date_of_birth or validated_data.get("date_of_birth_snapshot")
        validated_data["age_years_snapshot"] = patient.age_years_estimate or validated_data.get("age_years_snapshot")
        validated_data["gender_snapshot"] = patient.gender_identity or patient.sex_at_registration or validated_data.get("gender_snapshot", "")
    now = timezone.now()
    record = MortuaryRecord.objects.create(
        **validated_data,
        hospital=hospital,
        mortuary_number=f"MOR-{now:%Y%m%d}-{uuid.uuid4().hex[:8].upper()}",
        received_by=request.user,
        created_by=request.user,
    )
    audit(
        request,
        action="mortuary.record_registered",
        resource_type="MortuaryRecord",
        resource_id=record.id,
        after={"mortuary_number": record.mortuary_number, "patient_id": str(record.patient_id) if record.patient_id else None, "status": record.status},
    )
    alert_operations(
        request,
        event_key=f"mor.admitted:{record.id}",
        event_type="mor.admitted",
        title="Mortuary admission received",
        message="A new mortuary admission requires operational review.",
        resource_type="MortuaryRecord",
        resource_id=record.id,
    )
    return record


@transaction.atomic
def create_expired_er_handover(*, visit, actor_user):
    """Idempotently register an ER expired disposition without bypassing later MRD release clearance."""
    from apps.patients.models import IdentityStatus

    if visit.disposition_type != "expired" or visit.patient_id is None:
        raise ValidationError("A linked patient and completed expired ER disposition are required.")
    if visit.patient.merged_into_patient_id is not None:
        raise ValidationError({"patient": "Resolve patient identity to the canonical record before mortuary handover."})
    if visit.patient.identity_status != IdentityStatus.VERIFIED:
        raise ValidationError({"patient": "Verified patient identity is required before mortuary handover."})

    number = f"ER-{visit.id.hex}"
    record, created = MortuaryRecord.objects.get_or_create(
        source_emergency_visit_id=visit.id,
        defaults={
            "hospital": visit.hospital,
            "mortuary_number": number,
            "patient": visit.patient,
            "admission": visit.admitted_admission,
            "source_encounter_id": visit.encounter_id,
            "patient_name_snapshot": " ".join(
                part for part in (
                    visit.patient.first_name,
                    visit.patient.middle_name,
                    visit.patient.last_name,
                ) if part
            ),
            "hospital_number_snapshot": visit.patient.uhid,
            "date_of_birth_snapshot": visit.patient.date_of_birth,
            "age_years_snapshot": visit.patient.age_years_estimate,
            "gender_snapshot": visit.patient.gender_identity or visit.patient.sex_at_registration or "",
            "death_at": visit.disposition_decided_at,
            "death_location": visit.department.name,
            "death_declaration_reference": visit.visit_number,
            "source_facility": visit.hospital.name,
            "received_at": visit.disposition_decided_at,
            "transferred_by_reference": visit.visit_number,
            "identification_tag": number,
            "received_by": actor_user,
            "created_by": actor_user,
        },
    )
    if not created and (
        record.patient_id != visit.patient_id
        or record.source_encounter_id != visit.encounter_id
        or record.hospital_id != visit.hospital_id
    ):
        raise ValidationError("Existing mortuary handover does not match the ER visit identity.")
    if created:
        audit(
            None,
            action="mortuary.er_expired_handover_received",
            resource_type="MortuaryRecord",
            resource_id=record.id,
            after={
                "source_emergency_visit_id": str(visit.id),
                "source_encounter_id": str(visit.encounter_id),
                "mortuary_number": record.mortuary_number,
            },
            actor_user=actor_user,
        )
    return record


def verify_identification(request, record, *, status, remarks):
    if status not in IdentificationStatus.values:
        raise ValidationError({"status": "Unsupported identification status."})
    before = {"identification_status": record.identification_status}
    record.identification_status = status
    record.identification_remarks = remarks.strip()
    if status == IdentificationStatus.IDENTIFIED:
        record.identification_verified_at = timezone.now()
        record.identification_verified_by = request.user
    else:
        record.identification_verified_at = None
        record.identification_verified_by = None
    record.save(update_fields=["identification_status", "identification_remarks", "identification_verified_at", "identification_verified_by", "updated_at"])
    audit(request, action="mortuary.identification_updated", resource_type="MortuaryRecord", resource_id=record.id, before=before, after={"identification_status": status})
    return record


def refresh_storage_status(unit):
    if unit.status in (StorageUnitStatus.MAINTENANCE, StorageUnitStatus.UNAVAILABLE, StorageUnitStatus.RESERVED):
        return
    count = unit.allocations.filter(is_active=True).count()
    unit.status = StorageUnitStatus.OCCUPIED if count else StorageUnitStatus.AVAILABLE
    unit.save(update_fields=["status", "updated_at"])


@transaction.atomic
def allocate_storage(request, record, *, storage_unit_id):
    record = MortuaryRecord.objects.select_for_update().get(pk=record.pk)
    unit = StorageUnit.objects.select_for_update().filter(
        hospital=record.hospital, is_active=True
    ).filter(pk=storage_unit_id).first()
    if unit is None:
        raise NotFound("Active mortuary storage unit was not found.")
    if record.status in (MortuaryRecordStatus.RELEASED, MortuaryRecordStatus.TRANSFERRED, MortuaryRecordStatus.DISPOSED):
        raise ValidationError({"record": "Closed mortuary records cannot be allocated."})
    current = StorageAllocation.objects.filter(record=record, is_active=True).first()
    if current and current.storage_unit_id == unit.id:
        raise ValidationError({"storage_unit_id": "This record already occupies the selected unit."})
    if unit.status in (StorageUnitStatus.MAINTENANCE, StorageUnitStatus.UNAVAILABLE, StorageUnitStatus.RESERVED):
        raise ValidationError({"storage_unit_id": f"Storage unit is {unit.get_status_display().lower()}."})
    occupied = unit.allocations.filter(is_active=True).count()
    if occupied >= unit.capacity:
        raise ValidationError({"storage_unit_id": "Storage unit has no remaining capacity."})

    now = timezone.now()
    if current:
        previous_unit = current.storage_unit
        current.is_active = False
        current.released_at = now
        current.released_by = request.user
        current.release_reason = f"Reassigned to {unit.code}"
        current.save(update_fields=["is_active", "released_at", "released_by", "release_reason", "updated_at"])
        refresh_storage_status(previous_unit)
    allocation = StorageAllocation.objects.create(record=record, storage_unit=unit, allocated_at=now, allocated_by=request.user)
    record.status = MortuaryRecordStatus.IN_STORAGE
    record.save(update_fields=["status", "updated_at"])
    refresh_storage_status(unit)
    audit(request, action="mortuary.storage_allocated", resource_type="StorageAllocation", resource_id=allocation.id, after={"record_id": str(record.id), "storage_unit_id": str(unit.id)})
    return allocation


def add_inspection(request, validated_data):
    record = validated_data["record"]
    unit = validated_data["storage_unit"]
    if record.hospital_id != hospital_for_request(request).id or unit.hospital_id != record.hospital_id:
        raise ValidationError({"storage_unit": "Inspection entities must belong to this hospital."})
    if not StorageAllocation.objects.filter(record=record, storage_unit=unit, is_active=True).exists():
        raise ValidationError({"storage_unit": "Inspection must reference the record's active storage allocation."})
    inspection = PreservationInspection.objects.create(**validated_data, inspected_by=request.user)
    audit(request, action="mortuary.preservation_inspected", resource_type="PreservationInspection", resource_id=inspection.id, after={"record_id": str(record.id), "result": inspection.result, "reading_source": inspection.reading_source})
    if inspection.result in (PreservationInspection.Result.ALERT, PreservationInspection.Result.FAILED):
        alert_operations(request, event_key=f"mor.inspection:{inspection.id}", event_type="mor.alert", title="Mortuary preservation alert", message="A storage condition inspection requires corrective action.", resource_type="PreservationInspection", resource_id=inspection.id, priority=NotificationPriority.HIGH)
    return inspection


def release_blockers(record):
    blockers = []
    if record.status in (MortuaryRecordStatus.RELEASED, MortuaryRecordStatus.TRANSFERRED, MortuaryRecordStatus.DISPOSED):
        blockers.append("RECORD_ALREADY_CLOSED")
    if record.identification_status != IdentificationStatus.IDENTIFIED or not record.identification_verified_at:
        blockers.append("IDENTITY_NOT_VERIFIED")
    if record.case_status == RestrictedCaseStatus.AUTHORITY_HOLD:
        blockers.append("AUTHORITY_HOLD_ACTIVE")
    elif record.case_status in (RestrictedCaseStatus.RESTRICTED, RestrictedCaseStatus.AWAITING_CLEARANCE):
        if record.patient_id:
            clearance = get_mrd_clearance_for_patient_or_encounter(patient_id=record.patient_id, admission_id=record.admission_id, encounter_id=record.source_encounter_id)
            if not clearance["is_cleared"]:
                blockers.extend(clearance["blocking_reasons"] or ["MRD_CLEARANCE_PENDING"])
        if record.case_status != RestrictedCaseStatus.CLEARED:
            blockers.append("RESTRICTED_CASE_NOT_CLEARED")
    if record.patient_id:
        clearance = get_mrd_clearance_for_patient_or_encounter(patient_id=record.patient_id, admission_id=record.admission_id, encounter_id=record.source_encounter_id)
        if not clearance["is_cleared"]:
            blockers.extend(clearance["blocking_reasons"] or ["MRD_CLEARANCE_PENDING"])
    required_docs = {"release_authorization"}
    if not record.patient_id:
        if record.external_death_verification_status != "verified":
            blockers.append("EXTERNAL_DEATH_DECLARATION_NOT_VERIFIED")
        required_docs.update({"death_declaration", "identity_verification"})
    verified_docs = set(record.documents.filter(verification_status="verified").values_list("document_type", flat=True))
    missing = sorted(required_docs - verified_docs)
    if missing:
        blockers.extend(f"DOCUMENT_{item.upper()}_NOT_VERIFIED" for item in missing)
    return list(dict.fromkeys(blockers))


def transfer_blockers(record):
    blockers = []
    if record.status in (MortuaryRecordStatus.RELEASED, MortuaryRecordStatus.TRANSFERRED, MortuaryRecordStatus.DISPOSED):
        blockers.append("RECORD_ALREADY_CLOSED")
    if record.identification_status != IdentificationStatus.IDENTIFIED or not record.identification_verified_at:
        blockers.append("IDENTITY_NOT_VERIFIED")
    if record.case_status == RestrictedCaseStatus.AUTHORITY_HOLD:
        blockers.append("AUTHORITY_HOLD_ACTIVE")
    elif record.case_status in (RestrictedCaseStatus.RESTRICTED, RestrictedCaseStatus.AWAITING_CLEARANCE):
        blockers.append("RESTRICTED_CASE_NOT_CLEARED")
    if record.patient_id:
        clearance = get_mrd_clearance_for_patient_or_encounter(patient_id=record.patient_id, admission_id=record.admission_id, encounter_id=record.source_encounter_id)
        if not clearance["is_cleared"]:
            blockers.extend(clearance["blocking_reasons"] or ["MRD_CLEARANCE_PENDING"])
    else:
        if record.external_death_verification_status != "verified":
            blockers.append("EXTERNAL_DEATH_DECLARATION_NOT_VERIFIED")
        required_docs = {"death_declaration", "identity_verification"}
        verified_docs = set(record.documents.filter(verification_status="verified").values_list("document_type", flat=True))
        blockers.extend(f"DOCUMENT_{item.upper()}_NOT_VERIFIED" for item in sorted(required_docs - verified_docs))
    if not record.documents.filter(document_type="transfer_authorization", verification_status="verified").exists():
        blockers.append("TRANSFER_AUTHORIZATION_NOT_VERIFIED")
    return list(dict.fromkeys(blockers))


@transaction.atomic
def decide_release_request(request, release_request, *, decision, reason):
    release_request = ReleaseRequest.objects.select_for_update().select_related("record", "recipient_contact").get(pk=release_request.pk)
    if release_request.status != ReleaseRequest.Status.PENDING:
        raise ValidationError({"status": "Only pending release requests can be decided."})
    before = {"status": release_request.status}
    if decision == "approve":
        if release_request.requested_by_id == request.user.id:
            raise ValidationError({"decision": "A release requester cannot approve their own request."})
        blockers = release_blockers(release_request.record)
        if release_request.recipient_contact.authorization_status != "authorized":
            blockers.append("RECIPIENT_NOT_AUTHORIZED")
        if not release_request.recipient_identity_reference.strip():
            blockers.append("RECIPIENT_IDENTITY_REFERENCE_MISSING")
        elif release_request.recipient_contact.identity_document_reference and release_request.recipient_identity_reference.strip() != release_request.recipient_contact.identity_document_reference:
            blockers.append("RECIPIENT_IDENTITY_REFERENCE_MISMATCH")
        if blockers:
            raise ValidationError({"release_blockers": blockers})
        release_request.status = ReleaseRequest.Status.APPROVED
    elif decision == "reject":
        if not reason.strip():
            raise ValidationError({"reason": "A reason is required when rejecting a release."})
        release_request.status = ReleaseRequest.Status.REJECTED
    else:
        if not reason.strip():
            raise ValidationError({"reason": "A reason is required when placing a release on hold."})
        release_request.status = ReleaseRequest.Status.ON_HOLD
    release_request.decision_reason = reason.strip()
    release_request.decided_at = timezone.now()
    release_request.decided_by = request.user
    release_request.save(update_fields=["status", "decision_reason", "decided_at", "decided_by", "updated_at"])
    action = {"approve": "mortuary.release_approved", "reject": "mortuary.release_rejected", "hold": "mortuary.release_held"}[decision]
    audit(request, action=action, resource_type="ReleaseRequest", resource_id=release_request.id, before=before, after={"status": release_request.status})
    alert_operations(request, event_key=f"mor.release:{release_request.id}:{release_request.status}", event_type="mor.release_approved", title="Mortuary release workflow updated", message="A mortuary release request has been reviewed.", resource_type="ReleaseRequest", resource_id=release_request.id)
    return release_request


@transaction.atomic
def complete_release(request, release_request, *, witness_reference, acknowledgement):
    release_request = ReleaseRequest.objects.select_for_update().select_related("record", "recipient_contact").get(pk=release_request.pk)
    record = MortuaryRecord.objects.select_for_update().get(pk=release_request.record_id)
    if release_request.status != ReleaseRequest.Status.APPROVED:
        raise ValidationError({"status": "Release must be approved before physical handover."})
    if release_request.decided_by_id == request.user.id:
        raise ValidationError({"handover": "The release approver cannot complete the physical handover."})
    blockers = release_blockers(record)
    if release_request.recipient_contact.authorization_status != "authorized":
        blockers.append("RECIPIENT_NOT_AUTHORIZED")
    if not release_request.recipient_identity_reference.strip():
        blockers.append("RECIPIENT_IDENTITY_REFERENCE_MISSING")
    elif release_request.recipient_contact.identity_document_reference and release_request.recipient_identity_reference.strip() != release_request.recipient_contact.identity_document_reference:
        blockers.append("RECIPIENT_IDENTITY_REFERENCE_MISMATCH")
    if blockers:
        raise ValidationError({"release_blockers": blockers})
    now = timezone.now()
    release_request.status = ReleaseRequest.Status.COMPLETED
    release_request.handed_over_at = now
    release_request.released_by = request.user
    release_request.witness_reference = witness_reference.strip()
    release_request.handover_acknowledgement = acknowledgement.strip()
    release_request.save(update_fields=["status", "handed_over_at", "released_by", "witness_reference", "handover_acknowledgement", "updated_at"])
    record.status = MortuaryRecordStatus.RELEASED
    record.save(update_fields=["status", "updated_at"])
    allocation = StorageAllocation.objects.select_for_update().filter(record=record, is_active=True).select_related("storage_unit").first()
    if allocation:
        unit = allocation.storage_unit
        allocation.is_active = False
        allocation.released_at = now
        allocation.released_by = request.user
        allocation.release_reason = "Body released to authorized recipient"
        allocation.save(update_fields=["is_active", "released_at", "released_by", "release_reason", "updated_at"])
        refresh_storage_status(unit)
    audit(request, action="mortuary.release_handover_completed", resource_type="ReleaseRequest", resource_id=release_request.id, before={"status": "approved"}, after={"status": "completed", "record_id": str(record.id)})
    alert_operations(request, event_key=f"mor.release.completed:{release_request.id}", event_type="mor.release_completed", title="Mortuary release completed", message="A mortuary handover has been completed and recorded.", resource_type="ReleaseRequest", resource_id=release_request.id)
    return release_request


@transaction.atomic
def complete_transfer(request, transfer, *, acknowledgement, receiving_authority=""):
    transfer = MortuaryTransfer.objects.select_for_update().select_related("record").get(pk=transfer.pk)
    record = MortuaryRecord.objects.select_for_update().get(pk=transfer.record_id)
    if transfer.status != MortuaryTransfer.Status.PENDING:
        raise ValidationError({"status": "Only pending transfers can be completed."})
    if transfer.responsible_staff_id == request.user.id:
        raise ValidationError({"handover": "The transfer requester cannot complete their own handover."})
    blockers = transfer_blockers(record)
    if not record.documents.filter(document_type="transfer_authorization", reference_number=transfer.authorization_reference.strip(), verification_status="verified").exists():
        blockers.append("TRANSFER_AUTHORIZATION_REFERENCE_NOT_VERIFIED")
    if blockers:
        raise ValidationError({"transfer_blockers": blockers})
    now = timezone.now()
    transfer.status = MortuaryTransfer.Status.COMPLETED
    transfer.transferred_at = now
    transfer.handover_acknowledgement = acknowledgement.strip()
    transfer.receiving_authority = receiving_authority.strip() or transfer.receiving_authority
    transfer.save(update_fields=["status", "transferred_at", "handover_acknowledgement", "receiving_authority", "updated_at"])
    record.status = MortuaryRecordStatus.TRANSFERRED
    record.save(update_fields=["status", "updated_at"])
    allocation = StorageAllocation.objects.select_for_update().filter(record=record, is_active=True).select_related("storage_unit").first()
    if allocation:
        unit = allocation.storage_unit
        allocation.is_active = False
        allocation.released_at = now
        allocation.released_by = request.user
        allocation.release_reason = "Transferred to authorized destination"
        allocation.save(update_fields=["is_active", "released_at", "released_by", "release_reason", "updated_at"])
        refresh_storage_status(unit)
    audit(request, action="mortuary.transfer_completed", resource_type="MortuaryTransfer", resource_id=transfer.id, after={"record_id": str(record.id), "status": transfer.status})
    alert_operations(request, event_key=f"mor.transfer.completed:{transfer.id}", event_type="mor.transfer_completed", title="Mortuary transfer completed", message="An authorized mortuary transfer has been handed over.", resource_type="MortuaryTransfer", resource_id=transfer.id)
    return transfer


@transaction.atomic
def complete_disposal(request, record, *, authorization_reference, responsible_authority, acknowledgement):
    record = MortuaryRecord.objects.select_for_update().get(pk=record.pk)
    blockers = []
    if record.status in (MortuaryRecordStatus.RELEASED, MortuaryRecordStatus.TRANSFERRED, MortuaryRecordStatus.DISPOSED):
        blockers.append("RECORD_ALREADY_CLOSED")
    if record.identification_status != IdentificationStatus.IDENTIFIED or not record.identification_verified_at:
        blockers.append("IDENTITY_NOT_VERIFIED")
    if record.case_status == RestrictedCaseStatus.AUTHORITY_HOLD or record.case_status in (RestrictedCaseStatus.RESTRICTED, RestrictedCaseStatus.AWAITING_CLEARANCE):
        blockers.append("RESTRICTED_CASE_NOT_CLEARED")
    if record.patient_id:
        clearance = get_mrd_clearance_for_patient_or_encounter(patient_id=record.patient_id, admission_id=record.admission_id, encounter_id=record.source_encounter_id)
        if not clearance["is_cleared"]:
            blockers.extend(clearance["blocking_reasons"] or ["MRD_CLEARANCE_PENDING"])
    elif record.external_death_verification_status != "verified":
        blockers.append("EXTERNAL_DEATH_DECLARATION_NOT_VERIFIED")
    if not record.documents.filter(document_type="disposal_authorization", reference_number=authorization_reference.strip(), verification_status="verified").exists():
        blockers.append("DISPOSAL_AUTHORIZATION_NOT_VERIFIED")
    if blockers:
        raise ValidationError({"disposal_blockers": list(dict.fromkeys(blockers))})
    before = {"status": record.status}
    record.status = MortuaryRecordStatus.DISPOSED
    record.save(update_fields=["status", "updated_at"])
    allocation = StorageAllocation.objects.select_for_update().filter(record=record, is_active=True).select_related("storage_unit").first()
    if allocation:
        unit = allocation.storage_unit
        allocation.is_active = False
        allocation.released_at = timezone.now()
        allocation.released_by = request.user
        allocation.release_reason = "Disposed under verified authorization"
        allocation.save(update_fields=["is_active", "released_at", "released_by", "release_reason", "updated_at"])
        refresh_storage_status(unit)
    audit(request, action="mortuary.disposal_completed", resource_type="MortuaryRecord", resource_id=record.id, before=before, after={"status": record.status, "authorization_reference": authorization_reference.strip(), "responsible_authority": responsible_authority.strip(), "handover_acknowledgement": acknowledgement.strip()})
    alert_operations(request, event_key=f"mor.disposal.completed:{record.id}", event_type="mor.disposal_completed", title="Mortuary disposal recorded", message="An authorized mortuary disposal has been recorded.", resource_type="MortuaryRecord", resource_id=record.id)
    return record


def dashboard_data(request, params):
    hospital = hospital_for_request(request)
    records = MortuaryRecord.objects.filter(hospital=hospital)
    start = params.get("date_from")
    end = params.get("date_to")
    if start:
        records = records.filter(received_at__date__gte=start)
    if end:
        records = records.filter(received_at__date__lte=end)
    if params.get("status"):
        records = records.filter(status=params["status"])
    if params.get("identification_status"):
        records = records.filter(identification_status=params["identification_status"])
    if params.get("storage_unit"):
        records = records.filter(storage_allocations__storage_unit_id=params["storage_unit"], storage_allocations__is_active=True)
    if params.get("search"):
        term = params["search"].strip()
        records = records.filter(Q(mortuary_number__icontains=term) | Q(patient_name_snapshot__icontains=term) | Q(external_identity_name__icontains=term) | Q(identification_tag__icontains=term))
    base = MortuaryRecord.objects.filter(hospital=hospital)
    today = timezone.localdate()
    units = StorageUnit.objects.filter(hospital=hospital, is_active=True)
    active = base.filter(status__in=[MortuaryRecordStatus.RECEIVED, MortuaryRecordStatus.IN_STORAGE])
    return {
        "total_records": base.count(),
        "current_admissions": active.count(),
        "available_storage_units": units.filter(status=StorageUnitStatus.AVAILABLE).count(),
        "occupied_storage_units": units.filter(status=StorageUnitStatus.OCCUPIED).count(),
        "reserved_storage_units": units.filter(status=StorageUnitStatus.RESERVED).count(),
        "pending_identification": active.exclude(identification_status=IdentificationStatus.IDENTIFIED).count(),
        "pending_documentation": active.filter(documents__verification_status__in=["pending", "submitted", "under_review"]).distinct().count(),
        "awaiting_authorization": ReleaseRequest.objects.filter(record__hospital=hospital, status=ReleaseRequest.Status.PENDING).count(),
        "ready_for_release": ReleaseRequest.objects.filter(record__hospital=hospital, status=ReleaseRequest.Status.APPROVED).count(),
        "completed_releases": ReleaseRequest.objects.filter(record__hospital=hospital, status=ReleaseRequest.Status.COMPLETED).count(),
        "pending_transfers": MortuaryTransfer.objects.filter(record__hospital=hospital, status=MortuaryTransfer.Status.PENDING).count(),
        "preservation_alerts": PreservationInspection.objects.filter(record__hospital=hospital, result__in=["alert", "failed"], inspected_at__date=today).count(),
        "today_admissions": base.filter(received_at__date=today).count(),
        "today_releases": ReleaseRequest.objects.filter(record__hospital=hospital, handed_over_at__date=today).count(),
        "filtered_count": records.distinct().count(),
    }


def report_response(request, queryset, *, columns, filename):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(columns)
    for row in queryset.iterator():
        writer.writerow(row)
    return response


def audit_queryset(request):
    queryset = AuditEvent.objects.filter(module_code="FR-MOR").order_by("-occurred_at")
    if request.query_params.get("resource_type"):
        queryset = queryset.filter(resource_type=request.query_params["resource_type"])
    if request.query_params.get("action"):
        queryset = queryset.filter(action=request.query_params["action"])
    return queryset
