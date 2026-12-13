import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.common.exceptions import NextCareApiError

from . import pharmacy
from .models import PrescriptionStatus
from .pharmacy import (
    PharmacyDispenseReturnView,
    PharmacyQueueView,
    _dispense_remaining_quantity,
)


class PharmacyQueueTests(SimpleTestCase):
    def test_anonymous_client_is_denied(self):
        response = APIClient().get("/api/v1/pharmacy/queue/")
        self.assertIn(response.status_code, (401, 403))

    def test_anonymous_pharmacy_dispense_is_denied(self):
        response = APIClient().post(
            f"/api/v1/pharmacy/prescriptions/{uuid.uuid4()}/dispense/",
            {"item_id": str(uuid.uuid4()), "quantity": "1.000"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="pharmacy-anonymous-dispense",
        )
        self.assertIn(response.status_code, (401, 403))

    def test_partial_stock_does_not_expand_prescribed_quantity(self):
        remaining = _dispense_remaining_quantity(
            prescribed=Decimal("3.000"),
            issued=Decimal("1.000"),
            reserved=Decimal("0.500"),
            requested=Decimal("1.500"),
        )
        self.assertEqual(remaining, Decimal("1.500"))

    def test_overdispensing_after_cumulative_issues_is_rejected(self):
        with self.assertRaises(NextCareApiError) as exc:
            _dispense_remaining_quantity(
                prescribed=Decimal("2.000"),
                issued=Decimal("1.500"),
                reserved=Decimal("0.250"),
                requested=Decimal("0.500"),
            )
        self.assertEqual(exc.exception.status_code, 409)

    def test_dispense_reserves_fefo_available_quantity_and_reports_backorder(self):
        prescription_id, item_id, reservation_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        hospital_id, department_id, actor_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        department = SimpleNamespace(id=department_id, hospital_id=hospital_id)
        prescription = SimpleNamespace(
            id=prescription_id,
            status=PrescriptionStatus.FINALIZED,
            finalized_at=object(),
            valid_until=None,
            prescription_number="RX-TEST-1",
        )
        item = SimpleNamespace(
            id=item_id,
            quantity=Decimal("3.000"),
            medicine_code_snapshot="MED-1",
        )
        store = SimpleNamespace(id=uuid.uuid4())
        prescriptions = Mock()
        prescriptions.objects.filter.return_value.first.return_value = prescription
        prescriptions.objects.select_for_update.return_value.get.return_value = prescription
        items = Mock()
        items.objects.filter.return_value.first.return_value = item
        items.objects.select_for_update.return_value.get.return_value = item
        stores = Mock()
        stores.objects.filter.return_value.first.return_value = store
        movements = Mock()
        movements.objects.filter.return_value.aggregate.return_value = {"total": None}
        reservations = Mock()
        reservations.objects.filter.return_value = []
        reservations.objects.get.return_value = SimpleNamespace(reserved_quantity=Decimal("1.000"))
        issue = {"quantity_issued": "1.000", "movement_id": str(uuid.uuid4())}

        completed = {}

        def execute(*, work_fn, scope, raw_idempotency_key, **_kwargs):
            cache_key = (scope, raw_idempotency_key)
            if cache_key in completed:
                status_code, body = completed[cache_key]
                return status_code, body, True
            status_code, body = work_fn()
            completed[cache_key] = (status_code, body)
            return status_code, body, False

        request = SimpleNamespace(
            data={"item_id": str(item_id), "quantity": "2.000"},
            headers={"Idempotency-Key": "dispense-partial-1"},
            active_grant=SimpleNamespace(user_role=SimpleNamespace(department=department, role=SimpleNamespace(code="R-06"))),
            user=SimpleNamespace(id=actor_id),
            request_id=uuid.uuid4(),
        )
        api_responses = []
        with (
            patch.object(pharmacy, "Prescription", prescriptions),
            patch.object(pharmacy, "PrescriptionItem", items),
            patch.object(pharmacy, "Store", stores),
            patch.object(pharmacy, "StockMovement", movements),
            patch.object(pharmacy, "StockReservation", reservations),
            patch.object(pharmacy, "get_pharmacy_stock_availability", side_effect=[{"total_available_quantity": "1.000"}, {"total_available_quantity": "0.000"}]) as availability,
            patch.object(pharmacy, "reserve_stock_for_pharmacy_fefo", return_value={"reservation_ids": [str(reservation_id)]}) as reserve,
            patch.object(pharmacy, "issue_reserved_stock_for_pharmacy", return_value=issue) as issue_stock,
            patch.object(pharmacy, "execute_idempotent_operation", side_effect=execute),
            patch.object(pharmacy, "record_audit_event"),
            patch.object(pharmacy, "api_success", side_effect=lambda data, **kwargs: (api_responses.append(data) or SimpleNamespace(status_code=kwargs["status"]))),
        ):
            response = pharmacy.PharmacyDispenseView().post(request, prescription_id)
            replay = pharmacy.PharmacyDispenseView().post(request, prescription_id)
            request.headers["Idempotency-Key"] = "dispense-zero-eligible"
            zero_stock = pharmacy.PharmacyDispenseView().post(request, prescription_id)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(replay.status_code, 201)
        self.assertEqual(zero_stock.status_code, 200)
        self.assertEqual(reserve.call_count, 1)
        self.assertEqual(reserve.call_args.kwargs["quantity"], Decimal("1.000"))
        self.assertEqual(api_responses[-1]["dispensed_quantity"], "0")
        self.assertEqual(api_responses[-1]["backorder_quantity"], "2.000")
        self.assertEqual(issue_stock.call_count, 1)
        availability.assert_called()

    @patch("apps.prescriptions.pharmacy.paginate_queryset")
    @patch("apps.prescriptions.pharmacy.list_prescriptions_queryset")
    def test_queue_applies_eligibility_after_canonical_scope(self, list_prescriptions, paginate):
        request = Mock()
        PharmacyQueueView().get(request)
        list_prescriptions.assert_called_once_with(request)
        args, kwargs = list_prescriptions.return_value.filter.call_args
        self.assertEqual(kwargs["status"], PrescriptionStatus.FINALIZED)
        self.assertFalse(kwargs["finalized_at__isnull"])
        self.assertIn("valid_until__gte", {field for field, _ in args[0].children})
        self.assertIs(paginate.call_args.args[0], list_prescriptions.return_value.filter.return_value)

class PharmacyReturnContractTests(TestCase):
    @patch("apps.prescriptions.pharmacy.record_audit_event")
    @patch("apps.prescriptions.pharmacy.reverse_pharmacy_issue_contract")
    @patch("apps.prescriptions.pharmacy.StockMovement.objects")
    def test_return_uses_stable_issue_identity_and_inventory_idempotency(
        self, movements, reverse, _audit
    ):
        movement_id = uuid.uuid4()
        actor_id = uuid.uuid4()
        department = SimpleNamespace(id=uuid.uuid4(), hospital_id=uuid.uuid4())
        role = SimpleNamespace(code="R-06")
        request = SimpleNamespace(
            data={"quantity": "1.250", "disposition": "quarantine", "reason": "Package returned"},
            headers={"Idempotency-Key": "pharmacy-return-001"},
            active_grant=SimpleNamespace(
                user_role=SimpleNamespace(department=department, role=role)
            ),
            user=SimpleNamespace(id=actor_id),
            request_id=uuid.uuid4(),
        )
        movement = SimpleNamespace(id=movement_id)
        movements.select_related.return_value.filter.return_value.first.return_value = movement
        reverse.return_value = {"return_id": str(uuid.uuid4()), "disposition": "quarantine"}

        response = PharmacyDispenseReturnView().post(request, movement_id)

        self.assertEqual(response.status_code, 201)
        reverse.assert_called_once_with(
            original_movement_id=movement_id,
            idempotency_key="pharmacy-return-001",
            quantity=Decimal("1.250"),
            disposition="quarantine",
            reason="Package returned",
            actor_user_id=actor_id,
            correlation_id=request.request_id,
        )
