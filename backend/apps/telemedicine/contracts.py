"""Typed FR-TEL contracts for FR-APT, FR-OPD, FR-EMR, FR-RX, FR-BIL, FR-POR, and FR-RUR."""

from __future__ import annotations

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.administration.models import ServiceCatalog
from apps.administration.services import allocate_sequence_number, resolve_active_tariff
from apps.appointments.models import (
    ACTIVE_APPOINTMENT_STATUSES,
    Appointment,
    AppointmentStatus,
    BookingSource,
    DoctorProfile,
    VisitType,
)
from apps.common.exceptions import NextCareApiError
from apps.patients.models import ConsentStatus

from .adapters import validate_provider_and_regulatory_readiness
from .models import (
    TelemedicineBookingMode,
    TelemedicineConsultation,
    TelemedicineConsultationStatus,
    TelemedicineModality,
)

FR_TEL_OUTBOX_EVENTS = (
    "tel.consultation.booked.v1",
    "tel.consultation.started.v1",
    "tel.consultation.completed.v1",
    "tel.consultation.cancelled.v1",
    "billing.charge_requested.v1",
)

FR_TEL_REALTIME_CONTRACT = {
    "events": (
        "tel.consultation.updated",
        "tel.session.updated",
    ),
    "zero_phi_enforced": True,
}

FR_TEL_PENDING_DEPENDENCY_GAPS = (
    "External Video SDK / Vendor Adapter: No live third-party WebRTC/video vendor SDK or credentials are configured by default; session provisioning and join-token issuance use TelemedicineVideoProviderAdapter and fail closed with HTTP 424 TELEMEDICINE_PROVIDER_UNAVAILABLE / TELEMEDICINE_REGULATORY_APPROVAL_REQUIRED unless a documented external adapter and regulatory approval reference are configured.",
    "External Provider Session/Room Revocation: Default fail-closed adapter does not support remote vendor room eviction on consent withdrawal; local TelemedicineParticipantAccess tokens and active Consultation/Appointment records revoke/terminate atomically while remote room termination requires vendor SDK webhook/API support (TELEMEDICINE_PROVIDER_REVOCATION_UNAVAILABLE).",
    "External Patient Portal Online Pre-Payment (FR-PAY): Teleconsultation charges emit canonical billing.charge_requested.v1 (charge_key='tel-consult') to FR-BIL; online self-service payment gateway collection remains fail-closed in FR-POR.",
    "FR-COM Teleconsultation Reminders: Appointment/teleconsultation notifications persist via canonical apps.notifications; external SMS/WhatsApp reminders fail closed with HTTP 424 FR_COM_PROVIDER_UNAVAILABLE until approved external gateway credentials are configured.",
)


def dispatch_rural_assisted_request(*, request, rural_request, actor) -> TelemedicineConsultation:
    """Contract entrypoint invoked by FR-RUR when dispatching AssistedTelemedicineRequest.

    Enforces:
    - Currently granted, non-expired PatientConsent.
    - Active, regulatory-approved TelemedicineProviderConfig.
    - Assigned bookable doctor inside the request department.
    - Active ServiceCatalog + Tariff prerequisite when configured.
    - Atomic 1:1 TelemedicineConsultation creation preventing duplicate dispatch.
    """
    existing = (
        TelemedicineConsultation.objects.select_related("appointment", "doctor", "patient")
        .filter(rural_request=rural_request)
        .first()
    )
    if existing is not None:
        return existing

    consent = rural_request.consent_record
    if (
        consent is None
        or consent.patient_id != rural_request.patient_id
        or consent.consent_status != ConsentStatus.GRANTED
        or (consent.valid_until is not None and consent.valid_until <= timezone.now())
    ):
        raise NextCareApiError(
            code="CONSENT_NOT_GRANTED",
            message="Assisted telemedicine requires valid granted patient consent.",
            status_code=409,
        )

    provider_cfg = validate_provider_and_regulatory_readiness(rural_request.hospital)
    doctor_ref = rural_request.preferred_doctor
    if doctor_ref is None:
        raise NextCareApiError(
            code="DOCTOR_REQUIRED_FOR_TELEMEDICINE_DISPATCH",
            message="An active bookable doctor in the target department is required to dispatch assisted telemedicine.",
            status_code=409,
        )

    try:
        with transaction.atomic():
            doctor = (
                DoctorProfile.objects.select_for_update(of=("self",))
                .select_related("default_service")
                .get(id=doctor_ref.id)
            )
            if not doctor.is_available_for_booking or doctor.department_id != rural_request.department_id:
                raise NextCareApiError(
                    code="DOCTOR_REQUIRED_FOR_TELEMEDICINE_DISPATCH",
                    message="An active bookable doctor in the target department is required to dispatch assisted telemedicine.",
                    status_code=409,
                )

            service = doctor.default_service or ServiceCatalog.objects.filter(
                service_code="CONS-OPD-GEN", is_active=True
            ).first()
            if service is None:
                raise NextCareApiError(
                    code="SERVICE_NOT_CONFIGURED",
                    message="No active teleconsultation ServiceCatalog entry is configured for dispatch.",
                    status_code=422,
                )
            resolve_active_tariff(service_code=service.service_code, payer_category="SELF_PAY")

            now = timezone.now()
            slot_start = now + timedelta(minutes=1)
            slot_end = slot_start + timedelta(minutes=max(10, doctor.consultation_duration_minutes))

            if Appointment.objects.filter(
                doctor=doctor,
                status__in=ACTIVE_APPOINTMENT_STATUSES,
                start_at__lt=slot_end,
                end_at__gt=slot_start,
            ).exists():
                raise NextCareApiError(
                    code="TELEMEDICINE_DISPATCH_CONFLICT",
                    message="Doctor slot conflicts with an active appointment during FR-RUR dispatch.",
                    status_code=409,
                )

            appt_num, _, _ = allocate_sequence_number(
                "APPOINTMENT", default_prefix="APT", default_padding=6
            )
            appt = Appointment.objects.create(
                appointment_number=appt_num,
                patient=rural_request.patient,
                doctor=doctor,
                department=rural_request.department,
                service=service,
                service_code=service.service_code,
                appointment_date=timezone.localdate(slot_start),
                start_at=slot_start,
                end_at=slot_end,
                visit_type=VisitType.NEW,
                booking_source=BookingSource.ASSISTED,
                status=AppointmentStatus.CONFIRMED,
                remarks=f"FR-RUR assisted dispatch {rural_request.request_number}",
                booked_by=actor.user,
                approved_by=actor.user,
                approved_at=now,
            )
            tel_num, _, _ = allocate_sequence_number(
                "TELEMEDICINE_SESSION", default_prefix="TEL", default_padding=6
            )
            consult = TelemedicineConsultation.objects.create(
                consultation_number=tel_num,
                hospital=rural_request.hospital,
                patient=rural_request.patient,
                doctor=doctor,
                department=rural_request.department,
                appointment=appt,
                rural_request=rural_request,
                consent_record=consent,
                provider_config=provider_cfg,
                service=service,
                service_code=service.service_code,
                payer_category="SELF_PAY",
                booking_mode=TelemedicineBookingMode.ASSISTED_RURAL,
                modality=TelemedicineModality.VIDEO,
                status=TelemedicineConsultationStatus.CONFIRMED,
                provider_adapter_key=provider_cfg.adapter_key,
                chief_complaint=rural_request.clinical_summary[:300],
                created_by=actor.user,
                updated_by=actor.user,
            )
    except IntegrityError as exc:
        raise NextCareApiError(
            code="TELEMEDICINE_DISPATCH_CONFLICT",
            message="Slot overlap or duplicate dispatch conflict occurred during FR-RUR telemedicine handoff.",
            status_code=409,
        ) from exc

    return consult
