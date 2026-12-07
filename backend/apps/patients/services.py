import uuid
from dataclasses import dataclass
from typing import Any

from django.apps import apps as django_apps
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.exceptions import AuthenticationFailed, ValidationError

from apps.administration.models import HospitalProfile
from apps.audit.models import AuditOutcome
from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import compute_request_sha256
from apps.common.queries import parse_ordering_param
from apps.iam.models import AccountState, PermissionAction, User, UserSession
from apps.iam.permissions import check_portal_permission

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
    return compute_request_sha256(validated_data)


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
    allow_partial_name: bool = False,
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
        if allow_partial_name:
            filters |= Q(normalized_name__icontains=norm_name)
        else:
            filters |= Q(normalized_name=norm_name)
    if date_of_birth is not None:
        if first_name and not allow_partial_name:
            filters |= Q(date_of_birth=date_of_birth, first_name__iexact=first_name.strip())
        elif allow_partial_name:
            filters |= Q(date_of_birth=date_of_birth)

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
        if norm_name:
            if candidate.normalized_name == norm_name:
                matched_on.append("full_name")
                score += 40
            elif allow_partial_name and norm_name in candidate.normalized_name:
                matched_on.append("name_partial")
                score += 25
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


def _patient_detail_queryset():
    return Patient.objects.prefetch_related(
        Prefetch(
            "guardians",
            queryset=PatientGuardian.objects.filter(is_active=True).order_by(
                "-is_primary", "created_at"
            ),
        ),
        Prefetch(
            "emergency_contacts",
            queryset=PatientEmergencyContact.objects.filter(is_active=True).order_by(
                "priority_order", "created_at"
            ),
        ),
        "consents",
        "identifiers",
    )


def _resolve_active_hospital() -> HospitalProfile:
    hospital = HospitalProfile.objects.filter(is_active=True).order_by("created_at").first()
    if hospital is None:
        raise ValueError("No active HospitalProfile is configured.")
    return hospital


def _build_pre_replay_auth_check(request, *, actor_user_id):
    def _verify():
        if actor_user_id is None:
            raise AuthenticationFailed("Authentication credentials were invalid or missing.")
        fresh_user = User.objects.filter(id=actor_user_id).first()
        if (
            fresh_user is None
            or not fresh_user.is_active
            or fresh_user.account_state != AccountState.ACTIVE
        ):
            raise AuthenticationFailed("User account is inactive.")

        auth_session = getattr(request, "auth", None)
        if auth_session is None:
            raise AuthenticationFailed("Session tracking record is missing.")

        if getattr(auth_session, "pk", None) is not None:
            fresh_session = UserSession.objects.filter(
                id=auth_session.pk,
                user=fresh_user,
                revoked_at__isnull=True,
                expires_at__gt=timezone.now(),
            ).first()
            if fresh_session is None:
                raise AuthenticationFailed("Session has expired or been revoked.")
            request.user = fresh_user
            request.auth = fresh_session
            check_portal_permission(
                request,
                required_permissions=[("FR-PAT", "patient", PermissionAction.CREATE)],
                allowed_workspaces=("reception",),
                allowed_role_codes=("R-05",),
                audit_module_code="FR-PAT",
                audit_resource_type="Patient",
            )

    return _verify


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
    if getattr(coordinator, "uses_shared_idempotency", False):
        claim: IdempotencyClaim = coordinator.acquire_or_replay(
            scope="FR-PAT:register",
            actor_user_id=actor_user_id,
            actor_user=actor_user,
            idempotency_key=idempotency_key,
            request_sha256=fingerprint,
            pre_replay_check=_build_pre_replay_auth_check(
                request, actor_user_id=actor_user_id
            ),
        )
    else:
        claim = coordinator.acquire_or_replay(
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

            patient = _patient_detail_queryset().get(id=patient.id)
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

            if django_apps.is_installed("apps.notifications"):
                from apps.notifications.services import try_notify_scoped_recipients

                try_notify_scoped_recipients(
                    workspace_slug="reception",
                    required_permission=("FR-PAT", "patient", PermissionAction.VIEW),
                    event_type="pat.registered",
                    event_key=f"pat-reg-{patient.id}",
                    title=f"Patient {patient.uhid} registered",
                    message="Patient registration completed and UHID assigned.",
                    resource_type="patient",
                    resource_id=patient.id,
                    module_code="FR-PAT",
                    action_path="/portal/reception",
                    correlation_id=getattr(request, "request_id", None),
                    created_by=actor_user,
                )

            coordinator.complete_in_tx(
                claim=claim,
                response_status=201,
                response_body=detail,
            )
    except Exception as exc:
        if getattr(coordinator, "uses_shared_idempotency", False):
            err_code = getattr(exc, "code", None) or exc.__class__.__name__
            coordinator.release_on_failure(claim=claim, error_code=str(err_code))
        else:
            coordinator.release_on_failure(claim=claim)
        raise

    return PatientRegistrationResult(status_code=201, payload=detail)


PATIENT_ALLOWED_ORDERINGS = (
    "-registered_at",
    "registered_at",
    "uhid",
    "-uhid",
    "first_name",
    "-first_name",
)

PATCH_PATIENT_ATTR_MAP = {
    "first_name": "first_name",
    "middle_name": "middle_name",
    "last_name": "last_name",
    "date_of_birth": "date_of_birth",
    "approximate_age": "age_years_estimate",
    "sex": "sex_at_registration",
    "gender_identity": "gender_identity",
    "blood_group": "blood_group",
    "phone": "mobile_primary",
    "mobile_secondary": "mobile_secondary",
    "email": "email",
    "preferred_language": "preferred_language",
    "address_line": "address_line_1",
    "address_line_2": "address_line_2",
    "village": "village_or_locality",
    "mandal": "mandal_or_taluk",
    "district": "district",
    "state": "state",
    "pin_code": "pin_code",
}


def _parse_patient_uuid(raw_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(raw_id))
    except (ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Patient was not found.",
            status_code=404,
        ) from exc


def get_patient_detail_or_404(patient_id_raw: str) -> Patient:
    patient_uuid = _parse_patient_uuid(patient_id_raw)
    hospital = _resolve_active_hospital()
    patient = _patient_detail_queryset().filter(id=patient_uuid, hospital=hospital).first()
    if patient is None:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Patient was not found.",
            status_code=404,
        )
    return patient


def list_patients_queryset(request):
    hospital = _resolve_active_hospital()
    qs = Patient.objects.filter(hospital=hospital)

    search = (request.query_params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(uhid__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(normalized_name__icontains=" ".join(search.lower().split()))
            | Q(mobile_primary__icontains=search)
        )

    identity_status = (request.query_params.get("identity_status") or "").strip()
    if identity_status:
        if identity_status not in IdentityStatus.values:
            raise ValidationError(
                {
                    "identity_status": (
                        f"Unsupported identity_status '{identity_status}'. "
                        f"Allowed: {', '.join(IdentityStatus.values)}."
                    )
                }
            )
        qs = qs.filter(identity_status=identity_status)

    ordering = parse_ordering_param(
        request,
        allowed=PATIENT_ALLOWED_ORDERINGS,
        default="-registered_at",
    )
    return qs.order_by(ordering, "id")


def _snapshot_patient_state(patient: Patient) -> dict[str, Any]:
    active_guardian = patient.guardians.filter(is_active=True).order_by("-is_primary", "created_at").first()
    active_ec = patient.emergency_contacts.filter(is_active=True).order_by("priority_order", "created_at").first()
    return {
        "uhid": patient.uhid,
        "first_name": patient.first_name,
        "middle_name": patient.middle_name,
        "last_name": patient.last_name,
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "approximate_age": patient.age_years_estimate,
        "sex": patient.sex_at_registration,
        "gender_identity": patient.gender_identity,
        "blood_group": patient.blood_group,
        "phone": patient.mobile_primary,
        "mobile_secondary": patient.mobile_secondary,
        "email": patient.email,
        "preferred_language": patient.preferred_language,
        "address_line": patient.address_line_1,
        "address_line_2": patient.address_line_2,
        "village": patient.village_or_locality,
        "mandal": patient.mandal_or_taluk,
        "district": patient.district,
        "state": patient.state,
        "pin_code": patient.pin_code,
        "guardian": (
            {
                "full_name": active_guardian.guardian_name,
                "relationship": active_guardian.relationship,
                "phone": active_guardian.mobile,
                "is_legal_guardian": active_guardian.is_legal_guardian,
            }
            if active_guardian
            else None
        ),
        "emergency_contact": (
            {
                "contact_name": active_ec.contact_name,
                "relationship": active_ec.relationship,
                "phone": active_ec.phone,
            }
            if active_ec
            else None
        ),
    }


def update_patient(
    request,
    *,
    patient_id_raw: str,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    """Update permitted patient demographics/contacts atomically with before/after audit."""
    patient_uuid = _parse_patient_uuid(patient_id_raw)
    actor_user = getattr(request, "user", None)
    auth_session = getattr(request, "auth", None)
    actor_user_id = getattr(actor_user, "id", None)
    role_code = (
        auth_session.active_grant.user_role.role.code
        if auth_session and getattr(auth_session, "active_grant", None)
        else ""
    )

    with transaction.atomic():
        hospital = _resolve_active_hospital()
        patient = (
            Patient.objects.select_for_update()
            .filter(id=patient_uuid, hospital=hospital)
            .first()
        )
        if patient is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Patient was not found.",
                status_code=404,
            )
        if patient.identity_status == IdentityStatus.MERGED:
            raise NextCareApiError(
                code="PATIENT_MERGED_IMMUTABLE",
                message="Merged patient records cannot be modified.",
                status_code=409,
            )

        before_snapshot = _snapshot_patient_state(patient)

        for api_key, model_attr in PATCH_PATIENT_ATTR_MAP.items():
            if api_key in validated_data:
                setattr(patient, model_attr, validated_data[api_key])

        if (
            patient.patient_type == PatientType.REGULAR
            and patient.date_of_birth is None
            and patient.age_years_estimate is None
        ):
            raise ValidationError(
                {"date_of_birth": ["Patient must retain either date_of_birth or approximate_age."]}
            )

        patient.updated_by_id = actor_user_id
        try:
            patient.full_clean()
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc
        patient.save()

        if "guardian" in validated_data:
            guardian_data = validated_data["guardian"]
            active_guardian = (
                PatientGuardian.objects.filter(patient=patient, is_active=True)
                .order_by("-is_primary", "created_at")
                .first()
            )
            if guardian_data is None:
                PatientGuardian.objects.filter(patient=patient, is_active=True).update(
                    is_active=False, updated_at=timezone.now()
                )
            elif active_guardian is not None:
                active_guardian.guardian_name = guardian_data["full_name"]
                active_guardian.relationship = guardian_data.get("relationship")
                active_guardian.mobile = guardian_data.get("phone")
                active_guardian.email = guardian_data.get("email")
                active_guardian.address = guardian_data.get("address")
                active_guardian.is_primary = guardian_data.get("is_primary", True)
                active_guardian.is_legal_guardian = guardian_data.get(
                    "is_legal_guardian", False
                )
                active_guardian.save()
            else:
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

        if "emergency_contact" in validated_data:
            ec_data = validated_data["emergency_contact"]
            active_ec = (
                PatientEmergencyContact.objects.filter(patient=patient, is_active=True)
                .order_by("priority_order", "created_at")
                .first()
            )
            if ec_data is None:
                PatientEmergencyContact.objects.filter(patient=patient, is_active=True).update(
                    is_active=False, updated_at=timezone.now()
                )
            elif active_ec is not None:
                active_ec.contact_name = ec_data["contact_name"]
                active_ec.relationship = ec_data.get("relationship")
                active_ec.phone = ec_data.get("phone")
                active_ec.priority_order = ec_data.get("priority_order", 1)
                active_ec.save()
            else:
                PatientEmergencyContact.objects.create(
                    patient=patient,
                    contact_name=ec_data["contact_name"],
                    relationship=ec_data.get("relationship"),
                    phone=ec_data.get("phone"),
                    priority_order=ec_data.get("priority_order", 1),
                )

        patient = _patient_detail_queryset().get(id=patient.id)
        after_snapshot = _snapshot_patient_state(patient)

        record_patient_audit(
            request,
            actor_user=actor_user,
            actor_role_code=role_code,
            action="patient.updated",
            resource_type="Patient",
            resource_id=patient.id,
            patient_id=patient.id,
            outcome=AuditOutcome.SUCCESS,
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
        )

    return PatientDetailSerializer(patient).data


def search_duplicate_candidates(request) -> list[dict[str, Any]]:
    """Run standalone advisory duplicate candidate lookup (`GET /api/v1/patients/duplicate-candidates/`)."""
    name = " ".join((request.query_params.get("name") or "").split())
    phone = (request.query_params.get("phone") or "").strip() or None
    dob_raw = (request.query_params.get("date_of_birth") or "").strip()

    parsed_dob = None
    if dob_raw:
        parsed_dob = parse_date(dob_raw)
        if parsed_dob is None:
            raise ValidationError(
                {"date_of_birth": ["Enter a valid date in YYYY-MM-DD format."]}
            )

    if not name and not phone and parsed_dob is None:
        raise ValidationError(
            {"filters": ["Provide at least one filter: name, phone, or date_of_birth."]}
        )

    hospital = _resolve_active_hospital()
    return find_advisory_duplicates(
        hospital=hospital,
        first_name=name,
        middle_name=None,
        last_name=None,
        phone=phone,
        date_of_birth=parsed_dob,
        limit=50,
        allow_partial_name=True,
    )
