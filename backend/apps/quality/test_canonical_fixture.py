"""Minimal database-backed Quality fixture integration coverage.

This deliberately reuses the module's canonical fixture builder so the test
exercises real IAM grants, workspace scope, category policy and reporting SQL.
"""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .models import IncidentDomain, QualityCategoryConfig, QualityIncident, QualitySeverity
from .services import get_quality_indicators
from .tests import _setup_qlt_env


class CanonicalQualityFixtureTests(TestCase):
    def test_authorized_actor_reports_synthetic_incident(self):
        env = _setup_qlt_env()
        hospital = env["hospital"]
        department = env["opd_dept"]
        actor = env["admin_user"]

        category = QualityCategoryConfig.objects.create(
            hospital=hospital,
            domain_type="incident",
            category_code="FIXTURE-EQUIPMENT",
            name="Fixture equipment safety",
            default_severity=QualitySeverity.MODERATE,
            is_hospital_approved=True,
            is_active=True,
            created_by=actor,
            updated_by=actor,
        )
        occurred_at = timezone.now() - timedelta(minutes=5)
        incident = QualityIncident.objects.create(
            incident_number="INC-FIXTURE-0001",
            hospital=hospital,
            category_config=category,
            incident_domain=IncidentDomain.CLINICAL_SAFETY,
            severity=QualitySeverity.MODERATE,
            occurred_at=occurred_at,
            department=department,
            title="Synthetic equipment checklist omission",
            description=(
                "Synthetic equipment checklist omission for isolated Quality "
                "regression verification. No actual patient involvement or harm."
            ),
            reported_by=actor,
        )

        self.assertEqual(incident.hospital_id, hospital.id)
        self.assertEqual(incident.department_id, department.id)
        self.assertEqual(incident.category_config_id, category.id)
        self.assertIsNone(env["admin_grant"].revoked_at)

        response = env["admin_client"].get(
            "/api/v1/quality/indicators/",
            {"date_from": occurred_at.date().isoformat(), "date_to": occurred_at.date().isoformat()},
        )
        self.assertEqual(response.status_code, 200, response.content[:400])
        payload = response.json()["data"]
        self.assertEqual(payload["hospital_id"], str(hospital.id))
        self.assertGreaterEqual(payload["incidents"]["total"], 1)
        self.assertTrue(
            any(row["count"] >= 1 for row in payload["incidents"]["by_domain"])
        )

