"""Minimal database-backed Quality fixture integration coverage.

This deliberately reuses the module's canonical fixture builder so the test
exercises real IAM grants, workspace scope, category policy and reporting SQL.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.utils import timezone

from .models import IncidentDomain, IncidentStatus, QualityCategoryConfig, QualityIncident, QualitySeverity
from .tests import _setup_qlt_env


class CanonicalQualityFixtureTests(TestCase):
    @staticmethod
    def _ist(day: int) -> datetime:
        return datetime(2026, 12, day, 10, 0, tzinfo=ZoneInfo("Asia/Kolkata"))

    def _incident(self, env, category, number, occurred_at, *, closed_at=None):
        return QualityIncident.objects.create(
            incident_number=number,
            hospital=env["hospital"],
            category_config=category,
            incident_domain=IncidentDomain.CLINICAL_SAFETY,
            severity=QualitySeverity.MODERATE,
            status=IncidentStatus.CLOSED if closed_at else IncidentStatus.REPORTED,
            occurred_at=occurred_at,
            closed_at=closed_at,
            department=env["opd_dept"],
            title=f"Synthetic incident {number}",
            description="Synthetic incident for isolated Quality analytics regression.",
            reported_by=env["admin_user"],
        )

    def _analytics(self, env):
        response = env["admin_client"].get(
            "/api/v1/quality/indicators/",
            {"date_from": "2026-12-01", "date_to": "2026-12-31"},
        )
        self.assertEqual(response.status_code, 200, response.content[:400])
        return response.json()["data"]["incidents"]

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

    def test_incident_occurrence_trend_uses_occurred_at(self):
        env = _setup_qlt_env()
        category = QualityCategoryConfig.objects.create(
            hospital=env["hospital"], domain_type="incident", category_code="FIX-TREND",
            name="Fixture trend", is_hospital_approved=True, created_by=env["admin_user"],
            updated_by=env["admin_user"],
        )
        self._incident(env, category, "INC-FIX-T-01", self._ist(2))
        self._incident(env, category, "INC-FIX-T-02", self._ist(2))
        self._incident(env, category, "INC-FIX-T-03", self._ist(5))
        self._incident(env, category, "INC-FIX-T-04", datetime(2026, 11, 20, 10, tzinfo=ZoneInfo("Asia/Kolkata")))
        trend = self._analytics(env)["trend"]
        self.assertEqual(sum(row["reported"] for row in trend), 3)
        self.assertEqual([row["reported"] for row in trend], [2, 1])

    def test_incident_closure_trend_uses_closed_at(self):
        env = _setup_qlt_env()
        category = QualityCategoryConfig.objects.create(
            hospital=env["hospital"], domain_type="incident", category_code="FIX-CLOSE",
            name="Fixture closure", is_hospital_approved=True, created_by=env["admin_user"],
            updated_by=env["admin_user"],
        )
        self._incident(env, category, "INC-FIX-C-01", self._ist(1), closed_at=self._ist(3))
        self._incident(env, category, "INC-FIX-C-02", self._ist(2), closed_at=self._ist(8))
        self._incident(env, category, "INC-FIX-C-03", self._ist(4), closed_at=self._ist(8))
        self._incident(env, category, "INC-FIX-C-04", self._ist(6))
        closure = self._analytics(env)["closed_trend"]
        self.assertEqual(sum(row["closed"] for row in closure), 3)
        self.assertEqual([row["closed"] for row in closure], [1, 2])

    def test_incident_closed_in_period_but_occurred_before_period(self):
        env = _setup_qlt_env()
        category = QualityCategoryConfig.objects.create(
            hospital=env["hospital"], domain_type="incident", category_code="FIX-CROSS",
            name="Fixture cross period", is_hospital_approved=True, created_by=env["admin_user"],
            updated_by=env["admin_user"],
        )
        self._incident(env, category, "INC-FIX-X-01", datetime(2026, 11, 20, 10, tzinfo=ZoneInfo("Asia/Kolkata")), closed_at=self._ist(5))
        analytics = self._analytics(env)
        self.assertEqual(sum(row["reported"] for row in analytics["trend"]), 0)
        self.assertEqual(sum(row["closed"] for row in analytics["closed_trend"]), 1)

