from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from .models import PrescriptionStatus
from .pharmacy import PharmacyQueueView


class PharmacyQueueTests(SimpleTestCase):
    def test_anonymous_client_is_denied(self):
        response = APIClient().get("/api/v1/pharmacy/queue/")
        self.assertIn(response.status_code, (401, 403))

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
