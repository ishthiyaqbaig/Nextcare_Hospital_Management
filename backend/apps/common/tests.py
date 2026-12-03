from django.test import SimpleTestCase
from django.urls import reverse


class HealthEndpointContractTests(SimpleTestCase):
    def test_health_endpoint_returns_ok_envelope(self):
        response = self.client.get(reverse("api-health"))
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["data"]["status"], "ok")
        self.assertEqual(body["data"]["design_baseline"], "V4")
        self.assertEqual(body["data"]["currency"], "INR")
        self.assertEqual(body["data"]["timezone"], "Asia/Kolkata")
        self.assertIn("request_id", body["meta"])
