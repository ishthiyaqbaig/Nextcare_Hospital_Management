"""Typed integration contracts for Nursing, ICU, OT, Maternity, Insurance, Lab, Radiology & Pharmacy."""

import uuid
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.administration.models import ServiceCatalog
from apps.common.exceptions import NextCareApiError
from apps.integration.models import InboxStatus, IntegrationInbox

from .models import (
    ACTIVE_ADMISSION_STATUSES,
    Admission,
    AdmissionStatus,
    InsurancePreauthStatus,
    IpdChargeType,
)


def get_active_admission_for_patient(
    *, hospital_id: uuid.UUID, patient_id: uuid.UUID
) -> Admission | None:
    """Read active inpatient admission anchor for ICU, OT, Maternity, ER, Billing & Insurance."""
    return (
        Admission.objects.select_related(
            "patient",
            "encounter",
            "department",
            "attending_doctor",
            "attending_doctor__user",
            "current_bed",
            "current_bed__ward",
            "current_bed__room",
        )
        .filter(
            hospital_id=hospital_id,
            patient_id=patient_id,
            status__in=list(ACTIVE_ADMISSION_STATUSES),
        )
        .first()
    )


def require_specialty_bed_match(admission, episode):
    patient_id = getattr(episode, "mother_patient_id", None) or getattr(episode, "patient_id", None)
    if (
        admission.id != episode.admission_id
        or admission.current_bed_id != episode.current_bed_id
        or admission.active_bed_allocation_id != episode.active_bed_allocation_id
        or admission.patient_id != patient_id
    ):
        raise NextCareApiError(
            code="ADMISSION_BED_CONFLICT",
            message="Specialty bed and admission must be reconciled before moving this patient.",
            status_code=409,
        )


def require_ward_ownership(admission: Admission) -> None:
    """Call under the admission lock, also held when a specialty takes ownership."""
    from apps.icu.models import ACTIVE_ICU_STAY_STATUSES, IcuStay
    from apps.maternity.models import (
        ACTIVE_MATERNITY_EPISODE_STATUSES,
        MaternityEpisode,
    )

    if IcuStay.objects.filter(
        admission=admission, status__in=ACTIVE_ICU_STAY_STATUSES
    ).exists() or MaternityEpisode.objects.filter(
        admission=admission, status__in=ACTIVE_MATERNITY_EPISODE_STATUSES
    ).exists():
        raise NextCareApiError(
            code="SPECIALTY_HANDOFF_REQUIRED",
            message="Change this admission through its active ICU or maternity episode.",
            status_code=409,
        )


def validate_admission_for_specialty_handoff(
    *, admission_id: uuid.UUID, hospital_id: uuid.UUID, take_ownership: bool = False
) -> Admission:
    """Validate active admission for Phase 4 ICU/OT/Maternity/Nursing specialty workflows."""
    qs = Admission.objects.all()
    if take_ownership:
        qs = qs.select_for_update(of=("self",))
    adm = (
        qs.select_related("patient", "encounter", "department", "current_bed")
        .filter(id=admission_id, hospital_id=hospital_id)
        .first()
    )
    if adm is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="Inpatient admission was not found.", status_code=404
        )
    if adm.status not in ACTIVE_ADMISSION_STATUSES:
        raise NextCareApiError(
            code="ADMISSION_NOT_ACTIVE",
            message=f"Admission {adm.admission_number} is '{adm.status}' and cannot accept new clinical handoffs.",
            status_code=409,
        )
    if take_ownership:
        if adm.status == AdmissionStatus.DISCHARGE_INITIATED:
            raise NextCareApiError(
                code="DISCHARGE_IN_PROGRESS", message="Admission is being discharged.", status_code=409
            )
        require_ward_ownership(adm)
    return adm


@transaction.atomic
def post_external_inpatient_charge(
    *,
    admission_id: uuid.UUID,
    service_code: str,
    charge_key: str,
    quantity: Decimal,
    description: str,
    actor_user,
    charge_type: str = IpdChargeType.PROCEDURE,
    charge_date=None,
    correlation_id: uuid.UUID | None = None,
):
    """Idempotently emit an approved inpatient charge event from Nursing/ICU/OT/Maternity."""
    from .services import record_inpatient_charge_internal

    adm = Admission.objects.select_for_update(of=("self",)).select_related("patient", "hospital").filter(id=admission_id).first()
    if adm is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND", message="Inpatient admission was not found.", status_code=404
        )
    if adm.status not in ACTIVE_ADMISSION_STATUSES:
        raise NextCareApiError(
            code="ADMISSION_NOT_ACTIVE",
            message=f"Admission {adm.admission_number} is '{adm.status}' and cannot post charges.",
            status_code=409,
        )
    svc = ServiceCatalog.objects.filter(service_code=service_code, is_active=True).first()
    if svc is None:
        raise NextCareApiError(
            code="SERVICE_NOT_CONFIGURED",
            message=f"ServiceCatalog '{service_code}' is missing or inactive.",
            status_code=422,
        )
    return record_inpatient_charge_internal(
        admission=adm,
        charge_type=charge_type,
        charge_date=charge_date or timezone.localdate(),
        charge_key=charge_key,
        service=svc,
        bed=adm.current_bed,
        quantity=quantity,
        discount_amount=Decimal("0.00"),
        description=description,
        actor_user=actor_user,
        correlation_id=correlation_id or uuid.uuid4(),
    )


def consume_insurance_preauth_updated_event(*, payload: dict[str, Any]) -> dict[str, Any]:
    """Idempotent IntegrationInbox contract for Phase 5 FR-INS (`ins.preauth_updated.v1`)."""
    event_id_raw = str(payload.get("event_id") or "").strip()
    admission_id_raw = str(payload.get("admission_id") or "").strip()
    preauth_status = str(payload.get("preauth_status") or "").strip().lower()
    if not event_id_raw or not admission_id_raw:
        raise ValueError("Payload requires non-empty event_id and admission_id.")
    event_uuid = uuid.UUID(event_id_raw)
    adm_uuid = uuid.UUID(admission_id_raw)
    if preauth_status not in InsurancePreauthStatus.values:
        raise ValueError(f"Unsupported preauth_status '{preauth_status}'.")

    now = timezone.now()
    with transaction.atomic():
        inbox, created = IntegrationInbox.objects.get_or_create(
            event_id=event_uuid,
            consumer_name="ipd.insurance_preauth_updated",
            defaults={
                "event_type": "ins.preauth_updated.v1",
                "payload": payload,
                "status": InboxStatus.RECEIVED,
                "last_attempt_at": now,
            },
        )
        if not created and inbox.status == InboxStatus.PROCESSED:
            adm = Admission.objects.get(id=adm_uuid)
            return {
                "outcome": "already_processed",
                "admission_id": str(adm.id),
                "insurance_preauth_status": adm.insurance_preauth_status,
            }

        adm = Admission.objects.select_for_update(of=("self",)).filter(id=adm_uuid).first()
        if adm is None:
            inbox.status = InboxStatus.REJECTED
            inbox.reason_code = "admission_not_found"
            inbox.failure_reason = f"Admission {adm_uuid} not found."
            inbox.attempt_count += 1
            inbox.last_attempt_at = now
            inbox.save(
                update_fields=[
                    "status",
                    "reason_code",
                    "failure_reason",
                    "attempt_count",
                    "last_attempt_at",
                ]
            )
            return {"outcome": "rejected", "reason": "admission_not_found"}

        if adm.status == AdmissionStatus.CANCELLED:
            inbox.status = InboxStatus.REJECTED
            inbox.reason_code = "admission_cancelled"
            inbox.failure_reason = "Cancelled admission cannot update insurance preauth."
            inbox.attempt_count += 1
            inbox.last_attempt_at = now
            inbox.save(
                update_fields=[
                    "status",
                    "reason_code",
                    "failure_reason",
                    "attempt_count",
                    "last_attempt_at",
                ]
            )
            return {"outcome": "rejected", "reason": "admission_cancelled"}

        adm.insurance_preauth_status = preauth_status
        if payload.get("preauth_reference"):
            adm.insurance_preauth_reference = str(payload["preauth_reference"])[:80]
        if payload.get("payer_category"):
            adm.insurance_payer_category = str(payload["payer_category"])[:40]
        adm.version += 1
        adm.save(
            update_fields=[
                "insurance_preauth_status",
                "insurance_preauth_reference",
                "insurance_payer_category",
                "version",
                "updated_at",
            ]
        )

        inbox.status = InboxStatus.PROCESSED
        inbox.processed_at = now
        inbox.attempt_count += 1
        inbox.last_attempt_at = now
        inbox.reason_code = ""
        inbox.failure_reason = ""
        inbox.save(
            update_fields=[
                "status",
                "processed_at",
                "attempt_count",
                "last_attempt_at",
                "reason_code",
                "failure_reason",
            ]
        )
        return {
            "outcome": "processed",
            "admission_id": str(adm.id),
            "insurance_preauth_status": adm.insurance_preauth_status,
        }


def admit_patient_from_emergency_contract(
    *,
    request,
    hospital,
    patient,
    encounter,
    target_department,
    attending_doctor,
    admission_category: str,
    provisional_diagnosis: str,
    chief_complaint: str = "",
    clinical_summary: str = "",
    er_referral_reference: str,
    bed_id: uuid.UUID | None = None,
    bed_exception_approved: bool = False,
    bed_exception_reason: str = "",
    isolation_required: bool = False,
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Create canonical IPD Admission from an ER visit inside caller's atomic transaction."""
    from django.core.exceptions import PermissionDenied
    from rest_framework.exceptions import ValidationError

    from apps.administration.services import allocate_sequence_number
    from apps.audit.models import AuditOutcome
    from apps.beds.contracts import allocate_bed_for_admission
    from apps.beds.models import Bed
    from apps.common.audit import record_audit_event

    from .models import (
        AdmissionCategory,
        AdmissionSource,
        AdmissionTeamMember,
        AdmissionTeamRole,
    )
    from .services import (
        _emit_ipd_admission_outbox,
        _safe_emit_ipd_realtime,
        _try_notify_ipd_event,
    )

    if admission_category not in AdmissionCategory.values:
        raise ValidationError({"admission_category": ["Unsupported admission_category."]})
    if not target_department.is_active or not target_department.is_clinical:
        raise NextCareApiError(
            code="INVALID_DEPARTMENT",
            message="Target IPD department must be active and clinical.",
            status_code=400,
        )
    if (
        Admission.objects.select_for_update(of=("self",))
        .filter(patient=patient, status__in=list(ACTIVE_ADMISSION_STATUSES))
        .exists()
    ):
        raise NextCareApiError(
            code="DUPLICATE_ACTIVE_ADMISSION",
            message=f"Patient {patient.uhid} already has an active inpatient admission.",
            status_code=409,
        )

    if bed_id is None:
        if not bed_exception_approved or not bed_exception_reason.strip():
            raise NextCareApiError(
                code="BED_REQUIRED_FOR_ADMISSION",
                message="Valid bed_id is required unless an approved bed exception reason is supplied.",
                status_code=409,
            )
        if actor_role_code not in ("R-01", "R-03"):
            raise PermissionDenied(
                "Only R-01 or R-03 may approve an admission without bed allocation."
            )
    else:
        if bed_exception_approved:
            raise ValidationError(
                {"bed_exception_approved": ["Cannot set bed exception when bed_id is provided."]}
            )
        preview_bed = Bed.objects.select_related("ward").filter(
            id=bed_id, hospital=hospital
        ).first()
        if preview_bed is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Selected IPD bed was not found.",
                status_code=404,
            )
        if preview_bed.ward.department_id != target_department.id:
            raise NextCareApiError(
                code="BED_DEPARTMENT_MISMATCH",
                message="Selected bed must belong to the target IPD department ward.",
                status_code=409,
            )

    now = timezone.now()
    adm_num, _, _ = allocate_sequence_number(
        "IPD_ADMISSION", default_prefix="IPD", default_padding=6
    )
    adm = Admission(
        id=uuid.uuid4(),
        admission_number=adm_num,
        hospital=hospital,
        patient=patient,
        encounter=encounter,
        er_referral_reference=er_referral_reference,
        admission_source=AdmissionSource.EMERGENCY_REFERRAL,
        admission_category=admission_category,
        department=target_department,
        admitting_doctor=attending_doctor,
        attending_doctor=attending_doctor,
        bed_exception_approved=bool(bed_exception_approved),
        bed_exception_reason=bed_exception_reason.strip() if bed_exception_approved else "",
        bed_exception_approved_by=actor_user if bed_exception_approved else None,
        insurance_payer_category="SELF_PAY",
        insurance_preauth_status=InsurancePreauthStatus.NOT_APPLICABLE,
        provisional_diagnosis=provisional_diagnosis.strip()[:300],
        chief_complaint=chief_complaint.strip(),
        clinical_summary=clinical_summary.strip(),
        isolation_required=bool(isolation_required),
        status=AdmissionStatus.ADMITTED,
        admitted_at=now,
        created_by=actor_user,
        updated_by=actor_user,
    )
    if bed_id is not None:
        bed_obj, alloc_obj = allocate_bed_for_admission(
            hospital_id=hospital.id,
            bed_id=bed_id,
            patient=patient,
            admission_id=adm.id,
            encounter=encounter,
            actor_user=actor_user,
            isolation_precaution=bool(isolation_required),
            notes=f"ER Admission {adm_num} ({er_referral_reference})",
            correlation_id=correlation_id,
        )
        adm.current_bed = bed_obj
        adm.active_bed_allocation = alloc_obj

    adm.save()
    AdmissionTeamMember.objects.create(
        admission=adm,
        role_in_team=AdmissionTeamRole.PRIMARY_DOCTOR,
        doctor_profile=attending_doctor,
        user=attending_doctor.user,
        is_primary=True,
        is_active=True,
        assigned_at=now,
        assigned_by=actor_user,
        notes=f"ER disposition admission ({er_referral_reference})",
    )
    record_audit_event(
        request=request,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        action="ipd.admitted_from_er",
        module_code="FR-IPD",
        resource_type="Admission",
        resource_id=adm.id,
        outcome=AuditOutcome.SUCCESS,
        after_snapshot={
            "patient_id": str(patient.id),
            "admission_number": adm.admission_number,
            "er_referral_reference": er_referral_reference,
            "bed_id": str(adm.current_bed_id) if adm.current_bed_id else None,
        },
    )
    _emit_ipd_admission_outbox(
        event_action="admitted",
        admission=adm,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    _try_notify_ipd_event(
        workspace_slug="ipd",
        event_type="ipd.admitted",
        event_key=f"ipd-er-admit-{adm.id}",
        title=f"ER Admission {adm.admission_number}",
        message=f"Emergency patient admitted to {target_department.name}.",
        admission_id=adm.id,
        department_id=target_department.id,
        correlation_id=correlation_id,
        created_by=actor_user,
    )
    transaction.on_commit(
        lambda a_id=adm.id, a_ver=adm.version, a_st=adm.status, d_id=target_department.id: (
            _safe_emit_ipd_realtime(
                workspace_slug="ipd",
                admission_id=a_id,
                version=a_ver,
                status_value=a_st,
                department_id=d_id,
                correlation_id=correlation_id,
                occurred_at=now,
            )
        )
    )
    return adm


def _admit_patient_from_specialty_contract(
    *,
    request,
    hospital,
    patient,
    target_department,
    attending_doctor,
    admission_source: str,
    admission_category: str,
    specialty_label: str,
    audit_action: str,
    event_key_prefix: str,
    provisional_diagnosis: str,
    chief_complaint: str = "",
    clinical_summary: str = "",
    encounter=None,
    er_referral_reference: str = "",
    bed_id: uuid.UUID | None = None,
    bed_exception_approved: bool = False,
    bed_exception_reason: str = "",
    isolation_required: bool = False,
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Create canonical IPD Admission for a clinical specialty inside caller's transaction."""
    from django.core.exceptions import PermissionDenied
    from rest_framework.exceptions import ValidationError

    from apps.administration.services import allocate_sequence_number
    from apps.appointments.models import VisitType
    from apps.audit.models import AuditOutcome
    from apps.beds.contracts import allocate_bed_for_admission
    from apps.beds.models import Bed
    from apps.common.audit import record_audit_event
    from apps.opd.models import (
        ConsultationServiceSnapshotStatus,
        Encounter,
        EncounterStatus,
    )

    from .models import (
        AdmissionSource,
        AdmissionTeamMember,
        AdmissionTeamRole,
    )
    from .services import (
        _emit_ipd_admission_outbox,
        _safe_emit_ipd_realtime,
        _try_notify_ipd_event,
    )

    if admission_source not in AdmissionSource.values:
        raise ValidationError({"admission_source": ["Unsupported admission_source."]})
    if not target_department.is_active or not target_department.is_clinical:
        raise NextCareApiError(
            code="INVALID_DEPARTMENT",
            message=f"Target {specialty_label} department must be active and clinical.",
            status_code=400,
        )
    if (
        Admission.objects.select_for_update(of=("self",))
        .filter(patient=patient, status__in=list(ACTIVE_ADMISSION_STATUSES))
        .exists()
    ):
        raise NextCareApiError(
            code="DUPLICATE_ACTIVE_ADMISSION",
            message=f"Patient {patient.uhid} already has an active inpatient admission.",
            status_code=409,
        )

    now = timezone.now()
    if encounter is None:
        enc_num, _, _ = allocate_sequence_number(
            "ENCOUNTER", default_prefix="ENC", default_padding=6
        )
        encounter = Encounter.objects.create(
            encounter_number=enc_num,
            patient=patient,
            department=target_department,
            doctor=attending_doctor,
            consultation_service=None,
            consultation_service_code=None,
            consultation_service_name=None,
            consultation_service_snapshot_status=ConsultationServiceSnapshotStatus.UNCONFIGURED,
            consultation_service_snapshot_at=now,
            visit_type=VisitType.NEW,
            status=EncounterStatus.IN_PROGRESS,
            reason=provisional_diagnosis.strip()[:300],
            started_at=now,
            created_by=actor_user,
        )

    if bed_id is None:
        if not bed_exception_approved or not bed_exception_reason.strip():
            raise NextCareApiError(
                code="BED_REQUIRED_FOR_ADMISSION",
                message=f"Valid {specialty_label} bed_id is required unless an approved bed exception reason is supplied.",
                status_code=409,
            )
        if actor_role_code not in ("R-01", "R-03"):
            raise PermissionDenied(
                f"Only R-01 or R-03 may approve a {specialty_label} admission without bed allocation."
            )
    else:
        if bed_exception_approved:
            raise ValidationError(
                {"bed_exception_approved": ["Cannot set bed exception when bed_id is provided."]}
            )
        preview_bed = Bed.objects.select_related("ward").filter(
            id=bed_id, hospital=hospital
        ).first()
        if preview_bed is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message=f"Selected {specialty_label} bed was not found.",
                status_code=404,
            )

    adm_num, _, _ = allocate_sequence_number(
        "IPD_ADMISSION", default_prefix="IPD", default_padding=6
    )
    adm = Admission(
        id=uuid.uuid4(),
        admission_number=adm_num,
        hospital=hospital,
        patient=patient,
        encounter=encounter,
        er_referral_reference=er_referral_reference,
        admission_source=admission_source,
        admission_category=admission_category,
        department=target_department,
        admitting_doctor=attending_doctor,
        attending_doctor=attending_doctor,
        bed_exception_approved=bool(bed_exception_approved),
        bed_exception_reason=bed_exception_reason.strip() if bed_exception_approved else "",
        bed_exception_approved_by=actor_user if bed_exception_approved else None,
        insurance_payer_category="SELF_PAY",
        insurance_preauth_status=InsurancePreauthStatus.NOT_APPLICABLE,
        provisional_diagnosis=provisional_diagnosis.strip()[:300],
        chief_complaint=chief_complaint.strip(),
        clinical_summary=clinical_summary.strip(),
        isolation_required=bool(isolation_required),
        status=AdmissionStatus.ADMITTED,
        admitted_at=now,
        created_by=actor_user,
        updated_by=actor_user,
    )
    if bed_id is not None:
        bed_obj, alloc_obj = allocate_bed_for_admission(
            hospital_id=hospital.id,
            bed_id=bed_id,
            patient=patient,
            admission_id=adm.id,
            encounter=encounter,
            actor_user=actor_user,
            isolation_precaution=bool(isolation_required),
            notes=f"{specialty_label} Admission {adm_num}",
            correlation_id=correlation_id,
        )
        adm.current_bed = bed_obj
        adm.active_bed_allocation = alloc_obj

    adm.save()
    AdmissionTeamMember.objects.create(
        admission=adm,
        role_in_team=AdmissionTeamRole.PRIMARY_DOCTOR,
        doctor_profile=attending_doctor,
        user=attending_doctor.user,
        is_primary=True,
        is_active=True,
        assigned_at=now,
        assigned_by=actor_user,
        notes=f"{specialty_label} admission primary doctor ({adm_num})",
    )
    _emit_ipd_admission_outbox(
        event_action="admitted",
        admission=adm,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    record_audit_event(
        request=request,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        action=audit_action,
        module_code="FR-IPD",
        resource_type="Admission",
        resource_id=adm.id,
        outcome=AuditOutcome.SUCCESS,
        after_snapshot={
            "patient_id": str(patient.id),
            "admission_number": adm.admission_number,
            "admission_category": adm.admission_category,
            "bed_id": str(adm.current_bed_id) if adm.current_bed_id else None,
        },
    )
    _try_notify_ipd_event(
        workspace_slug="ipd",
        event_type="ipd.admitted",
        event_key=f"{event_key_prefix}-{adm.id}",
        title=f"{specialty_label} Admission {adm.admission_number}",
        message=f"Patient admitted to {specialty_label} under {target_department.name}.",
        admission_id=adm.id,
        department_id=target_department.id,
        correlation_id=correlation_id,
        created_by=actor_user,
    )
    transaction.on_commit(
        lambda a_id=adm.id, a_ver=adm.version, a_st=adm.status, d_id=target_department.id: (
            _safe_emit_ipd_realtime(
                workspace_slug="ipd",
                admission_id=a_id,
                version=a_ver,
                status_value=a_st,
                department_id=d_id,
                correlation_id=correlation_id,
                occurred_at=now,
            )
        )
    )
    return adm


def admit_patient_to_icu_contract(
    *,
    request,
    hospital,
    patient,
    target_department,
    attending_doctor,
    admission_source: str,
    provisional_diagnosis: str,
    chief_complaint: str = "",
    clinical_summary: str = "",
    encounter=None,
    er_referral_reference: str = "",
    bed_id: uuid.UUID | None = None,
    bed_exception_approved: bool = False,
    bed_exception_reason: str = "",
    isolation_required: bool = False,
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Create canonical IPD Admission with AdmissionCategory.ICU inside caller's transaction."""
    from .models import AdmissionCategory

    return _admit_patient_from_specialty_contract(
        request=request,
        hospital=hospital,
        patient=patient,
        target_department=target_department,
        attending_doctor=attending_doctor,
        admission_source=admission_source,
        admission_category=AdmissionCategory.ICU,
        specialty_label="ICU",
        audit_action="ipd.admitted_to_icu",
        event_key_prefix="ipd-icu-admit",
        provisional_diagnosis=provisional_diagnosis,
        chief_complaint=chief_complaint,
        clinical_summary=clinical_summary,
        encounter=encounter,
        er_referral_reference=er_referral_reference,
        bed_id=bed_id,
        bed_exception_approved=bed_exception_approved,
        bed_exception_reason=bed_exception_reason,
        isolation_required=isolation_required,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        correlation_id=correlation_id,
    )


def admit_patient_to_maternity_contract(
    *,
    request,
    hospital,
    patient,
    target_department,
    attending_doctor,
    admission_source: str,
    provisional_diagnosis: str,
    chief_complaint: str = "",
    clinical_summary: str = "",
    encounter=None,
    bed_id: uuid.UUID | None = None,
    bed_exception_approved: bool = False,
    bed_exception_reason: str = "",
    isolation_required: bool = False,
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Create canonical IPD Admission with AdmissionCategory.MATERNITY inside caller's transaction."""
    from .models import AdmissionCategory

    return _admit_patient_from_specialty_contract(
        request=request,
        hospital=hospital,
        patient=patient,
        target_department=target_department,
        attending_doctor=attending_doctor,
        admission_source=admission_source,
        admission_category=AdmissionCategory.MATERNITY,
        specialty_label="Maternity",
        audit_action="ipd.admitted_to_maternity",
        event_key_prefix="ipd-mat-admit",
        provisional_diagnosis=provisional_diagnosis,
        chief_complaint=chief_complaint,
        clinical_summary=clinical_summary,
        encounter=encounter,
        bed_id=bed_id,
        bed_exception_approved=bed_exception_approved,
        bed_exception_reason=bed_exception_reason,
        isolation_required=isolation_required,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        correlation_id=correlation_id,
    )


def sync_admission_bed_from_icu_contract(
    *,
    request,
    admission: Admission,
    new_bed,
    new_allocation,
    event_action: str,
    reason: str,
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Keep canonical IPD Admission bed, department, and outbox synced after ICU bed move."""
    from apps.audit.models import AuditOutcome
    from apps.common.audit import record_audit_event

    from .services import _emit_ipd_admission_outbox, _safe_emit_ipd_realtime

    now = timezone.now()
    admission.current_bed = new_bed
    admission.active_bed_allocation = new_allocation
    admission.department = new_bed.ward.department
    admission.bed_exception_approved = False
    admission.bed_exception_reason = ""
    admission.bed_exception_approved_by = None
    admission.status = AdmissionStatus.ADMITTED
    admission.version += 1
    admission.updated_by = actor_user
    admission.save()

    _emit_ipd_admission_outbox(
        event_action="bed_transferred",
        admission=admission,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    record_audit_event(
        request=request,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        action=f"ipd.{event_action}",
        module_code="FR-IPD",
        resource_type="Admission",
        resource_id=admission.id,
        outcome=AuditOutcome.SUCCESS,
        reason=reason,
        after_snapshot={
            "to_bed_id": str(new_bed.id),
            "to_bed_code": new_bed.bed_code,
            "department_id": str(admission.department_id),
        },
    )
    transaction.on_commit(
        lambda a_id=admission.id, a_ver=admission.version, a_st=admission.status, d_id=admission.department_id: (
            _safe_emit_ipd_realtime(
                workspace_slug="ipd",
                admission_id=a_id,
                version=a_ver,
                status_value=a_st,
                department_id=d_id,
                correlation_id=correlation_id,
                occurred_at=now,
            )
        )
    )
    return admission


def _complete_ipd_discharge_from_specialty_contract(
    *,
    request,
    admission: Admission,
    discharge_type: str,
    final_diagnosis: str,
    hospital_course: str,
    source_module: str,
    specialty_label: str,
    audit_action: str,
    event_key_prefix: str,
    procedures_performed: str = "",
    discharge_medications_note: str = "",
    follow_up_instructions: str = "",
    follow_up_date=None,
    condition_at_discharge: str = "Stable / Discharged",
    discharge_notes: str = "",
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Finalize IPD discharge, release bed into cleaning, and create DischargeSummary + EMR note."""
    from django.apps import apps as django_apps

    from apps.administration.services import allocate_sequence_number
    from apps.audit.models import AuditOutcome
    from apps.beds.contracts import release_bed_for_discharge
    from apps.common.audit import record_audit_event
    from apps.opd.models import EncounterStatus

    from .models import DischargeSummary
    from .services import (
        _emit_ipd_admission_outbox,
        _emit_ipd_discharge_outbox,
        _safe_emit_ipd_realtime,
        _try_notify_ipd_event,
    )

    if admission.status not in (
        AdmissionStatus.ADMITTED,
        AdmissionStatus.TRANSFER_PENDING,
        AdmissionStatus.DISCHARGE_INITIATED,
    ):
        raise NextCareApiError(
            code="INVALID_ADMISSION_STATE",
            message=f"Admission {admission.admission_number} cannot be discharged from '{admission.status}' state.",
            status_code=409,
        )

    now = timezone.now()
    released_bed_id = admission.current_bed_id
    if admission.current_bed_id is not None and admission.active_bed_allocation_id is not None:
        release_bed_for_discharge(
            hospital_id=admission.hospital_id,
            bed_id=admission.current_bed_id,
            allocation_id=admission.active_bed_allocation_id,
            admission_id=admission.id,
            actor_user=actor_user,
            reason=f"{specialty_label}/IPD Discharge {admission.admission_number} ({discharge_type})",
            correlation_id=correlation_id,
        )

    dsum_num, _, _ = allocate_sequence_number(
        "IPD_DISCHARGE_SUMMARY", default_prefix="DSUM", default_padding=6
    )
    emr_note = None
    if django_apps.is_installed("apps.emr"):
        from apps.emr.models import (
            ClinicalNote,
            ClinicalNoteVersion,
            NoteStatus,
            NoteType,
            NoteVersionApprovalStatus,
        )

        emr_note = ClinicalNote.objects.create(
            encounter=admission.encounter,
            patient=admission.patient,
            note_type=NoteType.DISCHARGE,
            note_status=NoteStatus.FINAL,
            current_version=1,
            created_by=actor_user,
            finalized_by=actor_user,
            finalized_at=now,
        )
        ClinicalNoteVersion.objects.create(
            clinical_note=emr_note,
            version_number=1,
            content={
                "source": source_module,
                "admission_number": admission.admission_number,
                "summary_number": dsum_num,
                "discharge_type": discharge_type,
                "final_diagnosis": final_diagnosis,
                "hospital_course": hospital_course,
                "procedures_performed": procedures_performed,
                "discharge_medications_note": discharge_medications_note,
                "follow_up_instructions": follow_up_instructions,
            },
            author=actor_user,
            recorded_at=now,
            approval_status=NoteVersionApprovalStatus.FINAL,
        )

    dsum = DischargeSummary.objects.create(
        summary_number=dsum_num,
        admission=admission,
        patient=admission.patient,
        encounter=admission.encounter,
        discharge_type=discharge_type,
        final_diagnosis=final_diagnosis,
        hospital_course=hospital_course,
        procedures_performed=procedures_performed,
        discharge_medications_note=discharge_medications_note,
        follow_up_instructions=follow_up_instructions,
        follow_up_date=follow_up_date,
        condition_at_discharge=condition_at_discharge,
        emr_clinical_note=emr_note,
        is_finalized=True,
        approved_by=actor_user,
        approved_at=now,
        created_by=actor_user,
    )

    admission.status = AdmissionStatus.DISCHARGED
    admission.discharged_at = now
    admission.discharged_by = actor_user
    admission.discharge_type = discharge_type
    if discharge_notes:
        admission.discharge_notes = discharge_notes
    admission.current_bed = None
    admission.active_bed_allocation = None
    admission.version += 1
    admission.updated_by = actor_user
    admission.save()

    if admission.encounter.status in (EncounterStatus.DRAFT, EncounterStatus.IN_PROGRESS):
        admission.encounter.status = EncounterStatus.COMPLETED
        admission.encounter.completed_at = admission.encounter.completed_at or now
        admission.encounter.save(update_fields=["status", "completed_at", "updated_at"])

    _emit_ipd_admission_outbox(
        event_action="discharged",
        admission=admission,
        actor_user_id=actor_user.id,
        correlation_id=correlation_id,
        occurred_at=now,
    )
    _emit_ipd_discharge_outbox(
        admission=admission,
        summary=dsum,
        released_bed_id=released_bed_id,
        correlation_id=correlation_id,
    )
    for target_ws in ("ipd", "nursing", "billing"):
        _try_notify_ipd_event(
            workspace_slug=target_ws,
            event_type="ipd.discharged",
            event_key=f"{event_key_prefix}-{admission.id}-{target_ws}",
            title=f"{specialty_label} Patient discharged ({admission.admission_number})",
            message=f"Admission {admission.admission_number} discharged from {specialty_label} ({dsum.discharge_type}); summary {dsum.summary_number} finalized.",
            admission_id=admission.id,
            department_id=admission.department_id,
            correlation_id=correlation_id,
            created_by=actor_user,
        )
    record_audit_event(
        request=request,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        action=audit_action,
        module_code="FR-IPD",
        resource_type="Admission",
        resource_id=admission.id,
        outcome=AuditOutcome.SUCCESS,
        after_snapshot={
            "admission_number": admission.admission_number,
            "summary_number": dsum.summary_number,
            "released_bed_id": str(released_bed_id) if released_bed_id else None,
        },
    )
    transaction.on_commit(
        lambda a_id=admission.id, a_ver=admission.version, a_st=admission.status, d_id=admission.department_id: (
            _safe_emit_ipd_realtime(
                workspace_slug="ipd",
                admission_id=a_id,
                version=a_ver,
                status_value=a_st,
                department_id=d_id,
                correlation_id=correlation_id,
                occurred_at=now,
            )
        )
    )
    return admission


def complete_ipd_discharge_from_icu_contract(
    *,
    request,
    admission: Admission,
    discharge_type: str,
    final_diagnosis: str,
    hospital_course: str,
    procedures_performed: str = "",
    discharge_medications_note: str = "",
    follow_up_instructions: str = "",
    follow_up_date=None,
    condition_at_discharge: str = "Critical / Discharged",
    discharge_notes: str = "",
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Finalize IPD discharge from ICU, release ICU bed into cleaning, and create DischargeSummary + EMR note."""
    return _complete_ipd_discharge_from_specialty_contract(
        request=request,
        admission=admission,
        discharge_type=discharge_type,
        final_diagnosis=final_diagnosis,
        hospital_course=hospital_course,
        source_module="FR-ICU",
        specialty_label="ICU",
        audit_action="ipd.discharged_from_icu",
        event_key_prefix="ipd-icu-disch",
        procedures_performed=procedures_performed,
        discharge_medications_note=discharge_medications_note,
        follow_up_instructions=follow_up_instructions,
        follow_up_date=follow_up_date,
        condition_at_discharge=condition_at_discharge,
        discharge_notes=discharge_notes,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        correlation_id=correlation_id,
    )


def complete_ipd_discharge_from_maternity_contract(
    *,
    request,
    admission: Admission,
    discharge_type: str,
    final_diagnosis: str,
    hospital_course: str,
    procedures_performed: str = "",
    discharge_medications_note: str = "",
    follow_up_instructions: str = "",
    follow_up_date=None,
    condition_at_discharge: str = "Stable / Postnatal Discharged",
    discharge_notes: str = "",
    actor_user,
    actor_role_code: str,
    correlation_id: uuid.UUID,
) -> Admission:
    """Finalize IPD discharge from Maternity, release bed into cleaning, and create DischargeSummary + EMR note."""
    return _complete_ipd_discharge_from_specialty_contract(
        request=request,
        admission=admission,
        discharge_type=discharge_type,
        final_diagnosis=final_diagnosis,
        hospital_course=hospital_course,
        source_module="FR-MAT",
        specialty_label="Maternity",
        audit_action="ipd.discharged_from_maternity",
        event_key_prefix="ipd-mat-disch",
        procedures_performed=procedures_performed,
        discharge_medications_note=discharge_medications_note,
        follow_up_instructions=follow_up_instructions,
        follow_up_date=follow_up_date,
        condition_at_discharge=condition_at_discharge,
        discharge_notes=discharge_notes,
        actor_user=actor_user,
        actor_role_code=actor_role_code,
        correlation_id=correlation_id,
    )


def sync_ipd_admission_preauth(
    *,
    admission_id: uuid.UUID | None,
    payer_category: str,
    preauth_reference: str,
    preauth_status: str,
) -> None:
    """Synchronize canonical IPD Admission pre-auth tracking fields inside caller transaction."""
    if admission_id is None:
        return
    adm = Admission.objects.select_for_update().filter(id=admission_id).first()
    if adm is None:
        return
    if preauth_status in InsurancePreauthStatus.values:
        adm.insurance_preauth_status = preauth_status
    if payer_category:
        adm.insurance_payer_category = payer_category[:40]
    if preauth_reference:
        adm.insurance_preauth_reference = preauth_reference[:80]
    adm.version += 1
    adm.save(
        update_fields=[
            "insurance_payer_category",
            "insurance_preauth_reference",
            "insurance_preauth_status",
            "version",
            "updated_at",
        ]
    )
