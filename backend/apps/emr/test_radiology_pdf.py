from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.http import Http404
from django.test import SimpleTestCase
from rest_framework.exceptions import PermissionDenied

from .services import _read_released_radiology_integration
from .views import EmrRadiologyPdfView


class RadiologyPdfTests(SimpleTestCase):
    def test_empty_encounter_scope(self):
        feed = _read_released_radiology_integration(patient=None, encounter_ids=[])
        self.assertEqual(feed["items"], [])

    @patch("apps.emr.views.prepare_patient_timeline_queryset", side_effect=PermissionDenied)
    @patch("apps.emr.views.released_radiology_versions")
    def test_denied_patient_stops_before_report_lookup(self, versions, authorize):
        with self.assertRaises(PermissionDenied):
            EmrRadiologyPdfView().get(Mock(), uuid4(), uuid4(), 1)
        versions.assert_not_called()

    @patch("apps.emr.views.record_audit_event")
    @patch("apps.emr.views.render_imaging_report_pdf", return_value=b"%PDF-test")
    @patch("apps.emr.views.get_object_or_404")
    @patch("apps.emr.views.released_radiology_versions")
    @patch("apps.emr.views.prepare_patient_timeline_queryset")
    def test_pdf_is_scoped_versioned_private_and_audited(
        self, authorize, versions, lookup, render, audit
    ):
        patient, encounters = Mock(), Mock()
        actor = SimpleNamespace(user=Mock(), role_code="R-03")
        authorize.return_value = patient, actor, encounters
        patient_id, report_id = uuid4(), uuid4()
        response = EmrRadiologyPdfView().get(Mock(), patient_id, report_id, 2)
        versions.assert_called_once_with(patient=patient, encounter_ids=encounters.values.return_value)
        self.assertEqual(lookup.call_args.kwargs, {"report_id": report_id, "version": 2})
        render.assert_called_once_with(lookup.return_value.report, lookup.return_value)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        audit.assert_called_once()
        lookup.side_effect = Http404
        with self.assertRaises(Http404):
            EmrRadiologyPdfView().get(Mock(), patient_id, report_id, 3)
        self.assertEqual(render.call_count, 1)
