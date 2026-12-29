import uuid

from django.db import transaction
from django.utils import timezone

from apps.administration.services import allocate_sequence_number
from apps.common.exceptions import NextCareApiError
from apps.integration.models import IntegrationOutbox
from apps.integration.services import schedule_outbox_dispatch

from .models import (
    ImagingOrder,
    ImagingOrderEvent,
    ImagingReport,
    ImagingReportStatus,
    ImagingReportVersion,
)


def hospital_id_for_grant(grant):
    hospital = getattr(getattr(grant, "user_role", None), "department", None)
    if hospital is None:
        raise NextCareApiError(
            code="HOSPITAL_SCOPE_REQUIRED",
            message="A hospital-scoped workspace grant is required.",
            status_code=403,
        )
    return hospital.hospital_id


def _number(document_type, prefix):
    number, _, _ = allocate_sequence_number(
        document_type, default_prefix=prefix, default_padding=6
    )
    return number


@transaction.atomic
def create_order(
    *,
    hospital_id,
    patient,
    encounter,
    procedure,
    ordering_department,
    radiology_department,
    actor,
    data,
):
    order, created = ImagingOrder.objects.select_for_update().get_or_create(
        hospital_id=hospital_id,
        idempotency_key=data["idempotency_key"],
        defaults={
            "order_number": _number("RAD_ORDER", "RAD"),
            "patient": patient,
            "encounter": encounter,
            "procedure": procedure,
            "ordered_by": actor,
            "ordering_department": ordering_department,
            "radiology_department": radiology_department,
            "priority": data["priority"],
            "clinical_indication": data["clinical_indication"],
            "instructions": data["instructions"],
            "created_by": actor,
        },
    )
    if not created:
        if order.patient_id != patient.id or order.procedure_id != procedure.id:
            raise NextCareApiError(
                code="IDEMPOTENCY_CONFLICT",
                message="Idempotency key was used for a different imaging order.",
                status_code=409,
            )
        return order
    order.full_clean()
    order.save()
    ImagingOrderEvent.objects.create(
        order=order, to_status=order.status, reason="order_created", actor=actor
    )
    return order


@transaction.atomic
def transition(
    order, *, to_status, actor, reason="", scheduled_for=None, preparation=None
):
    order = ImagingOrder.objects.select_for_update().get(pk=order.pk)
    allowed = {
        "ordered": {"scheduled", "cancelled"},
        "scheduled": {"prepared", "in_progress", "cancelled"},
        "prepared": {"in_progress", "cancelled"},
        "in_progress": {"completed", "cancelled"},
        "completed": {"reported"},
        "reported": {"approved"},
        "approved": {"released"},
        "released": {"reported"},
    }
    if to_status not in allowed.get(order.status, set()):
        raise NextCareApiError(
            code="INVALID_RADIOLOGY_TRANSITION",
            message=f"Cannot transition {order.status} to {to_status}.",
            status_code=409,
        )
    if to_status == "cancelled" and not reason.strip():
        raise NextCareApiError(
            code="CANCELLATION_REASON_REQUIRED",
            message="A cancellation reason is required.",
            status_code=400,
        )
    previous = order.status
    order.status = to_status
    if scheduled_for is not None:
        order.scheduled_for = scheduled_for
    if preparation:
        order.preparation_status, order.preparation_notes = preparation
    if to_status == "completed":
        order.completed_at, order.completed_by = timezone.now(), actor
    if to_status == "cancelled":
        order.cancelled_at, order.cancelled_by, order.cancellation_reason = (
            timezone.now(),
            actor,
            reason,
        )
    order.save()
    ImagingOrderEvent.objects.create(
        order=order,
        from_status=previous,
        to_status=to_status,
        reason=reason,
        actor=actor,
    )
    return order


@transaction.atomic
def create_report(order, actor, draft):
    report, created = ImagingReport.objects.select_for_update().get_or_create(
        hospital=order.hospital,
        order=order,
        defaults={"report_number": _number("RAD_REPORT", "RADR"), "created_by": actor},
    )
    if not created:
        return report
    ImagingReportVersion.objects.create(
        report=report, version=1, authored_by=actor, **draft
    )
    transition(order, to_status="reported", actor=actor, reason="report_drafted")
    return report


@transaction.atomic
def approve_report(report, actor):
    report = ImagingReport.objects.select_for_update().get(pk=report.pk)
    version = report.versions.get(version=report.current_version)
    if report.status != ImagingReportStatus.DRAFT:
        raise NextCareApiError(
            code="REPORT_NOT_DRAFT",
            message="Only draft reports may be approved.",
            status_code=409,
        )
    report.status, report.approved_by, report.approved_at = (
        ImagingReportStatus.APPROVED,
        actor,
        timezone.now(),
    )
    report.save()
    version.status, version.approved_by, version.approved_at = (
        ImagingReportStatus.APPROVED,
        actor,
        report.approved_at,
    )
    version.save()
    transition(
        report.order, to_status="approved", actor=actor, reason="report_approved"
    )
    return report


@transaction.atomic
def release_report(report, actor):
    report = ImagingReport.objects.select_for_update().get(pk=report.pk)
    if report.status != ImagingReportStatus.APPROVED:
        raise NextCareApiError(
            code="REPORT_NOT_APPROVED",
            message="Only approved reports may be released.",
            status_code=409,
        )
    now = timezone.now()
    report.status, report.released_by, report.released_at = (
        ImagingReportStatus.RELEASED,
        actor,
        now,
    )
    report.save()
    version = report.versions.get(version=report.current_version)
    version.status, version.released_at = ImagingReportStatus.RELEASED, now
    version.save()
    transition(
        report.order, to_status="released", actor=actor, reason="report_released"
    )
    event_id = uuid.uuid4()
    correlation_id = uuid.uuid4()
    procedure = report.order.procedure
    service = procedure.service
    outbox, created = IntegrationOutbox.objects.get_or_create(
        aggregate_type="ImagingReport",
        aggregate_id=report.id,
        event_type="billing.charge_requested.v1",
        defaults={
            "event_id": event_id,
            "payload": {
                "event_id": str(event_id),
                "source_module": "FR-RAD",
                "source_record_id": str(report.id),
                "charge_key": "radiology-study",
                "patient_id": str(report.order.patient_id),
                "encounter_id": str(report.order.encounter_id),
                "service_code": service.service_code,
                "description": f"Radiology study: {procedure.name}"[:240],
                "quantity": "1.000",
                "discount_amount": "0.00",
                "tax_code": service.tax_code,
                "performed_at": now.isoformat(),
                "ordered_by_user_id": str(report.order.ordered_by_id),
                "approved_by_user_id": (
                    str(report.approved_by_id) if report.approved_by_id else None
                ),
                "idempotency_key": f"rad-report-{report.id}",
                "correlation_id": str(correlation_id),
            },
            "occurred_at": now,
            "available_at": now,
            "correlation_id": correlation_id,
        },
    )
    if created:
        transaction.on_commit(lambda oid=outbox.id: schedule_outbox_dispatch(oid))
    from apps.notifications.services import notify_patient_event
    notify_patient_event(patient_id=report.order.patient_id, hospital_id=report.order.hospital_id,
        department_id=report.order.ordering_department_id, event_type="rad.report_released",
        event_key=f"rad-report-{report.id}-v{report.current_version}", title="Imaging report available",
        message="An approved imaging report is available in the patient portal.", resource_type="ImagingReport",
        resource_id=report.id, module_code="FR-RAD", action_path="/portal/patient", created_by=actor)
    return report


@transaction.atomic
def amend_report(report, actor, draft):
    report = ImagingReport.objects.select_for_update().get(pk=report.pk)
    if report.status != ImagingReportStatus.RELEASED:
        raise NextCareApiError(
            code="REPORT_NOT_RELEASED",
            message="Only a released report can be amended.",
            status_code=409,
        )
    old = report.versions.get(version=report.current_version)
    old.status = ImagingReportStatus.SUPERSEDED
    old.save(update_fields=["status"])
    report.current_version += 1
    report.status = ImagingReportStatus.DRAFT
    report.approved_by = report.approved_at = report.released_by = (
        report.released_at
    ) = None
    report.save()
    ImagingReportVersion.objects.create(
        report=report, version=report.current_version, authored_by=actor, **draft
    )
    transition(report.order, to_status="reported", actor=actor, reason="report_amended")
    return report
