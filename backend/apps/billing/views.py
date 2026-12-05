import uuid

from django.db.models import Q
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import execute_idempotent_operation
from apps.common.queries import paginate_queryset, parse_ordering_param
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission, check_portal_permission
from apps.integration.models import InboxStatus, IntegrationInbox

from .models import (
    BillingChargeRequest,
    BillingChargeStatus,
    Invoice,
    InvoiceStatus,
    InvoiceType,
)
from .serializers import (
    BillingChargeCreateSerializer,
    BillingChargeSerializer,
    InboxReplayRequestSerializer,
    InboxReplayResponseSerializer,
    InvoiceCreateSerializer,
    InvoiceDetailSerializer,
    InvoiceListSerializer,
    RejectedInboxSerializer,
)
from .services import (
    create_draft_invoice,
    create_manual_charge,
    replay_rejected_inbox_item,
)


def _parse_uuid_query_param(raw_val: str | None, *, param_name: str) -> uuid.UUID | None:
    if raw_val is None or not raw_val.strip():
        return None
    try:
        return uuid.UUID(raw_val.strip())
    except ValueError as exc:
        raise ValidationError({param_name: f"Invalid UUID for query parameter '{param_name}'."}) from exc


class BillingChargeListCreateView(APIView):
    permission_classes = [PortalPermission]
    permission_map = {
        "GET": [("FR-BIL", "charge", PermissionAction.VIEW)],
        "POST": [("FR-BIL", "charge", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": ("billing", "finance", "management"),
        "POST": ("billing",),
    }
    allowed_role_codes_map = {
        "GET": ("R-10", "R-11", "R-15"),
        "POST": ("R-10",),
    }
    audit_module_code = "FR-BIL"
    audit_resource_type = "BillingChargeRequest"

    @extend_schema(
        summary="List billing charge requests",
        responses={200: BillingChargeSerializer(many=True), 401: dict, 403: dict},
        tags=["Billing"],
    )
    def get(self, request):
        queryset = BillingChargeRequest.objects.all()

        status_param = (request.query_params.get("status") or "").strip()
        if status_param:
            if status_param not in BillingChargeStatus.values:
                raise ValidationError({"status": f"Invalid charge status '{status_param}'."})
            queryset = queryset.filter(status=status_param)

        patient_uuid = _parse_uuid_query_param(
            request.query_params.get("patient_id"), param_name="patient_id"
        )
        if patient_uuid is not None:
            queryset = queryset.filter(patient_id=patient_uuid)

        source_module = (request.query_params.get("source_module") or "").strip()
        if source_module:
            queryset = queryset.filter(source_module=source_module)

        charge_key = (request.query_params.get("charge_key") or "").strip()
        if charge_key:
            queryset = queryset.filter(charge_key=charge_key)

        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(service_code__icontains=search)
                | Q(charge_key__icontains=search)
                | Q(description__icontains=search)
                | Q(source_module__icontains=search)
            )

        ordering = parse_ordering_param(
            request,
            allowed=("-performed_at", "performed_at", "-created_at", "created_at"),
            default="-performed_at",
        )
        return paginate_queryset(
            queryset.order_by(ordering, "-created_at"),
            request,
            BillingChargeSerializer,
        )

    @extend_schema(
        summary="Create manual billing charge request",
        request=BillingChargeCreateSerializer,
        responses={
            201: BillingChargeSerializer,
            200: BillingChargeSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
            422: dict,
        },
        tags=["Billing"],
    )
    def post(self, request):
        raw_payload = dict(request.data) if isinstance(request.data, dict) else request.data

        def _pre_replay_auth():
            check_portal_permission(
                request,
                required_permissions=[("FR-BIL", "charge", PermissionAction.CREATE)],
                allowed_workspaces=("billing",),
                allowed_role_codes=("R-10",),
                audit_module_code="FR-BIL",
                audit_resource_type="BillingChargeRequest",
            )

        def _work():
            serializer = BillingChargeCreateSerializer(data=raw_payload)
            serializer.is_valid(raise_exception=True)
            charge = create_manual_charge(
                validated_data=dict(serializer.validated_data),
                actor_user=request.user,
                request=request,
            )
            return 201, BillingChargeSerializer(charge).data

        resp_status, body, is_replay = execute_idempotent_operation(
            scope="billing.charges.create",
            actor_user=request.user,
            raw_idempotency_key=request.META.get("HTTP_IDEMPOTENCY_KEY"),
            payload=raw_payload,
            work_fn=_work,
            pre_replay_check=_pre_replay_auth,
        )
        if is_replay and resp_status == 201:
            resp_status = 200
        return api_success(body, request=request, status=resp_status)


class BillingReconciliationRejectedListView(APIView):
    permission_classes = [PortalPermission]
    required_permissions = [("FR-BIL", "reconciliation", PermissionAction.VIEW)]
    allowed_workspaces = ("billing", "administration")
    allowed_role_codes = ("R-10", "R-01")
    audit_module_code = "FR-BIL"
    audit_resource_type = "IntegrationInbox"

    @extend_schema(
        summary="List rejected integration inbox charges awaiting reconciliation",
        responses={200: RejectedInboxSerializer(many=True), 401: dict, 403: dict},
        tags=["Billing"],
    )
    def get(self, request):
        queryset = IntegrationInbox.objects.filter(status=InboxStatus.REJECTED)

        consumer_name = (request.query_params.get("consumer_name") or "").strip()
        if consumer_name:
            queryset = queryset.filter(consumer_name=consumer_name)

        event_type = (request.query_params.get("event_type") or "").strip()
        if event_type:
            queryset = queryset.filter(event_type=event_type)

        source_module = (request.query_params.get("source_module") or "").strip()
        if source_module:
            queryset = queryset.filter(payload__source_module=source_module)

        ordering = parse_ordering_param(
            request,
            allowed=("-received_at", "received_at", "attempt_count", "-attempt_count"),
            default="-received_at",
        )
        return paginate_queryset(
            queryset.order_by(ordering),
            request,
            RejectedInboxSerializer,
        )


class BillingReconciliationReplayView(APIView):
    permission_classes = [PortalPermission]
    required_permissions = [("FR-BIL", "reconciliation", PermissionAction.UPDATE)]
    allowed_workspaces = ("billing", "administration")
    allowed_role_codes = ("R-10", "R-01")
    audit_module_code = "FR-BIL"
    audit_resource_type = "IntegrationInbox"

    @extend_schema(
        summary="Replay a rejected integration inbox charge event",
        request=InboxReplayRequestSerializer,
        responses={
            200: InboxReplayResponseSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
            422: dict,
        },
        tags=["Billing"],
    )
    def post(self, request, inbox_id):
        raw_payload = (
            dict(request.data)
            if isinstance(request.data, dict)
            else (request.data or {})
        )

        def _pre_replay_auth():
            check_portal_permission(
                request,
                required_permissions=[
                    ("FR-BIL", "reconciliation", PermissionAction.UPDATE)
                ],
                allowed_workspaces=("billing", "administration"),
                allowed_role_codes=("R-10", "R-01"),
                audit_module_code="FR-BIL",
                audit_resource_type="IntegrationInbox",
            )

        def _work():
            serializer = InboxReplayRequestSerializer(data=raw_payload)
            serializer.is_valid(raise_exception=True)
            replayed = replay_rejected_inbox_item(
                inbox_id=inbox_id,
                override_service_code=serializer.validated_data.get(
                    "override_service_code"
                ),
                actor_user=request.user,
                request=request,
            )
            return 200, InboxReplayResponseSerializer(replayed).data

        resp_status, body, _ = execute_idempotent_operation(
            scope=f"billing.reconciliation.replay:{inbox_id}",
            actor_user=request.user,
            raw_idempotency_key=request.META.get("HTTP_IDEMPOTENCY_KEY"),
            payload=raw_payload,
            work_fn=_work,
            pre_replay_check=_pre_replay_auth,
        )
        return api_success(body, request=request, status=resp_status)


class BillingInvoiceListCreateView(APIView):
    permission_classes = [PortalPermission]
    permission_map = {
        "GET": [("FR-BIL", "invoice", PermissionAction.VIEW)],
        "POST": [("FR-BIL", "invoice", PermissionAction.CREATE)],
    }
    allowed_workspaces_map = {
        "GET": ("billing", "finance", "management"),
        "POST": ("billing",),
    }
    allowed_role_codes_map = {
        "GET": ("R-10", "R-11", "R-15"),
        "POST": ("R-10",),
    }
    audit_module_code = "FR-BIL"
    audit_resource_type = "Invoice"

    @extend_schema(
        summary="List billing invoices",
        responses={200: InvoiceListSerializer(many=True), 401: dict, 403: dict},
        tags=["Billing"],
    )
    def get(self, request):
        queryset = Invoice.objects.all()

        patient_uuid = _parse_uuid_query_param(
            request.query_params.get("patient_id"), param_name="patient_id"
        )
        if patient_uuid is not None:
            queryset = queryset.filter(patient_id=patient_uuid)

        status_param = (request.query_params.get("status") or "").strip()
        if status_param:
            if status_param not in InvoiceStatus.values:
                raise ValidationError({"status": f"Invalid invoice status '{status_param}'."})
            queryset = queryset.filter(status=status_param)

        inv_type = (request.query_params.get("invoice_type") or "").strip()
        if inv_type:
            if inv_type not in InvoiceType.values:
                raise ValidationError(
                    {"invoice_type": f"Invalid invoice_type '{inv_type}'."}
                )
            queryset = queryset.filter(invoice_type=inv_type)

        from_param = (request.query_params.get("from") or "").strip()
        if from_param:
            parsed_from = parse_datetime(from_param) or parse_date(from_param)
            if parsed_from is None:
                raise ValidationError({"from": "Invalid ISO date/datetime for 'from'."})
            if hasattr(parsed_from, "hour"):
                queryset = queryset.filter(created_at__gte=parsed_from)
            else:
                queryset = queryset.filter(created_at__date__gte=parsed_from)

        to_param = (request.query_params.get("to") or "").strip()
        if to_param:
            parsed_to = parse_datetime(to_param) or parse_date(to_param)
            if parsed_to is None:
                raise ValidationError({"to": "Invalid ISO date/datetime for 'to'."})
            if hasattr(parsed_to, "hour"):
                queryset = queryset.filter(created_at__lte=parsed_to)
            else:
                queryset = queryset.filter(created_at__date__lte=parsed_to)

        ordering = parse_ordering_param(
            request,
            allowed=("-created_at", "created_at", "invoice_number", "-invoice_number"),
            default="-created_at",
        )
        return paginate_queryset(
            queryset.order_by(ordering),
            request,
            InvoiceListSerializer,
        )

    @extend_schema(
        summary="Assemble pending billing charges into a draft invoice",
        request=InvoiceCreateSerializer,
        responses={
            201: InvoiceDetailSerializer,
            200: InvoiceDetailSerializer,
            400: dict,
            401: dict,
            403: dict,
            404: dict,
            409: dict,
        },
        tags=["Billing"],
    )
    def post(self, request):
        raw_payload = dict(request.data) if isinstance(request.data, dict) else request.data

        def _pre_replay_auth():
            check_portal_permission(
                request,
                required_permissions=[("FR-BIL", "invoice", PermissionAction.CREATE)],
                allowed_workspaces=("billing",),
                allowed_role_codes=("R-10",),
                audit_module_code="FR-BIL",
                audit_resource_type="Invoice",
            )

        def _work():
            serializer = InvoiceCreateSerializer(data=raw_payload)
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            invoice = create_draft_invoice(
                patient_id=data["patient_id"],
                invoice_type=data["invoice_type"],
                charge_request_ids=data["charge_request_ids"],
                actor_user=request.user,
                encounter_id=data.get("encounter_id"),
                admission_id=data.get("admission_id"),
                request=request,
            )
            return 201, InvoiceDetailSerializer(invoice).data

        resp_status, body, is_replay = execute_idempotent_operation(
            scope="billing.invoices.create",
            actor_user=request.user,
            raw_idempotency_key=request.META.get("HTTP_IDEMPOTENCY_KEY"),
            payload=raw_payload,
            work_fn=_work,
            pre_replay_check=_pre_replay_auth,
        )
        if is_replay and resp_status == 201:
            resp_status = 200
        return api_success(body, request=request, status=resp_status)


class BillingInvoiceDetailView(APIView):
    permission_classes = [PortalPermission]
    required_permissions = [("FR-BIL", "invoice", PermissionAction.VIEW)]
    allowed_workspaces = ("billing", "finance", "management")
    allowed_role_codes = ("R-10", "R-11", "R-15")
    audit_module_code = "FR-BIL"
    audit_resource_type = "Invoice"

    @extend_schema(
        summary="Get billing invoice details and line items",
        responses={200: InvoiceDetailSerializer, 401: dict, 403: dict, 404: dict},
        tags=["Billing"],
    )
    def get(self, request, invoice_id):
        invoice = Invoice.objects.prefetch_related("items").filter(id=invoice_id).first()
        if invoice is None:
            raise NextCareApiError(
                code="RESOURCE_NOT_FOUND",
                message="Invoice was not found.",
                status_code=404,
            )
        return api_success(InvoiceDetailSerializer(invoice).data, request=request)
