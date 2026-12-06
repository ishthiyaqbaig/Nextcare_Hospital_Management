import uuid
from datetime import datetime, timedelta
from datetime import time as dt_time

from django.apps import apps
from django.db.models import Q
from django.http import HttpResponse
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import execute_idempotent_operation
from apps.common.pdf import PdfBinaryRenderer
from apps.common.queries import paginate_queryset, parse_ordering_param
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission, check_portal_permission

from .models import Payment, PaymentMethod, PaymentStatus
from .pdf import render_payment_receipt_pdf
from .serializers import (
    CollectionsSummarySerializer,
    PaymentCreateSerializer,
    PaymentSerializer,
)
from .services import IST_ZONE, compute_collections_summary, record_payment


def _parse_uuid_param(raw_val: str | None, *, name: str) -> uuid.UUID | None:
    if raw_val is None or not raw_val.strip():
        return None
    try:
        return uuid.UUID(raw_val.strip())
    except ValueError as exc:
        raise ValidationError({name: f"Invalid UUID for query parameter '{name}'."}) from exc


class PaymentListCreateView(APIView):
    permission_classes = [PortalPermission]
    permission_map = {
        "GET": [("FR-PAY", "payment", PermissionAction.VIEW)],
        "POST": [("FR-PAY", "payment", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": ("billing", "finance", "management"),
        "POST": ("billing",),
    }
    allowed_role_codes_map = {
        "GET": ("R-10", "R-11", "R-15"),
        "POST": ("R-10",),
    }
    audit_module_code = "FR-PAY"
    audit_resource_type = "Payment"

    @extend_schema(
        summary="List recorded payment transactions",
        responses={200: PaymentSerializer(many=True), 401: dict, 403: dict},
        tags=["Payments"],
    )
    def get(self, request):
        queryset = Payment.objects.select_related("invoice", "recorded_by").all()

        invoice_uuid = _parse_uuid_param(
            request.query_params.get("invoice_id"), name="invoice_id"
        )
        if invoice_uuid is not None:
            queryset = queryset.filter(invoice_id=invoice_uuid)

        invoice_number = (request.query_params.get("invoice_number") or "").strip()
        if invoice_number:
            queryset = queryset.filter(invoice__invoice_number__iexact=invoice_number)

        patient_uuid = _parse_uuid_param(
            request.query_params.get("patient_id"), name="patient_id"
        )
        if patient_uuid is not None:
            queryset = queryset.filter(patient_id=patient_uuid)

        uhid = (request.query_params.get("uhid") or "").strip()
        if uhid:
            if apps.is_installed("apps.patients"):
                PatientModel = apps.get_model("patients", "Patient")
                matching_ids = PatientModel.objects.filter(
                    uhid__iexact=uhid
                ).values_list("id", flat=True)
                queryset = queryset.filter(patient_id__in=matching_ids)
            else:
                queryset = queryset.none()

        payment_number = (request.query_params.get("payment_number") or "").strip()
        if payment_number:
            queryset = queryset.filter(payment_number__iexact=payment_number)

        method = (request.query_params.get("payment_method") or "").strip().lower()
        if method:
            if method not in PaymentMethod.values:
                raise ValidationError(
                    {"payment_method": f"Invalid payment_method '{method}'."}
                )
            queryset = queryset.filter(payment_method=method)

        status_param = (request.query_params.get("status") or "").strip().lower()
        if status_param:
            if status_param not in PaymentStatus.values:
                raise ValidationError({"status": f"Invalid payment status '{status_param}'."})
            queryset = queryset.filter(status=status_param)

        from_param = (request.query_params.get("from") or "").strip()
        if from_param:
            parsed_dt = parse_datetime(from_param)
            if parsed_dt is not None:
                queryset = queryset.filter(paid_at__gte=parsed_dt)
            else:
                parsed_d = parse_date(from_param)
                if parsed_d is None:
                    raise ValidationError({"from": "Invalid ISO date/datetime for 'from'."})
                queryset = queryset.filter(
                    paid_at__gte=datetime.combine(parsed_d, dt_time.min, tzinfo=IST_ZONE)
                )

        to_param = (request.query_params.get("to") or "").strip()
        if to_param:
            parsed_dt = parse_datetime(to_param)
            if parsed_dt is not None:
                queryset = queryset.filter(paid_at__lte=parsed_dt)
            else:
                parsed_d = parse_date(to_param)
                if parsed_d is None:
                    raise ValidationError({"to": "Invalid ISO date/datetime for 'to'."})
                queryset = queryset.filter(
                    paid_at__lt=datetime.combine(
                        parsed_d + timedelta(days=1), dt_time.min, tzinfo=IST_ZONE
                    )
                )

        search = (request.query_params.get("search") or "").strip()
        if search:
            search_q = (
                Q(payment_number__icontains=search)
                | Q(receipt_number__icontains=search)
                | Q(invoice__invoice_number__icontains=search)
                | Q(transaction_reference__icontains=search)
            )
            if apps.is_installed("apps.patients"):
                PatientModel = apps.get_model("patients", "Patient")
                patient_ids = PatientModel.objects.filter(
                    uhid__icontains=search
                ).values_list("id", flat=True)
                search_q |= Q(patient_id__in=patient_ids)
            queryset = queryset.filter(search_q)

        ordering = parse_ordering_param(
            request,
            allowed=("-paid_at", "paid_at", "-amount", "amount", "-created_at"),
            default="-paid_at",
        )
        return paginate_queryset(
            queryset.order_by(ordering, "-created_at"),
            request,
            PaymentSerializer,
        )

    @extend_schema(
        summary="Record a manual Cash, Card, or UPI payment against a finalized invoice",
        request=PaymentCreateSerializer,
        responses={
            201: PaymentSerializer,
            200: PaymentSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
            422: dict,
        },
        tags=["Payments"],
    )
    def post(self, request):
        raw_payload = dict(request.data) if isinstance(request.data, dict) else request.data

        def _pre_replay_auth():
            check_portal_permission(
                request,
                required_permissions=[("FR-PAY", "payment", PermissionAction.CREATE)],
                allowed_workspaces=("billing",),
                allowed_role_codes=("R-10",),
                audit_module_code="FR-PAY",
                audit_resource_type="Payment",
            )

        def _work():
            serializer = PaymentCreateSerializer(data=raw_payload)
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            payment = record_payment(
                invoice_id=data["invoice_id"],
                amount=data["amount"],
                payment_method=data["payment_method"],
                transaction_reference=data.get("transaction_reference", ""),
                notes=data.get("notes", ""),
                patient_id=data.get("patient_id"),
                actor_user=request.user,
                request=request,
            )
            return 201, PaymentSerializer(payment).data

        resp_status, body, is_replay = execute_idempotent_operation(
            scope="payments.create",
            actor_user=request.user,
            raw_idempotency_key=request.META.get("HTTP_IDEMPOTENCY_KEY"),
            payload=raw_payload,
            work_fn=_work,
            pre_replay_check=_pre_replay_auth,
        )
        if is_replay and resp_status == 201:
            resp_status = 200
        return api_success(body, request=request, status=resp_status)


class PaymentDetailView(APIView):
    permission_classes = [PortalPermission]
    required_permissions = [("FR-PAY", "payment", PermissionAction.VIEW)]
    allowed_workspaces = ("billing", "finance", "management")
    allowed_role_codes = ("R-10", "R-11", "R-15")
    audit_module_code = "FR-PAY"
    audit_resource_type = "Payment"

    @extend_schema(
        summary="Get payment details and transaction-time invoice balance snapshot",
        responses={200: PaymentSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Payments"],
    )
    def get(self, request, payment_id):
        payment = (
            Payment.objects.select_related("invoice", "recorded_by")
            .filter(id=payment_id)
            .first()
        )
        if payment is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Payment was not found.",
                status_code=404,
            )
        return api_success(PaymentSerializer(payment).data, request=request)


class PaymentReceiptPdfView(APIView):
    permission_classes = [PortalPermission]
    renderer_classes = [PdfBinaryRenderer, JSONRenderer]
    required_permissions = [("FR-PAY", "payment", PermissionAction.VIEW)]
    allowed_workspaces = ("billing", "finance", "management")
    allowed_role_codes = ("R-10", "R-11", "R-15")
    audit_module_code = "FR-PAY"
    audit_resource_type = "Payment"

    @extend_schema(
        summary="Download or view an immutable payment receipt PDF",
        parameters=[
            OpenApiParameter(
                name="download",
                type=bool,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Set true/1 to request attachment Content-Disposition.",
            )
        ],
        responses={
            (200, "application/pdf"): OpenApiTypes.BINARY,
            401: dict,
            403: dict,
            404: dict,
        },
        tags=["Payments"],
    )
    def get(self, request, payment_id):
        payment = (
            Payment.objects.select_related("invoice", "recorded_by")
            .filter(id=payment_id)
            .first()
        )
        if payment is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Payment was not found.",
                status_code=404,
            )

        pdf_bytes = render_payment_receipt_pdf(payment)
        record_audit_event(
            request=request,
            actor_user=request.user,
            action="payment.receipt.pdf_viewed",
            module_code="FR-PAY",
            resource_type="Payment",
            resource_id=payment.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={
                "payment_number": payment.payment_number,
                "receipt_number": payment.receipt_number,
                "invoice_number": payment.invoice.invoice_number,
                "amount": str(payment.amount),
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


class CollectionsSummaryView(APIView):
    permission_classes = [PortalPermission]
    required_permissions = [("FR-PAY", "payment", PermissionAction.VIEW)]
    allowed_workspaces = ("billing", "finance", "management")
    allowed_role_codes = ("R-10", "R-11", "R-15")
    audit_module_code = "FR-PAY"
    audit_resource_type = "Payment"

    @extend_schema(
        summary="Get IST daily or date-range completed collections summary by method",
        parameters=[
            OpenApiParameter("date", OpenApiTypes.DATE, OpenApiParameter.QUERY, required=False),
            OpenApiParameter("from", OpenApiTypes.DATE, OpenApiParameter.QUERY, required=False),
            OpenApiParameter("to", OpenApiTypes.DATE, OpenApiParameter.QUERY, required=False),
        ],
        responses={200: CollectionsSummarySerializer, 400: dict, 401: dict, 403: dict},
        tags=["Payments"],
    )
    def get(self, request):
        date_raw = (request.query_params.get("date") or "").strip()
        from_raw = (request.query_params.get("from") or "").strip()
        to_raw = (request.query_params.get("to") or "").strip()

        from_d = None
        to_d = None
        if date_raw:
            from_d = parse_date(date_raw)
            if from_d is None:
                raise ValidationError({"date": "Invalid date format (expected YYYY-MM-DD)."})
            to_d = from_d
        if from_raw:
            from_d = parse_date(from_raw)
            if from_d is None:
                raise ValidationError({"from": "Invalid date format (expected YYYY-MM-DD)."})
        if to_raw:
            to_d = parse_date(to_raw)
            if to_d is None:
                raise ValidationError({"to": "Invalid date format (expected YYYY-MM-DD)."})

        summary = compute_collections_summary(from_date=from_d, to_date=to_d)
        return api_success(CollectionsSummarySerializer(summary).data, request=request)
