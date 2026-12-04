import hashlib
import json
from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.administration.models import HospitalProfile
from apps.audit.models import AuditOutcome

from .dependencies import (
    IdempotencyClaim,
    IdempotencyCoordinator,
    SharedAdminUhidAllocator,
    SharedRequestIdempotencyCoordinator,
    UhidAllocator,
    maybe_enqueue_registration_fee_outbox,
    record_patient_audit,
)
from .models import (
    IdentityStatus,
    Patient,
    PatientConsent,
    PatientEmergencyContact,
    PatientGuardian,
    PatientType,
)
from .serializers import PatientDetailSerializer


@dataclass(frozen=True)
class PatientRegistrationResult:
    status_code: int
    payload: dict[str, Any]


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    cleaned = phone.strip()
    if len(cleaned) <= 4:
        return "*" * len(cleaned)
    return ("*" * (len(cleaned) - 4)) + cleaned[-4:]


def canonical_registration_fingerprint(validated_data: dict[str, Any]) -> str:
    """Compute canonical SHA-256 fingerprint over normalized patient registration payload."""

    def _default(value):
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)

    serialized = json.dumps(validated_data, sort_keys=True, separators=(",", ":"), default=_default)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def find_advisory_duplicates(
    *,
    hospital: HospitalProfile,
    first_name: str,
    middle_name: str | None,
    last_name: str | None,
    phone: str | None,
    date_of_birth,
    exclude_patient_id=None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Return non-blocking advisory potential duplicates without auto-merging."""
    norm_name = " ".join(
        part.strip().lower()
        for part in (first_name or "", middle_name or "", last_name or "")
        if part and part.strip()
    )
    filters = Q()
    if phone:
        filters |= Q(mobile_primary=phone)
    if norm_name:
        filters |= Q(normalized_name=norm_name)
    if date_of_birth is not None and first_name:
        filters |= Q(date_of_birth=date_of_birth, first_name__iexact=first_name.strip())

    if not filters:
        return []

    qs = Patient.objects.filter(hospital=hospital).exclude(
        identity_status=IdentityStatus.MERGED
    )
    if exclude_patient_id is not None:
        qs = qs.exclude(id=exclude_patient_id)

    matches: list[dict[str, Any]] = []
    for candidate in qs.filter(filters).order_by("-registered_at")[:25]:
        matched_on: list[str] = []
        score = 0
        if phone and candidate.mobile_primary == phone:
            matched_on.append("phone")
            score += 50
        if norm_name and candidate.normalized_name == norm_name:
            matched_on.append("full_name")
            score += 40
        if date_of_birth is not None and candidate.date_of_birth == date_of_birth:
            matched_on.append("date_of_birth")
            score += 30
        if score == 0:
            continue
        matches.append(
            {
                "patient_id": str(candidate.id),
                "uhid": candidate.uhid,
                "full_name": candidate.full_name,
                "date_of_birth": candidate.date_of_birth.isoformat()
                if candidate.date_of_birth
                else None,
                "approximate_age": candidate.age_years_estimate,
                "sex": candidate.sex_at_registration,
                "phone_masked": mask_phone(candidate.mobile_primary),
                "village": candidate.village_or_locality,
                "district": candidate.district,
                "match_score": min(score, 100),
                "matched_on": matched_on,
                "advisory_only": True,
            }
        )

    matches.sort(key=lambda item: item["match_score"], reverse=True)
    return matches[:limit]


def _resolve_active_hospital() -> HospitalProfile:
    hospital = HospitalProfile.objects.filter(is_active=True).order_by("created_at").first()
    if hospital is None:
        raise ValueError("No active HospitalProfile is configured.")
    return hospital


def register_patient(
    request,
    validated_data: dict[str, Any],
    *,
    idempotency_key: str,
    uhid_allocator: UhidAllocator | None = None,
    idempotency_coordinator: IdempotencyCoordinator | None = None,
) -> PatientRegistrationResult:
    """Atomically register a patient with shared UHID, idempotency fencing, audit & outbox."""
    allocator = uhid_allocator or SharedAdminUhidAllocator()
    coordinator = idempotency_coordinator or SharedRequestIdempotencyCoordinator()

    actor_user = getattr(request, "user", None)
    auth_session = getattr(request, "auth", None)
    actor_user_id = getattr(actor_user, "id", None)
    role_code = (
        auth_session.active_grant.user_role.role.code
        if auth_session and getattr(auth_session, "active_grant", None)
        else ""
    )

    fingerprint = canonical_registration_fingerprint(validated_data)
    claim: IdempotencyClaim = coordinator.acquire_or_replay(
        scope="FR-PAT:register",
        actor_user_id=actor_user_id,
        idempotency_key=idempotency_key,
        request_sha256=fingerprint,
    )
    if claim.replayed:
        return PatientRegistrationResult(
            status_code=200,
            payload=claim.response_body or {},
        )

    now = timezone.now()
    try:
        with transaction.atomic():
            hospital = _resolve_active_hospital()
            uhid = allocator.allocate_uhid(hospital=hospital)

            patient = Patient(
                hospital=hospital,
                uhid=uhid,
                patient_type=PatientType.REGULAR,
                first_name=validated_data["first_name"],
                middle_name=validated_data.get("middle_name"),
                last_name=validated_data.get("last_name"),
                date_of_birth=validated_data.get("date_of_birth"),
                age_years_estimate=validated_data.get("approximate_age"),
                sex_at_registration=validated_data.get("sex"),
                gender_identity=validated_data.get("gender_identity"),
                blood_group=validated_data.get("blood_group"),
                mobile_primary=validated_data.get("phone"),
                mobile_secondary=validated_data.get("mobile_secondary"),
                email=validated_data.get("email"),
                preferred_language=validated_data.get("preferred_language", "en"),
                address_line_1=validated_data.get("address_line"),
                address_line_2=validated_data.get("address_line_2"),
                village_or_locality=validated_data.get("village"),
                mandal_or_taluk=validated_data.get("mandal"),
                district=validated_data.get("district"),
                state=validated_data.get("state"),
                pin_code=validated_data.get("pin_code"),
                identity_status=IdentityStatus.UNVERIFIED,
                registered_at=now,
                registration_source=validated_data.get("registration_source", "counter"),
                created_by_id=actor_user_id,
                updated_by_id=actor_user_id,
            )
            patient.full_clean()
            patient.save()

            guardian_data = validated_data.get("guardian")
            if guardian_data is not None:
                PatientGuardian.objects.create(
                    patient=patient,
                    guardian_name=guardian_data["full_name"],
                    relationship=guardian_data.get("relationship"),
                    mobile=guardian_data.get("phone"),
                    email=guardian_data.get("email"),
                    address=guardian_data.get("address"),
                    is_primary=guardian_data.get("is_primary", True),
                    is_legal_guardian=guardian_data.get("is_legal_guardian", False),
                )

            ec_data = validated_data.get("emergency_contact")
            if ec_data is not None:
                PatientEmergencyContact.objects.create(
                    patient=patient,
                    contact_name=ec_data["contact_name"],
                    relationship=ec_data.get("relationship"),
                    phone=ec_data.get("phone"),
                    priority_order=ec_data.get("priority_order", 1),
                )

            for consent_item in validated_data.get("consents") or []:
                PatientConsent.objects.create(
                    patient=patient,
                    consent_type=consent_item["consent_type"],
                    consent_status=consent_item["consent_status"],
                    captured_at=now,
                    captured_by_id=actor_user_id,
                    witness_name=consent_item.get("witness_name"),
                )

            duplicates = find_advisory_duplicates(
                hospital=hospital,
                first_name=patient.first_name or "",
                middle_name=patient.middle_name,
                last_name=patient.last_name,
                phone=patient.mobile_primary,
                date_of_birth=patient.date_of_birth,
                exclude_patient_id=patient.id,
            )

            patient = (
                Patient.objects.prefetch_related(
                    "guardians", "emergency_contacts", "consents", "identifiers"
                )
                .get(id=patient.id)
            )
            detail = PatientDetailSerializer(patient).data
            detail["duplicate_candidates"] = duplicates

            record_patient_audit(
                request,
                actor_user=actor_user,
                actor_role_code=role_code,
                action="patient.registered",
                resource_type="Patient",
                resource_id=patient.id,
                patient_id=patient.id,
                outcome=AuditOutcome.SUCCESS,
                after_snapshot={
                    "uhid": patient.uhid,
                    "identity_status": patient.identity_status,
                    "has_guardian": guardian_data is not None,
                    "has_emergency_contact": ec_data is not None,
                    "explicit_consent_count": len(validated_data.get("consents") or []),
                },
            )

            if actor_user_id is not None:
                maybe_enqueue_registration_fee_outbox(
                    patient=patient,
                    actor_user_id=actor_user_id,
                    correlation_id=getattr(request, "request_id", None),
                    occurred_at=now,
                )

            coordinator.complete_in_tx(
                claim=claim,
                response_status=201,
                response_body=detail,
            )
    except Exception:
        coordinator.release_on_failure(claim=claim)
        raise

    return PatientRegistrationResult(status_code=201, payload=detail)
