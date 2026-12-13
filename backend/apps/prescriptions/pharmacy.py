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
from apps.integration.models import IntegrationOutbox
from apps.integration.services import schedule_outbox_dispatch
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

from .models import (
    PharmacyBillingServiceMapping,
    Prescription,
    PrescriptionItem,
    PrescriptionStatus,
)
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


def _resolve_pharmacy_payer_context(*, prescription, hospital_id):
    from apps.billing.models import OutpatientPayerSelection
    from apps.ipd.models import Admission

    admission = Admission.objects.select_for_update().filter(
        encounter_id=prescription.encounter_id, patient_id=prescription.patient_id,
        hospital_id=hospital_id,
    ).first()
    if admission:
        return admission.id, admission.insurance_payer_category.strip().upper()
    selection = OutpatientPayerSelection.objects.select_for_update().filter(
        encounter_id=prescription.encounter_id, patient_id=prescription.patient_id,
        hospital_id=hospital_id,
    ).first()
    if selection is None:
        raise NextCareApiError(
            code="PAYER_CONTEXT_REQUIRED",
            message="An authorized outpatient payer selection is required before dispensing medicines for billing.",
            status_code=424,
        )
    if selection.insurance_policy_id:
        policy = selection.insurance_policy
        if (
            policy.status != "active"
            or policy.valid_from > timezone.localdate()
            or policy.valid_to < timezone.localdate()
            or policy.patient_id != prescription.patient_id
            or policy.hospital_id != hospital_id
            or not policy.insurer.is_active
        ):
            raise NextCareApiError(code="PAYER_CONTEXT_INVALID", message="The selected outpatient insurance policy is no longer active.", status_code=424)
    return None, selection.payer_category.strip().upper()


def _emit_dispense_billing_events(*, issues, item, prescription, mapping, admission_id, payer_category, actor_id, correlation_id):
    event_ids = []
    for issue in issues:
        movement_id = uuid.UUID(issue["movement_id"])
        movement = StockMovement.objects.only("occurred_at", "performed_by_id", "correlation_id").get(id=movement_id)
        now = movement.occurred_at
        event_id = uuid.uuid5(uuid.NAMESPACE_URL, f"nextcare:phm:dispense:{movement_id}")
        payload = {
            "event_id": str(event_id), "source_module": "FR-PHM",
            "source_record_id": str(movement_id), "charge_key": "phm-dispense",
            "patient_id": str(prescription.patient_id),
            "encounter_id": str(prescription.encounter_id),
            "admission_id": str(admission_id) if admission_id else None,
            "payer_category": payer_category,
            "service_code": mapping.service.service_code,
            "description": f"Dispensed {item.medicine_name_snapshot}"[:240],
            "quantity": str(issue["quantity_issued"]), "unit_price": None,
            "discount_amount": "0.00", "tax_code": mapping.service.tax_code or None,
            "performed_at": now.isoformat(),
            "ordered_by_user_id": str(prescription.prescribed_by_id),
            "approved_by_user_id": str(movement.performed_by_id or actor_id),
            "idempotency_key": f"phm-dispense:{movement_id}",
            "correlation_id": str(movement.correlation_id or correlation_id),
        }
        outbox, created = IntegrationOutbox.objects.get_or_create(
            event_id=event_id,
            defaults={"event_type": "billing.charge_requested.v1", "schema_version": 1,
                "aggregate_type": "StockMovement", "aggregate_id": movement_id,
                "payload": payload, "occurred_at": now, "available_at": now,
                "correlation_id": correlation_id},
        )
        if not created and outbox.payload != payload:
            raise NextCareApiError(code="PHM_BILLING_EVENT_IDENTITY_CONFLICT", message="Dispense billing replay conflicts with the original event.", status_code=409)
        if created:
            transaction.on_commit(lambda outbox_id=str(outbox.id): schedule_outbox_dispatch(outbox_id))
        event_ids.append(str(event_id))
    return event_ids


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
                    "billing_handoff": "not_required_no_dispense",
                }

            mapping = PharmacyBillingServiceMapping.objects.select_for_update().select_related("service").filter(
                hospital_id=department.hospital_id, medicine_id=locked_item.medicine_id, is_active=True
            ).first()
            if mapping is None or not mapping.service.is_active:
                raise NextCareApiError(
                    code="PHARMACY_BILLING_MAPPING_REQUIRED",
                    message="An authorized medicine-to-billing-service mapping is required before dispensing.",
                    status_code=424,
                )
            admission_id, payer_category = _resolve_pharmacy_payer_context(
                prescription=locked_prescription, hospital_id=department.hospital_id
            )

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
            billing_event_ids = _emit_dispense_billing_events(
                issues=issues, item=locked_item, prescription=locked_prescription,
                mapping=mapping, admission_id=admission_id, payer_category=payer_category,
                actor_id=request.user.id, correlation_id=correlation_id,
            )
            body = {
                "prescription_id": str(prescription.id),
                "item_id": str(locked_item.id),
                "requested_quantity": format(quantity, "f"),
                "dispensed_quantity": format(dispensed, "f"),
                "backorder_quantity": format(quantity - dispensed, "f"),
                "issue_movements": issues,
                "billing_handoff": "queued_authoritative_tariff_resolution",
                "billing_event_ids": billing_event_ids,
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
