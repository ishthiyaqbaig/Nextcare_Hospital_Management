import uuid

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.administration.services import allocate_sequence_number
from apps.appointments.models import Appointment, AppointmentStatus
from apps.common.exceptions import NextCareApiError
from apps.iam.models import AccountState
from apps.patients.models import IdentityStatus

from .models import Encounter, EncounterStatus


def ensure_encounter(appointment_id: uuid.UUID | str, *, actor_user=None) -> Encounter:
    """Direct internal service ensuring exactly one canonical Encounter per Appointment.

    Designed for atomic invocation inside check-in transactions and safe lookup/reuse
    by downstream OPD, Nursing (A), and Prescription (A) services without HTTP loopback.
    """
    try:
        appt_uuid = (
            appointment_id
            if isinstance(appointment_id, uuid.UUID)
            else uuid.UUID(str(appointment_id))
        )
    except (ValueError, TypeError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message="Appointment was not found.",
            status_code=404,
        ) from exc

    with transaction.atomic():
        appt = (
            Appointment.objects.select_for_update(of=("self",))
            .select_related("patient", "doctor", "doctor__user", "department")
            .filter(id=appt_uuid)
            .first()
        )
        if appt is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Appointment was not found.",
                status_code=404,
            )

        if appt.patient.identity_status == IdentityStatus.MERGED:
            raise NextCareApiError(
                code="PATIENT_IDENTITY_MERGED",
                message="Cannot create an encounter for a merged patient identity.",
                status_code=409,
            )

        if (
            not appt.department.is_active
            or not appt.department.is_clinical
            or appt.doctor.department_id != appt.department_id
        ):
            raise NextCareApiError(
                code="ENCOUNTER_INVALID_CONTEXT",
                message="Appointment doctor and department must be active and consistent.",
                status_code=409,
            )

        if not appt.doctor.user.is_active or appt.doctor.user.account_state != AccountState.ACTIVE:
            raise NextCareApiError(
                code="DOCTOR_UNAVAILABLE",
                message="Appointment doctor account is inactive.",
                status_code=409,
            )

        existing = (
            Encounter.objects.select_for_update()
            .filter(appointment=appt)
            .first()
        )
        if existing is not None:
            if (
                existing.patient_id != appt.patient_id
                or existing.doctor_id != appt.doctor_id
                or existing.department_id != appt.department_id
            ):
                raise NextCareApiError(
                    code="ENCOUNTER_CONTEXT_MISMATCH",
                    message="Existing encounter references diverge from canonical appointment.",
                    status_code=409,
                )
            return existing

        if appt.status in (AppointmentStatus.CANCELLED, AppointmentStatus.NO_SHOW):
            raise NextCareApiError(
                code="APPOINTMENT_INVALID_TRANSITION",
                message=f"Cannot ensure encounter for '{appt.status}' appointment.",
                status_code=409,
            )

        encounter_number, _, _ = allocate_sequence_number(
            "ENCOUNTER", default_prefix="ENC", default_padding=6
        )
        try:
            with transaction.atomic():
                return Encounter.objects.create(
                    encounter_number=encounter_number,
                    patient=appt.patient,
                    appointment=appt,
                    doctor=appt.doctor,
                    department=appt.department,
                    visit_type=appt.visit_type,
                    status=EncounterStatus.DRAFT,
                    reason=appt.remarks,
                    created_by=actor_user,
                )
        except IntegrityError:
            # Concurrent check-in safety: fetch committed row under unique constraint
            return Encounter.objects.select_for_update().get(appointment=appt)


def start_encounter_from_queue(
    *,
    encounter_id: uuid.UUID,
    actor_user,
    actor_role_code: str,
    grant_department_id: uuid.UUID | None,
) -> Encounter:
    """Delegate queue 'start' clinical transition to Encounter with R-03 scope guard."""
    if actor_role_code != "R-03":
        raise PermissionDenied("Only authorized clinicians (R-03) may start encounters.")

    with transaction.atomic():
        encounter = (
            Encounter.objects.select_for_update()
            .filter(id=encounter_id)
            .first()
        )
        if encounter is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Linked encounter was not found.",
                status_code=404,
            )
        if grant_department_id is None or encounter.department_id != grant_department_id:
            raise PermissionDenied(
                "Cross-department encounter transition is not permitted."
            )
        if encounter.status == EncounterStatus.COMPLETED:
            raise NextCareApiError(
                code="INVALID_ENCOUNTER_STATE",
                message="Completed encounter cannot be restarted.",
                status_code=409,
            )
        if encounter.status == EncounterStatus.DRAFT:
            encounter.status = EncounterStatus.IN_PROGRESS
            encounter.started_at = encounter.started_at or timezone.now()
            encounter.save(update_fields=["status", "started_at", "updated_at"])
        return encounter


def complete_encounter_from_queue(
    *,
    encounter_id: uuid.UUID,
    actor_user,
    actor_role_code: str,
    grant_department_id: uuid.UUID | None,
) -> Encounter:
    """Delegate queue 'complete' clinical transition to Encounter with R-03 scope guard."""
    if actor_role_code != "R-03":
        raise PermissionDenied(
            "Only authorized clinicians (R-03) may complete encounters."
        )

    with transaction.atomic():
        encounter = (
            Encounter.objects.select_for_update()
            .filter(id=encounter_id)
            .first()
        )
        if encounter is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Linked encounter was not found.",
                status_code=404,
            )
        if grant_department_id is None or encounter.department_id != grant_department_id:
            raise PermissionDenied(
                "Cross-department encounter transition is not permitted."
            )
        if encounter.status != EncounterStatus.IN_PROGRESS:
            raise NextCareApiError(
                code="INVALID_ENCOUNTER_STATE",
                message=(
                    f"Encounter with status '{encounter.status}' cannot be completed "
                    "before starting."
                ),
                status_code=409,
            )
        now = timezone.now()
        encounter.status = EncounterStatus.COMPLETED
        encounter.completed_at = encounter.completed_at or now
        encounter.save(update_fields=["status", "completed_at", "updated_at"])
        return encounter
