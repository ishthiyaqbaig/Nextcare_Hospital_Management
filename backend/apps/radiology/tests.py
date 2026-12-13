from types import SimpleNamespace
from unittest.mock import Mock, patch

from apps.radiology import services
from apps.radiology.models import ImagingReportStatus


def test_radiology_numbers_use_shared_financial_year_allocator():
    with patch.object(
        services,
        "allocate_sequence_number",
        return_value=("RAD-27-000042", object(), 42),
    ) as allocate:
        assert services._number("RAD_ORDER", "RAD") == "RAD-27-000042"
    allocate.assert_called_once_with(
        "RAD_ORDER", default_prefix="RAD", default_padding=6
    )


def test_released_radiology_amendment_reopens_approval_lifecycle():
    old_version = SimpleNamespace(status=ImagingReportStatus.RELEASED, save=Mock())
    report = SimpleNamespace(
        status=ImagingReportStatus.RELEASED,
        current_version=1,
        approved_by=object(),
        approved_at=object(),
        released_by=object(),
        released_at=object(),
        order=object(),
        versions=SimpleNamespace(get=Mock(return_value=old_version), create=Mock()),
        save=Mock(),
    )
    manager = SimpleNamespace(get=Mock(return_value=report))
    actor = object()
    draft = {"findings": "Updated", "impression": "Updated"}

    with (
        patch.object(services.ImagingReport.objects, "select_for_update", return_value=manager),
        patch.object(services, "transition") as transition,
    ):
        services.amend_report.__wrapped__(report, actor, draft)

    assert report.status == ImagingReportStatus.DRAFT
    assert report.current_version == 2
    assert old_version.status == ImagingReportStatus.SUPERSEDED
    transition.assert_called_once_with(
        report.order, to_status="reported", actor=actor, reason="report_amended"
    )
