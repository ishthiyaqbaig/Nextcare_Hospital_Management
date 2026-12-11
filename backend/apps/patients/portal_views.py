import uuid
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from apps.appointments.models import (
    ACTIVE_APPOINTMENT_STATUSES,
    ACTIVE_QUEUE_TOKEN_STATUSES,
    Appointment,
    QueueToken,
)
from apps.appointments.serializers import DoctorProfileSerializer
from apps.appointments.services import (
    cancel_patient_own_appointment,
    get_doctor_availability,
    list_patient_portal_doctors,
    submit_patient_appointment_request,
)
from apps.audit.models import AuditOutcome
from apps.billing.models import Invoice, InvoiceStatus
from apps.billing.pdf import render_invoice_pdf
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.pdf import PdfBinaryRenderer, format_ist_datetime
from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.emr.models import (
    AllergyStatus,
    ClinicalDiagnosis,
    ClinicalNote,
    DiagnosisStatus,
    NoteStatus,
    PatientAllergy,
)
from apps.emr.pdf import render_emr_discharge_summary_pdf
from apps.iam.models import AccountState, IdentityType, PermissionAction
from apps.iam.permissions import PortalPermission
from apps.laboratory.models import LabReport, LabReportStatus
from apps.laboratory.pdf import render_lab_report_pdf
from apps.opd.models import (
    Encounter,
    EncounterStatus,
    OpdFollowUpPlan,
    OpdMedicalCertificate,
    OpdReferral,
)
from apps.opd.pdf import render_medical_certificate_pdf
from apps.payments.models import Payment, PaymentStatus
from apps.payments.pdf import render_payment_receipt_pdf
from apps.prescriptions.models import PrescriptionStatus
from apps.prescriptions.pdf import render_prescription_pdf
from apps.prescriptions.services import consistent_prescriptions

from .models import IdentityStatus, Patient
from .portal_serializers import (
    PatientPortalAppointmentCancelSerializer,
    PatientPortalAppointmentRequestSerializer,
    PatientPortalAppointmentSerializer,
    PatientPortalClinicalRecordsSerializer,
    PatientPortalInvoiceSerializer,
    PatientPortalLabReportSerializer,
    PatientPortalOverviewSerializer,
    PatientPortalPaymentSerializer,
    PatientPortalPrescriptionSerializer,
    PatientPortalProfileSerializer,
    PatientPortalQueueSerializer,
)

PATIENT_VISIBLE_INVOICE_STATUSES = (
    InvoiceStatus.FINAL,
    InvoiceStatus.PART_PAID,
    InvoiceStatus.PAID,
    InvoiceStatus.ADJUSTED,
)
PATIENT_VISIBLE_PRESCRIPTION_STATUSES = (PrescriptionStatus.FINALIZED,)
PATIENT_VISIBLE_PAYMENT_STATUSES = (
    PaymentStatus.COMPLETED,
    PaymentStatus.REFUNDED,
)


def _parse_uuid_or_404(raw_id: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(raw_id))
    except (TypeError, ValueError) as exc:
        raise NextCareApiError(
            code="RESOURCE_NOT_FOUND",
            message=f"{label} was not found.",
            status_code=404,
        ) from exc


def _resolve_authenticated_patient(request) -> Patient:
    """Resolve the active linked Patient strictly from the server-authenticated user."""
    user = getattr(request, "user", None)
    if (
        not user
        or not getattr(user, "is_authenticated", False)
        or not user.is_active
        or user.account_state != AccountState.ACTIVE
        or user.identity_type != IdentityType.PATIENT
    ):
        raise PermissionDenied("Active patient identity is required.")

    patient = Patient.objects.filter(portal_user=user).first()
    if (
        patient is None
        or patient.identity_status == IdentityStatus.MERGED
        or patient.merged_into_patient_id is not None
    ):
        record_audit_event(
            request=request,
            actor_user=user,
            actor_role_code="R-14",
            action="fr_por.unmapped_patient_denied",
            module_code="FR-POR",
            resource_type="Patient",
            outcome=AuditOutcome.DENIED,
            reason="missing_or_merged_patient_profile",
        )
        raise PermissionDenied("No active patient profile is linked to this account.")

    return patient


class BasePatientPortalView(APIView):
    """Common centralized IAM + SELF-scope permission configuration for FR-POR."""

    permission_classes = [PortalPermission]
    required_permissions = [("FR-POR", "own_records", PermissionAction.VIEW)]
    allowed_workspaces = ("patient",)
    allowed_role_codes = ("R-14",)
    audit_module_code = "FR-POR"
    audit_resource_type = "PatientPortal"


class PatientPortalMeView(BasePatientPortalView):
    """Return authenticated patient's own profile (`GET /api/v1/patient/me/`)."""

    @extend_schema(
        summary="Get own patient portal profile (FR-POR)",
        responses={200: PatientPortalProfileSerializer, 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        return api_success(PatientPortalProfileSerializer(patient).data)


class PatientPortalOverviewView(BasePatientPortalView):
    """Return real aggregated summaries for the authenticated patient."""

    @extend_schema(
        summary="Get own patient portal overview summary (FR-POR)",
        responses={200: PatientPortalOverviewSerializer, 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        today_ist = timezone.localdate()

        upcoming_appts_qs = Appointment.objects.select_related(
            "department", "doctor", "doctor__user"
        ).filter(
            patient=patient,
            appointment_date__gte=today_ist,
            status__in=ACTIVE_APPOINTMENT_STATUSES,
        ).order_by("appointment_date", "start_at")

        active_queue_qs = QueueToken.objects.select_related(
            "department", "doctor", "doctor__user"
        ).filter(
            patient=patient,
            queue_date=today_ist,
            status__in=ACTIVE_QUEUE_TOKEN_STATUSES,
        ).order_by("priority", "sequence_number", "-created_at")

        finalized_rx_count = consistent_prescriptions().filter(
            patient=patient,
            status__in=PATIENT_VISIBLE_PRESCRIPTION_STATUSES,
        ).count()

        visible_invoices_qs = Invoice.objects.filter(
            patient_id=patient.id,
            status__in=PATIENT_VISIBLE_INVOICE_STATUSES,
        )
        invoice_agg = visible_invoices_qs.aggregate(
            outstanding=Coalesce(Sum("balance_due"), Decimal("0.00"))
        )
        visible_payments_qs = Payment.objects.filter(
            patient_id=patient.id,
            status=PaymentStatus.COMPLETED,
        )
        payment_agg = visible_payments_qs.aggregate(
            total_paid=Coalesce(Sum("amount"), Decimal("0.00"))
        )

        payload = PatientPortalOverviewSerializer(
            {
                "profile": patient,
                "upcoming_appointments_count": upcoming_appts_qs.count(),
                "active_queue_tokens_count": active_queue_qs.count(),
                "finalized_prescriptions_count": finalized_rx_count,
                "finalized_invoices_count": visible_invoices_qs.count(),
                "outstanding_balance_inr": invoice_agg["outstanding"],
                "payments_count": visible_payments_qs.count(),
                "total_paid_inr": payment_agg["total_paid"],
                "latest_appointment": upcoming_appts_qs.first(),
                "active_queue_token": active_queue_qs.first(),
            }
        ).data
        return api_success(payload)


class PatientPortalDoctorListView(BasePatientPortalView):
    """List bookable doctors and schedules for authenticated patient requests (`FR-POR`)."""

    @extend_schema(
        summary="List bookable doctors for patient appointment request (FR-POR)",
        parameters=[
            OpenApiParameter(name="department_id", required=False, type=str),
            OpenApiParameter(name="search", required=False, type=str),
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: DoctorProfileSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        _resolve_authenticated_patient(request)
        queryset = list_patient_portal_doctors(request)
        return paginate_queryset(queryset, request, DoctorProfileSerializer)


class PatientPortalAvailabilityView(BasePatientPortalView):
    """Inspect IST slot availability for patient appointment booking requests (`FR-POR`)."""

    @extend_schema(
        summary="Get doctor IST availability for patient appointment request (FR-POR)",
        parameters=[
            OpenApiParameter(name="doctor_id", required=True, type=str),
            OpenApiParameter(name="date", required=True, type=str),
            OpenApiParameter(name="department_id", required=False, type=str),
        ],
        responses={200: dict, 400: dict, 401: dict, 403: dict, 404: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        _resolve_authenticated_patient(request)
        payload = get_doctor_availability(request)
        return api_success(payload, request=request)


class PatientPortalAppointmentListView(BasePatientPortalView):
    """List own appointments or submit a pending appointment request (`FR-POR`)."""

    @extend_schema(
        summary="List own appointments (FR-POR)",
        parameters=[
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: PatientPortalAppointmentSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        queryset = (
            Appointment.objects.select_related("department", "doctor", "doctor__user")
            .filter(patient=patient)
            .order_by("-appointment_date", "-start_at")
        )
        return paginate_queryset(queryset, request, PatientPortalAppointmentSerializer)

    @extend_schema(
        summary="Submit pending patient appointment booking request (FR-POR)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=PatientPortalAppointmentRequestSerializer,
        responses={
            200: PatientPortalAppointmentSerializer,
            201: PatientPortalAppointmentSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Patient Portal"],
    )
    def post(self, request):
        patient = _resolve_authenticated_patient(request)
        serializer = PatientPortalAppointmentRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = submit_patient_appointment_request(
            request,
            patient=patient,
            validated_data=serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class PatientPortalAppointmentCancelView(BasePatientPortalView):
    """Cancel authenticated patient's own pending or confirmed appointment (`FR-POR`)."""

    @extend_schema(
        summary="Cancel own pending or confirmed appointment (FR-POR)",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                location=OpenApiParameter.HEADER,
                required=True,
                type=str,
            )
        ],
        request=PatientPortalAppointmentCancelSerializer,
        responses={200: PatientPortalAppointmentSerializer, 400: dict, 401: dict, 403: dict, 404: dict, 409: dict},
        tags=["Patient Portal"],
    )
    def post(self, request, appointment_id: str):
        patient = _resolve_authenticated_patient(request)
        serializer = PatientPortalAppointmentCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = cancel_patient_own_appointment(
            request,
            patient=patient,
            appointment_id_raw=appointment_id,
            validated_data=serializer.validated_data,
            raw_idempotency_key=request.headers.get("Idempotency-Key"),
        )
        return api_success(result.payload, request=request, status=result.status_code)


class PatientPortalQueueListView(BasePatientPortalView):
    """List authenticated patient's own queue tokens."""

    @extend_schema(
        summary="List own queue tokens (FR-POR)",
        parameters=[
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: PatientPortalQueueSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        queryset = (
            QueueToken.objects.select_related("department", "doctor", "doctor__user")
            .filter(patient=patient)
            .order_by("-queue_date", "-created_at")
        )
        return paginate_queryset(queryset, request, PatientPortalQueueSerializer)


class PatientPortalPrescriptionListView(BasePatientPortalView):
    """List authenticated patient's own finalized prescriptions."""

    @extend_schema(
        summary="List own finalized prescriptions (FR-POR)",
        parameters=[
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: PatientPortalPrescriptionSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        queryset = (
            consistent_prescriptions().prefetch_related("items")
            .filter(patient=patient, status__in=PATIENT_VISIBLE_PRESCRIPTION_STATUSES)
            .order_by("-finalized_at", "-created_at")
        )
        return paginate_queryset(queryset, request, PatientPortalPrescriptionSerializer)


class PatientPortalPrescriptionPdfView(BasePatientPortalView):
    """Download/view own finalized Prescription PDF with strict ownership & status guard."""

    renderer_classes = [PdfBinaryRenderer]

    @extend_schema(
        summary="Download or preview own finalized prescription PDF (FR-POR)",
        parameters=[
            OpenApiParameter(name="download", required=False, type=bool),
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY, 401: dict, 403: dict, 404: dict},
        tags=["Patient Portal"],
    )
    def get(self, request, prescription_id):
        patient = _resolve_authenticated_patient(request)
        rx_uuid = _parse_uuid_or_404(prescription_id, "Prescription")
        rx = (
            consistent_prescriptions().select_related("patient__hospital", "encounter")
            .prefetch_related("items")
            .filter(id=rx_uuid)
            .first()
        )
        if rx is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Prescription was not found.",
                status_code=404,
            )
        if rx.patient_id != patient.id or rx.status not in PATIENT_VISIBLE_PRESCRIPTION_STATUSES:
            record_audit_event(
                request=request,
                actor_user=request.user,
                actor_role_code="R-14",
                action="fr_por.prescription_pdf_denied",
                module_code="FR-POR",
                resource_type="Prescription",
                resource_id=rx.id,
                outcome=AuditOutcome.DENIED,
                reason="cross_patient_or_unreleased_prescription",
            )
            raise PermissionDenied("You are not authorized to access this prescription document.")

        pdf_bytes = render_prescription_pdf(rx)
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code="R-14",
            action="fr_por.prescription.pdf_viewed",
            module_code="FR-POR",
            resource_type="Prescription",
            resource_id=rx.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "prescription_number": rx.prescription_number,
                "byte_length": len(pdf_bytes),
            },
        )
        as_download = (request.query_params.get("download") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        disposition = "attachment" if as_download else "inline"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'{disposition}; filename="{rx.prescription_number}.pdf"'
        response["Cache-Control"] = "no-store"
        return response


class PatientPortalLabReportListView(BasePatientPortalView):
    """List only the authenticated patient's released laboratory reports."""

    @extend_schema(
        summary="List own released laboratory reports (FR-POR)",
        parameters=[
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: PatientPortalLabReportSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        queryset = (
            LabReport.objects.select_related("order")
            .prefetch_related("versions")
            .filter(
                order__patient_id=patient.id,
                released_at__isnull=False,
                status__in=(LabReportStatus.RELEASED, LabReportStatus.CORRECTED),
                versions__status=LabReportStatus.RELEASED,
                versions__released_at__isnull=False,
            )
            .distinct()
            .order_by("-released_at", "-created_at")
        )
        return paginate_queryset(queryset, request, PatientPortalLabReportSerializer)


class PatientPortalLabReportPdfView(BasePatientPortalView):
    """Render a released report only after server-side patient ownership validation."""

    renderer_classes = [PdfBinaryRenderer]

    @extend_schema(
        summary="Download or preview own released laboratory report (FR-POR)",
        parameters=[OpenApiParameter(name="download", required=False, type=bool)],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY, 401: dict, 403: dict, 404: dict},
        tags=["Patient Portal"],
    )
    def get(self, request, report_id):
        patient = _resolve_authenticated_patient(request)
        report_uuid = _parse_uuid_or_404(report_id, "Laboratory report")
        report = (
            LabReport.objects.select_related("order")
            .prefetch_related("versions")
            .filter(id=report_uuid)
            .first()
        )
        versions = [
            item
            for item in report.versions.all()
            if item.status == LabReportStatus.RELEASED and item.released_at is not None
        ] if report else []
        version = max(versions, key=lambda item: item.version, default=None)
        if (
            report is None
            or report.order.patient_id != patient.id
            or report.released_at is None
            or report.status not in (LabReportStatus.RELEASED, LabReportStatus.CORRECTED)
            or version is None
        ):
            record_audit_event(
                request=request,
                actor_user=request.user,
                actor_role_code="R-14",
                action="fr_por.lab_report_pdf_denied",
                module_code="FR-POR",
                resource_type="LabReport",
                resource_id=report.id if report else None,
                outcome=AuditOutcome.DENIED,
                reason="cross_patient_or_unreleased_lab_report",
            )
            raise PermissionDenied("You are not authorized to access this laboratory report.")

        pdf_bytes = render_lab_report_pdf(report, version)
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code="R-14",
            action="fr_por.lab_report.pdf_viewed",
            module_code="FR-POR",
            resource_type="LabReport",
            resource_id=report.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"report_number": report.report_number, "version": version.version},
        )
        as_download = (request.query_params.get("download") or "").strip().lower() in ("1", "true", "yes")
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'{"attachment" if as_download else "inline"}; filename="{report.report_number}-v{version.version}.pdf"'
        response["Cache-Control"] = "private, no-store"
        return response


class PatientPortalInvoiceListView(BasePatientPortalView):
    """List authenticated patient's own finalized invoices."""

    @extend_schema(
        summary="List own finalized invoices (FR-POR)",
        parameters=[
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: PatientPortalInvoiceSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        queryset = (
            Invoice.objects.prefetch_related("items")
            .filter(patient_id=patient.id, status__in=PATIENT_VISIBLE_INVOICE_STATUSES)
            .order_by("-finalized_at", "-created_at")
        )
        return paginate_queryset(queryset, request, PatientPortalInvoiceSerializer)


class PatientPortalInvoicePdfView(BasePatientPortalView):
    """Download/view own finalized Invoice PDF with strict ownership & status guard."""

    renderer_classes = [PdfBinaryRenderer]

    @extend_schema(
        summary="Download or preview own finalized invoice PDF (FR-POR)",
        parameters=[
            OpenApiParameter(name="download", required=False, type=bool),
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY, 401: dict, 403: dict, 404: dict},
        tags=["Patient Portal"],
    )
    def get(self, request, invoice_id):
        patient = _resolve_authenticated_patient(request)
        inv_uuid = _parse_uuid_or_404(invoice_id, "Invoice")
        invoice = Invoice.objects.prefetch_related("items").filter(id=inv_uuid).first()
        if invoice is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Invoice was not found.",
                status_code=404,
            )
        if invoice.patient_id != patient.id or invoice.status not in PATIENT_VISIBLE_INVOICE_STATUSES:
            record_audit_event(
                request=request,
                actor_user=request.user,
                actor_role_code="R-14",
                action="fr_por.invoice_pdf_denied",
                module_code="FR-POR",
                resource_type="Invoice",
                resource_id=invoice.id,
                outcome=AuditOutcome.DENIED,
                reason="cross_patient_or_unreleased_invoice",
            )
            raise PermissionDenied("You are not authorized to access this invoice document.")

        pdf_bytes = render_invoice_pdf(invoice)
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code="R-14",
            action="fr_por.invoice.pdf_viewed",
            module_code="FR-POR",
            resource_type="Invoice",
            resource_id=invoice.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "invoice_number": invoice.invoice_number,
                "byte_length": len(pdf_bytes),
            },
        )
        as_download = (request.query_params.get("download") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        disposition = "attachment" if as_download else "inline"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'{disposition}; filename="{invoice.invoice_number}.pdf"'
        response["Cache-Control"] = "no-store"
        return response


class PatientPortalPaymentListView(BasePatientPortalView):
    """List authenticated patient's own payment receipts."""

    @extend_schema(
        summary="List own payments and receipts (FR-POR)",
        parameters=[
            OpenApiParameter(name="page", required=False, type=int),
            OpenApiParameter(name="page_size", required=False, type=int),
        ],
        responses={200: PatientPortalPaymentSerializer(many=True), 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        queryset = (
            Payment.objects.select_related("invoice")
            .filter(patient_id=patient.id, status__in=PATIENT_VISIBLE_PAYMENT_STATUSES)
            .order_by("-paid_at", "-created_at")
        )
        return paginate_queryset(queryset, request, PatientPortalPaymentSerializer)


class PatientPortalPaymentPdfView(BasePatientPortalView):
    """Download/view own Payment Receipt PDF with strict ownership & status guard."""

    renderer_classes = [PdfBinaryRenderer]

    @extend_schema(
        summary="Download or preview own payment receipt PDF (FR-POR)",
        parameters=[
            OpenApiParameter(name="download", required=False, type=bool),
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY, 401: dict, 403: dict, 404: dict},
        tags=["Patient Portal"],
    )
    def get(self, request, payment_id):
        patient = _resolve_authenticated_patient(request)
        pay_uuid = _parse_uuid_or_404(payment_id, "Payment")
        payment = (
            Payment.objects.select_related("invoice", "recorded_by")
            .filter(id=pay_uuid)
            .first()
        )
        if payment is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Payment was not found.",
                status_code=404,
            )
        if payment.patient_id != patient.id or payment.status not in PATIENT_VISIBLE_PAYMENT_STATUSES:
            record_audit_event(
                request=request,
                actor_user=request.user,
                actor_role_code="R-14",
                action="fr_por.payment_pdf_denied",
                module_code="FR-POR",
                resource_type="Payment",
                resource_id=payment.id,
                outcome=AuditOutcome.DENIED,
                reason="cross_patient_or_unreleased_payment",
            )
            raise PermissionDenied("You are not authorized to access this payment receipt.")

        pdf_bytes = render_payment_receipt_pdf(payment)
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code="R-14",
            action="fr_por.payment.receipt.pdf_viewed",
            module_code="FR-POR",
            resource_type="Payment",
            resource_id=payment.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "receipt_number": payment.receipt_number,
                "byte_length": len(pdf_bytes),
            },
        )
        as_download = (request.query_params.get("download") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        disposition = "attachment" if as_download else "inline"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'{disposition}; filename="{payment.receipt_number}.pdf"'
        response["Cache-Control"] = "no-store"
        return response


class PatientPortalClinicalRecordsView(BasePatientPortalView):
    """Patient-safe view of own completed encounters, finalized notes, diagnoses, allergies & follow-up plans."""

    @extend_schema(
        summary="Get own finalized medical records, discharge summaries, and follow-up history (FR-POR / FR-EMR)",
        responses={200: PatientPortalClinicalRecordsSerializer, 401: dict, 403: dict},
        tags=["Patient Portal"],
    )
    def get(self, request):
        patient = _resolve_authenticated_patient(request)
        allergies = [
            {
                "id": str(a.id),
                "substance": a.substance,
                "reaction": a.reaction,
                "severity": a.severity,
                "status": a.status,
            }
            for a in PatientAllergy.objects.filter(
                patient_id=patient.id, status=AllergyStatus.ACTIVE
            ).order_by("-created_at")[:25]
        ]
        completed_encounters = list(
            Encounter.objects.select_related(
                "department",
                "doctor",
                "doctor__user",
                "follow_up_plan",
                "follow_up_plan__follow_up_department",
            )
            .filter(patient_id=patient.id, status=EncounterStatus.COMPLETED)
            .order_by("-completed_at", "-created_at")[:20]
        )
        enc_ids = [e.id for e in completed_encounters]

        diag_map: dict[uuid.UUID, list[dict]] = {}
        note_map: dict[uuid.UUID, list[dict]] = {}
        if enc_ids:
            for d in ClinicalDiagnosis.objects.filter(
                encounter_id__in=enc_ids, status=DiagnosisStatus.ACTIVE
            ).order_by("-is_primary", "-recorded_at"):
                diag_map.setdefault(d.encounter_id, []).append(
                    {
                        "id": str(d.id),
                        "diagnosis_code": d.diagnosis_code,
                        "diagnosis_text": d.diagnosis_text,
                        "diagnosis_type": d.diagnosis_type,
                        "is_primary": d.is_primary,
                    }
                )
            for n in (
                ClinicalNote.objects.prefetch_related("versions")
                .filter(
                    encounter_id__in=enc_ids,
                    note_status__in=(NoteStatus.FINAL, NoteStatus.AMENDED),
                )
                .order_by("-finalized_at", "-created_at")
            ):
                latest_ver = max(
                    [v for v in n.versions.all() if v.approval_status != "draft"],
                    key=lambda v: v.version_number,
                    default=None,
                )
                if latest_ver is None:
                    continue
                note_map.setdefault(n.encounter_id, []).append(
                    {
                        "id": str(n.id),
                        "note_type": n.note_type,
                        "note_status": n.note_status,
                        "current_version": n.current_version,
                        "finalized_at_ist": (
                            format_ist_datetime(n.finalized_at) if n.finalized_at else None
                        ),
                        "content": latest_ver.content,
                    }
                )

        encounter_rows = []
        for enc in completed_encounters:
            plan = getattr(enc, "follow_up_plan", None)
            encounter_rows.append(
                {
                    "id": str(enc.id),
                    "encounter_number": enc.encounter_number,
                    "department_name": enc.department.name,
                    "doctor_name": enc.doctor.display_name if enc.doctor_id else None,
                    "visit_type": enc.visit_type,
                    "reason": enc.reason,
                    "follow_up": enc.follow_up,
                    "completed_at_ist": (
                        format_ist_datetime(enc.completed_at) if enc.completed_at else None
                    ),
                    "diagnoses": diag_map.get(enc.id, []),
                    "clinical_notes": note_map.get(enc.id, []),
                    "follow_up_plan": (
                        {
                            "follow_up_date": plan.follow_up_date.isoformat(),
                            "follow_up_department_name": (
                                plan.follow_up_department.name
                                if plan.follow_up_department_id
                                else None
                            ),
                            "instructions": plan.instructions,
                            "warning_signs": plan.warning_signs,
                            "status": plan.status,
                        }
                        if plan is not None and plan.status != "cancelled"
                        else None
                    ),
                }
            )

        follow_up_history = [
            {
                "id": str(f.id),
                "encounter_id": str(f.encounter_id),
                "encounter_number": f.encounter.encounter_number,
                "follow_up_date": f.follow_up_date.isoformat(),
                "follow_up_department_name": (
                    f.follow_up_department.name if f.follow_up_department_id else None
                ),
                "instructions": f.instructions,
                "warning_signs": f.warning_signs,
                "status": f.status,
            }
            for f in OpdFollowUpPlan.objects.select_related("encounter", "follow_up_department")
            .filter(
                patient_id=patient.id,
                encounter__status=EncounterStatus.COMPLETED,
            )
            .exclude(status="cancelled")
            .order_by("-follow_up_date")[:20]
        ]

        referrals = [
            {
                "id": str(r.id),
                "referral_number": r.referral_number,
                "encounter_number": r.encounter.encounter_number,
                "referral_type": r.referral_type,
                "target_department_name": (
                    r.target_department.name if r.target_department_id else None
                ),
                "target_doctor_name": (
                    r.target_doctor.display_name if r.target_doctor_id else None
                ),
                "external_facility_name": r.external_facility_name,
                "urgency": r.urgency,
                "status": r.status,
            }
            for r in OpdReferral.objects.select_related(
                "encounter", "target_department", "target_doctor", "target_doctor__user"
            )
            .filter(
                patient_id=patient.id,
                encounter__status=EncounterStatus.COMPLETED,
            )
            .exclude(status="cancelled")
            .order_by("-created_at")[:20]
        ]

        certificates = [
            {
                "id": str(c.id),
                "certificate_number": c.certificate_number,
                "encounter_number": c.encounter.encounter_number,
                "certificate_type": c.certificate_type,
                "valid_from": c.valid_from.isoformat(),
                "valid_to": c.valid_to.isoformat() if c.valid_to else None,
                "status": c.status,
                "issued_at_ist": format_ist_datetime(c.issued_at),
            }
            for c in OpdMedicalCertificate.objects.select_related("encounter")
            .filter(patient_id=patient.id)
            .order_by("-issued_at")[:20]
        ]

        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code="R-14",
            action="fr_por.clinical_records.viewed",
            module_code="FR-POR",
            resource_type="Patient",
            resource_id=patient.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "encounter_count": len(encounter_rows),
                "certificate_count": len(certificates),
            },
        )

        payload = {
            "patient_id": patient.id,
            "uhid": patient.uhid,
            "has_active_allergies": len(allergies) > 0,
            "allergies": allergies,
            "completed_encounters": encounter_rows,
            "follow_up_history": follow_up_history,
            "referrals": referrals,
            "certificates": certificates,
        }
        return api_success(
            PatientPortalClinicalRecordsSerializer(payload).data, request=request
        )


class PatientPortalDischargeSummaryPdfView(BasePatientPortalView):
    """Download/preview own completed Encounter Discharge & Clinical Summary PDF (FR-POR)."""

    renderer_classes = [PdfBinaryRenderer, JSONRenderer]

    @extend_schema(
        summary="Download own completed encounter Discharge & Clinical Summary PDF",
        parameters=[OpenApiParameter(name="download", required=False, type=bool)],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY, 401: dict, 403: dict, 404: dict},
        tags=["Patient Portal"],
    )
    def get(self, request, encounter_id: str):
        patient = _resolve_authenticated_patient(request)
        enc_uuid = _parse_uuid_or_404(encounter_id, "Encounter")
        encounter = (
            Encounter.objects.select_related(
                "patient",
                "patient__hospital",
                "department",
                "doctor",
                "doctor__user",
                "follow_up_plan",
                "follow_up_plan__follow_up_department",
            )
            .filter(id=enc_uuid)
            .first()
        )
        if encounter is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Encounter was not found.",
                status_code=404,
            )
        if encounter.patient_id != patient.id or encounter.status != EncounterStatus.COMPLETED:
            record_audit_event(
                request=request,
                actor_user=request.user,
                actor_role_code="R-14",
                action="fr_por.discharge_summary_pdf_denied",
                module_code="FR-POR",
                resource_type="Encounter",
                resource_id=encounter.id,
                outcome=AuditOutcome.DENIED,
                reason="cross_patient_or_incomplete_encounter",
            )
            raise PermissionDenied("Completed clinical summary is not available for this request.")

        pdf_bytes = render_emr_discharge_summary_pdf(encounter)
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code="R-14",
            action="fr_por.discharge_summary_pdf.viewed",
            module_code="FR-POR",
            resource_type="Encounter",
            resource_id=encounter.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "encounter_number": encounter.encounter_number,
                "byte_length": len(pdf_bytes),
            },
        )
        as_download = (request.query_params.get("download") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        disposition = "attachment" if as_download else "inline"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'{disposition}; filename="{encounter.encounter_number}-discharge-summary.pdf"'
        )
        response["Cache-Control"] = "private, no-store"
        return response


class PatientPortalCertificatePdfView(BasePatientPortalView):
    """Download/preview own OPD Medical Certificate PDF (FR-POR)."""

    renderer_classes = [PdfBinaryRenderer, JSONRenderer]

    @extend_schema(
        summary="Download own medical certificate PDF",
        parameters=[OpenApiParameter(name="download", required=False, type=bool)],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY, 401: dict, 403: dict, 404: dict},
        tags=["Patient Portal"],
    )
    def get(self, request, certificate_id: str):
        patient = _resolve_authenticated_patient(request)
        cert_uuid = _parse_uuid_or_404(certificate_id, "OpdMedicalCertificate")
        cert = (
            OpdMedicalCertificate.objects.select_related(
                "encounter", "patient", "patient__hospital", "doctor", "department"
            )
            .filter(id=cert_uuid)
            .first()
        )
        if cert is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Medical certificate was not found.",
                status_code=404,
            )
        if cert.patient_id != patient.id:
            record_audit_event(
                request=request,
                actor_user=request.user,
                actor_role_code="R-14",
                action="fr_por.certificate_pdf_denied",
                module_code="FR-POR",
                resource_type="OpdMedicalCertificate",
                resource_id=cert.id,
                outcome=AuditOutcome.DENIED,
                reason="cross_patient_certificate_access",
            )
            raise PermissionDenied("You are not authorized to access this certificate.")

        pdf_bytes = render_medical_certificate_pdf(cert)
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code="R-14",
            action="fr_por.certificate_pdf.viewed",
            module_code="FR-POR",
            resource_type="OpdMedicalCertificate",
            resource_id=cert.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={"certificate_number": cert.certificate_number},
        )
        as_download = (request.query_params.get("download") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        disposition = "attachment" if as_download else "inline"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'{disposition}; filename="{cert.certificate_number}.pdf"'
        )
        response["Cache-Control"] = "private, no-store"
        return response
