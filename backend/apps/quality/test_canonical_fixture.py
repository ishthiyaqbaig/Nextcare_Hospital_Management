"""Minimal database-backed Quality fixture integration coverage.

This deliberately reuses the module's canonical fixture builder so the test
exercises real IAM grants, workspace scope, category policy and reporting SQL.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.utils import timezone

from .models import (
    GrievanceStatus,
    IncidentDomain,
    IncidentStatus,
    InfectionControlRecord,
    InfectionControlStatus,
    InfectionType,
    QualityCategoryConfig,
    QualityDomainType,
    QualityGrievance,
    QualityIncident,
    QualitySeverity,
)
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

    def _category(self, env, code, domain=QualityDomainType.INCIDENT):
        return QualityCategoryConfig.objects.create(
            hospital=env["hospital"], domain_type=domain, category_code=code,
            name=f"Fixture {code}", is_hospital_approved=True,
            created_by=env["admin_user"], updated_by=env["admin_user"],
        )

    def _grievance(self, env, category, number, received_at, *, resolved_at=None):
        grievance = QualityGrievance.objects.create(
            grievance_number=number, hospital=env["hospital"], category_config=category,
            subject=f"Synthetic grievance {number}",
            description="Synthetic grievance for isolated Quality analytics regression.",
            status=GrievanceStatus.RESOLVED if resolved_at else GrievanceStatus.REGISTERED,
            sla_due_at=received_at + timedelta(days=2), submitted_by=env["admin_user"],
            resolved_by=env["admin_user"] if resolved_at else None,
            resolved_at=resolved_at,
        )
        QualityGrievance.objects.filter(id=grievance.id).update(created_at=received_at)
        return grievance

    def _infection(self, env, category, number, detected_at):
        infection = InfectionControlRecord.objects.create(
            surveillance_number=number, hospital=env["hospital"], category_config=category,
            infection_type=InfectionType.SSI, severity=QualitySeverity.MODERATE,
            status=InfectionControlStatus.DETECTED, department=env["opd_dept"],
            organism_or_exposure="Synthetic exposure", clinical_or_unit_notes="Synthetic isolated regression record.",
            detected_at=detected_at, reported_by=env["admin_user"],
        )
        return infection

    def _all_analytics(self, env):
        response = env["admin_client"].get(
            "/api/v1/quality/indicators/",
            {"date_from": "2026-12-01", "date_to": "2026-12-31"},
        )
        self.assertEqual(response.status_code, 200, response.content[:400])
        return response.json()["data"]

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

    def test_grievance_receipt_trend_uses_created_at(self):
        env = _setup_qlt_env()
        category = self._category(env, "FIX-GR-RECEIPT", QualityDomainType.COMPLAINT)
        self._grievance(env, category, "GRV-FIX-R-01", self._ist(2))
        self._grievance(env, category, "GRV-FIX-R-02", self._ist(2))
        self._grievance(env, category, "GRV-FIX-R-03", self._ist(5))
        self._grievance(env, category, "GRV-FIX-R-04", datetime(2026, 11, 20, 10, tzinfo=ZoneInfo("Asia/Kolkata")))
        trend = self._all_analytics(env)["grievances"]["trend"]
        self.assertEqual(sum(row["received"] for row in trend), 3)
        self.assertEqual([row["received"] for row in trend], [2, 1])

    def test_grievance_resolution_trend_uses_resolved_at(self):
        env = _setup_qlt_env()
        category = self._category(env, "FIX-GR-RESOLVE", QualityDomainType.COMPLAINT)
        self._grievance(env, category, "GRV-FIX-S-01", self._ist(1), resolved_at=self._ist(3))
        self._grievance(env, category, "GRV-FIX-S-02", self._ist(2), resolved_at=self._ist(8))
        self._grievance(env, category, "GRV-FIX-S-03", self._ist(4), resolved_at=self._ist(8))
        resolution = self._all_analytics(env)["grievances"]["resolution_trend"]
        self.assertEqual(sum(row["resolved"] for row in resolution), 3)
        self.assertEqual([row["resolved"] for row in resolution], [1, 2])

    def test_grievance_resolved_in_period_but_received_before_period(self):
        env = _setup_qlt_env()
        category = self._category(env, "FIX-GR-CROSS", QualityDomainType.COMPLAINT)
        self._grievance(env, category, "GRV-FIX-X-01", datetime(2026, 11, 20, 10, tzinfo=ZoneInfo("Asia/Kolkata")), resolved_at=self._ist(5))
        grievances = self._all_analytics(env)["grievances"]
        self.assertEqual(sum(row["received"] for row in grievances["trend"]), 0)
        self.assertEqual(sum(row["resolved"] for row in grievances["resolution_trend"]), 1)

    def test_unresolved_grievances_excluded_from_resolution_trend(self):
        env = _setup_qlt_env()
        category = self._category(env, "FIX-GR-UNRES", QualityDomainType.COMPLAINT)
        self._grievance(env, category, "GRV-FIX-U-01", self._ist(3))
        self._grievance(env, category, "GRV-FIX-U-02", self._ist(4), resolved_at=datetime(2027, 1, 2, 10, tzinfo=ZoneInfo("Asia/Kolkata")))
        self._grievance(env, category, "GRV-FIX-U-03", self._ist(5), resolved_at=self._ist(9))
        resolution = self._all_analytics(env)["grievances"]["resolution_trend"]
        self.assertEqual(sum(row["resolved"] for row in resolution), 1)

    def test_infection_detection_trend_uses_detected_at(self):
        env = _setup_qlt_env()
        category = self._category(env, "FIX-INF-TREND", QualityDomainType.INFECTION_CONTROL)
        self._infection(env, category, "INF-FIX-T-01", self._ist(4))
        self._infection(env, category, "INF-FIX-T-02", self._ist(4))
        self._infection(env, category, "INF-FIX-T-03", self._ist(9))
        self._infection(env, category, "INF-FIX-T-04", datetime(2026, 11, 25, 10, tzinfo=ZoneInfo("Asia/Kolkata")))
        trend = self._all_analytics(env)["infection_control"]["trend"]
        self.assertEqual(sum(row["reported"] for row in trend), 3)
        self.assertEqual([row["reported"] for row in trend], [2, 1])

    def test_infection_detection_reporting_period_boundaries(self):
        env = _setup_qlt_env()
        category = self._category(env, "FIX-INF-BOUND", QualityDomainType.INFECTION_CONTROL)
        zone = ZoneInfo("Asia/Kolkata")
        self._infection(env, category, "INF-FIX-B-01", datetime(2026, 11, 30, 23, 59, 59, tzinfo=zone))
        self._infection(env, category, "INF-FIX-B-02", datetime(2026, 12, 1, 0, 0, 0, tzinfo=zone))
        self._infection(env, category, "INF-FIX-B-03", datetime(2026, 12, 31, 23, 59, 59, tzinfo=zone))
        self._infection(env, category, "INF-FIX-B-04", datetime(2027, 1, 1, 0, 0, 0, tzinfo=zone))
        trend = self._all_analytics(env)["infection_control"]["trend"]
        self.assertEqual(sum(row["reported"] for row in trend), 2)

