import uuid
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.views import APIView

from apps.audit.models import AuditOutcome
from apps.common.audit import record_audit_event
from apps.common.exceptions import NextCareApiError
from apps.common.idempotency import execute_idempotent_operation
from apps.common.queries import paginate_queryset
from apps.common.responses import api_success
from apps.iam.models import PermissionAction
from apps.iam.permissions import PortalPermission
from apps.inventory.contracts import (
    get_pharmacy_stock_availability,
    issue_reserved_stock_for_pharmacy,
    reserve_stock_for_pharmacy_fefo,
    reverse_pharmacy_issue_contract,
)
from apps.inventory.models import (
    ReservationStatus,
    ReturnDisposition,
    StockMovement,
    StockMovementType,
    StockReservation,
    Store,
    StoreType,
)

from .models import Prescription, PrescriptionItem, PrescriptionStatus
from .serializers import PrescriptionSerializer
from .services import list_prescriptions_queryset


def _dispense_remaining_quantity(*, prescribed, issued, reserved, requested):
    remaining = prescribed - issued - reserved
    if requested > remaining:
        raise NextCareApiError(
            code="PRESCRIBED_QUANTITY_EXCEEDED",
            message="Requested dispense exceeds the unissued prescribed quantity.",
            status_code=409,
        )
    return remaining


class PharmacyQueueView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("pharmacy",)
    allowed_role_codes = ("R-06",)
    required_permissions = [("FR-RX", "prescription", PermissionAction.VIEW)]
    audit_module_code = "FR-PHM"
    audit_resource_type = "Prescription"

    @extend_schema(
        summary="List finalized prescriptions for pharmacy review",
        parameters=[OpenApiParameter("search", str)],
        responses={200: PrescriptionSerializer(many=True), 403: dict},
        tags=["Pharmacy"],
    )
    def get(self, request):
        queryset = list_prescriptions_queryset(request).filter(
            Q(valid_until__isnull=True) | Q(valid_until__gte=timezone.localdate()),
            status=PrescriptionStatus.FINALIZED,
            finalized_at__isnull=False,
        )
        return paginate_queryset(queryset, request, PrescriptionSerializer)


class PharmacyDispenseSerializer(serializers.Serializer):
    item_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )


class PharmacyDispenseView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("pharmacy",)
    allowed_role_codes = ("R-06",)
    required_permissions = [("FR-PHM", "dispensation", PermissionAction.DISPENSE)]
    audit_module_code = "FR-PHM"
    audit_resource_type = "PrescriptionItem"

    @extend_schema(
        summary="Dispense a finalized prescription item from FEFO pharmacy stock",
        request=PharmacyDispenseSerializer,
        responses={200: dict, 201: dict, 400: dict, 403: dict, 404: dict, 409: dict, 424: dict},
        tags=["Pharmacy"],
    )
    def post(self, request, prescription_id):
        serializer = PharmacyDispenseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        idempotency_key = request.headers.get("Idempotency-Key", "").strip()
        if not idempotency_key:
            raise NextCareApiError(
                code="IDEMPOTENCY_KEY_REQUIRED",
                message="Idempotency-Key is required for pharmacy dispensing.",
                status_code=400,
            )
        department = request.active_grant.user_role.department
        if department is None or department.hospital_id is None:
            raise NextCareApiError(
                code="PHARMACY_DEPARTMENT_REQUIRED",
                message="An active hospital pharmacy department is required.",
                status_code=403,
            )
        prescription = Prescription.objects.filter(
            id=prescription_id,
            patient__hospital_id=department.hospital_id,
            department__hospital_id=department.hospital_id,
            encounter__department__hospital_id=department.hospital_id,
        ).first()
        if (
            prescription is None
            or prescription.status != PrescriptionStatus.FINALIZED
            or prescription.finalized_at is None
            or (
                prescription.valid_until is not None
                and prescription.valid_until < timezone.localdate()
            )
        ):
            raise NextCareApiError(
                code="PRESCRIPTION_NOT_DISPENSABLE",
                message="Only a valid, finalized prescription may be dispensed.",
                status_code=409,
            )
        store = Store.objects.filter(
            hospital_id=department.hospital_id,
            department_id=department.id,
            store_type=StoreType.PHARMACY,
            is_active=True,
        ).first()
        if store is None:
            raise NextCareApiError(
                code="PHARMACY_STORE_UNAVAILABLE",
                message="No active pharmacy store is assigned to this department.",
                status_code=424,
            )

        item_id = serializer.validated_data["item_id"]
        quantity = serializer.validated_data["quantity"]
        item = PrescriptionItem.objects.filter(
            id=item_id,
            prescription=prescription,
            medicine__isnull=False,
            is_non_formulary=False,
        ).first()
        if item is None or item.quantity is None:
            raise NextCareApiError(
                code="PRESCRIPTION_ITEM_NOT_DISPENSABLE",
                message="The prescription item has no formulary item or authoritative quantity.",
                status_code=424,
            )

        correlation_id = getattr(request, "request_id", None)
        try:
            correlation_id = uuid.UUID(str(correlation_id))
        except (TypeError, ValueError, AttributeError):
            correlation_id = uuid.uuid4()

        def dispense():
            locked_prescription = Prescription.objects.select_for_update().get(
                id=prescription.id
            )
            if (
                locked_prescription.status != PrescriptionStatus.FINALIZED
                or locked_prescription.finalized_at is None
                or (
                    locked_prescription.valid_until is not None
                    and locked_prescription.valid_until < timezone.localdate()
                )
            ):
                raise NextCareApiError(
                    code="PRESCRIPTION_NOT_DISPENSABLE",
                    message="Only a valid, finalized prescription may be dispensed.",
                    status_code=409,
                )
            locked_item = PrescriptionItem.objects.select_for_update().get(
                id=item.id, prescription=locked_prescription
            )
            issued_delta = StockMovement.objects.filter(
                source_module="FR-PHM",
                movement_type=StockMovementType.ISSUE,
                reference_type="Dispensation",
                reference_id=locked_item.id,
            ).aggregate(total=Sum("quantity_delta"))["total"]
            issued = abs(issued_delta or Decimal("0"))
            active_reservations = StockReservation.objects.filter(
                source_module="FR-PHM",
                reference_id=locked_item.id,
                status__in=(ReservationStatus.ACTIVE, ReservationStatus.PARTIALLY_FULFILLED),
            )
            reserved_remaining = sum(
                (
                    row.reserved_quantity - row.fulfilled_quantity - row.released_quantity
                    for row in active_reservations
                ),
                Decimal("0"),
            )
            _dispense_remaining_quantity(
                prescribed=locked_item.quantity,
                issued=issued,
                reserved=reserved_remaining,
                requested=quantity,
            )

            availability = get_pharmacy_stock_availability(
                hospital_id=department.hospital_id,
                item_code=locked_item.medicine_code_snapshot,
                store_id=store.id,
            )
            available = Decimal(availability["total_available_quantity"])
            fulfill_quantity = min(quantity, available)
            if fulfill_quantity <= Decimal("0"):
                return 200, {
                    "prescription_id": str(prescription.id),
                    "item_id": str(locked_item.id),
                    "requested_quantity": format(quantity, "f"),
                    "dispensed_quantity": "0",
                    "backorder_quantity": format(quantity, "f"),
                    "issue_movements": [],
                    "billing_handoff": "deferred_no_authoritative_tariff",
                }

            reservation = reserve_stock_for_pharmacy_fefo(
                hospital_id=department.hospital_id,
                store_id=store.id,
                item_code=locked_item.medicine_code_snapshot,
                quantity=fulfill_quantity,
                reference_id=locked_item.id,
                reference_number=prescription.prescription_number,
                actor_user_id=request.user.id,
                correlation_id=correlation_id,
            )
            issues = [
                issue_reserved_stock_for_pharmacy(
                    reservation_id=uuid.UUID(reservation_id),
                    quantity=StockReservation.objects.get(id=reservation_id).reserved_quantity,
                    actor_user_id=request.user.id,
                    correlation_id=correlation_id,
                    reference_number=prescription.prescription_number,
                )
                for reservation_id in reservation["reservation_ids"]
            ]
            dispensed = sum(
                (Decimal(row["quantity_issued"]) for row in issues), Decimal("0")
            )
            body = {
                "prescription_id": str(prescription.id),
                "item_id": str(locked_item.id),
                "requested_quantity": format(quantity, "f"),
                "dispensed_quantity": format(dispensed, "f"),
                "backorder_quantity": format(quantity - dispensed, "f"),
                "issue_movements": issues,
                "billing_handoff": "deferred_no_authoritative_tariff",
            }
            return 201, body

        status_code, result, replayed = execute_idempotent_operation(
            scope=f"FR-PHM:dispense:{prescription.id}:{item.id}",
            actor_user=request.user,
            raw_idempotency_key=idempotency_key,
            payload={"prescription_id": str(prescription.id), "item_id": str(item.id), "quantity": str(quantity)},
            work_fn=dispense,
        )
        record_audit_event(
            request=request,
            actor_user=request.user,
            actor_role_code=request.active_grant.user_role.role.code,
            action="pharmacy.dispensed",
            module_code="FR-PHM",
            resource_type="PrescriptionItem",
            resource_id=item.id,
            outcome=AuditOutcome.SUCCESS,
            after_snapshot={**result, "idempotent_replay": replayed},
        )
        return api_success(result, request=request, status=status_code)


class PharmacyDispenseHistoryView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("pharmacy",)
    allowed_role_codes = ("R-06",)
    required_permissions = [("FR-PHM", "dispensation", PermissionAction.DISPENSE)]
    audit_module_code = "FR-PHM"
    audit_resource_type = "Prescription"

    @extend_schema(
        summary="Read inventory-backed patient dispense history for a prescription",
        responses={200: dict, 403: dict, 404: dict},
        tags=["Pharmacy"],
    )
    def get(self, request, prescription_id):
        department = request.active_grant.user_role.department
        if department is None or department.hospital_id is None:
            raise NextCareApiError(
                code="PHARMACY_DEPARTMENT_REQUIRED",
                message="An active hospital pharmacy department is required.",
                status_code=403,
            )
        prescription = Prescription.objects.filter(
            id=prescription_id,
            patient__hospital_id=department.hospital_id,
            department__hospital_id=department.hospital_id,
        ).first()
        if prescription is None:
            raise NextCareApiError(
                code="PRESCRIPTION_NOT_FOUND",
                message="Prescription was not found in this hospital.",
                status_code=404,
            )
        item_ids = list(
            prescription.items.values_list("id", flat=True)
        )
        movements = StockMovement.objects.filter(
            source_module="FR-PHM",
            movement_type=StockMovementType.ISSUE,
            reference_type="Dispensation",
            reference_id__in=item_ids,
            store__hospital_id=department.hospital_id,
        ).select_related("inventory_item", "stock_batch").order_by("occurred_at", "id")
        rows = [
            {
                "movement_id": str(row.id),
                "movement_number": row.movement_number,
                "prescription_item_id": str(row.reference_id),
                "item_code": row.inventory_item.item_code,
                "item_name": row.inventory_item.item_name,
                "batch_number": row.stock_batch.batch_number,
                "quantity": format(abs(row.quantity_delta), "f"),
                "occurred_at": row.occurred_at.isoformat(),
            }
            for row in movements
        ]
        return api_success(
            {
                "prescription_id": str(prescription.id),
                "prescription_number": prescription.prescription_number,
                "dispenses": rows,
            },
            request=request,
        )


class PharmacyReturnSerializer(serializers.Serializer):
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001")
    )
    disposition = serializers.ChoiceField(choices=ReturnDisposition.choices)
    reason = serializers.CharField(min_length=1, max_length=255, trim_whitespace=True)


class PharmacyDispenseReturnView(APIView):
    permission_classes = [PortalPermission]
    allowed_workspaces = ("pharmacy",)
    allowed_role_codes = ("R-06",)
    required_permissions = [("FR-PHM", "dispensation", PermissionAction.DISPENSE)]
    audit_module_code = "FR-PHM"
    audit_resource_type = "StockMovement"

    @extend_schema(
        summary="Record a pharmacy return against a committed FR-PHM issue",
        request=PharmacyReturnSerializer,
        responses={201: dict, 400: dict, 403: dict, 404: dict, 409: dict},
        tags=["Pharmacy"],
    )
    def post(self, request, original_movement_id):
        serializer = PharmacyReturnSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        idempotency_key = request.headers.get("Idempotency-Key", "").strip()
        if not idempotency_key:
            raise NextCareApiError(
                code="IDEMPOTENCY_KEY_REQUIRED",
                message="Idempotency-Key is required for pharmacy returns.",
                status_code=400,
            )

        department = request.active_grant.user_role.department
        if department is None or department.hospital_id is None:
            raise NextCareApiError(
                code="PHARMACY_DEPARTMENT_REQUIRED",
                message="An active hospital pharmacy department is required.",
                status_code=403,
            )
        movement = (
            StockMovement.objects.select_related("store")
            .filter(
                id=original_movement_id,
                movement_type=StockMovementType.ISSUE,
                source_module="FR-PHM",
                store__store_type=StoreType.PHARMACY,
                store__hospital_id=department.hospital_id,
                store__department_id=department.id,
            )
            .first()
        )
        if movement is None:
            raise NextCareApiError(
                code="ORIGINAL_MOVEMENT_NOT_FOUND",
                message="Original pharmacy issue was not found.",
                status_code=404,
            )

        correlation_id = getattr(request, "request_id", None)
        try:
            correlation_id = uuid.UUID(str(correlation_id))
        except (TypeError, ValueError, AttributeError):
            correlation_id = uuid.uuid4()
        with transaction.atomic():
            result = reverse_pharmacy_issue_contract(
                original_movement_id=movement.id,
                idempotency_key=idempotency_key,
                quantity=serializer.validated_data["quantity"],
                disposition=serializer.validated_data["disposition"],
                reason=serializer.validated_data["reason"],
                actor_user_id=request.user.id,
                correlation_id=correlation_id,
            )
            record_audit_event(
                request=request,
                actor_user=request.user,
                actor_role_code=request.active_grant.user_role.role.code,
                action="pharmacy.dispense_reversed",
                module_code="FR-PHM",
                resource_type="StockMovement",
                resource_id=movement.id,
                outcome=AuditOutcome.SUCCESS,
                reason=serializer.validated_data["reason"],
                after_snapshot=result,
            )
        return api_success(result, request=request, status=201)
