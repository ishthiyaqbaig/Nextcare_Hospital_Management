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
        pk="report-id",
        status=ImagingReportStatus.RELEASED,
        current_version=1,
        approved_by=object(),
        approved_at=object(),
        released_by=object(),
        released_at=object(),
        order=object(),
        versions=SimpleNamespace(get=Mock(return_value=old_version)),
        save=Mock(),
    )
    manager = SimpleNamespace(get=Mock(return_value=report))
    actor = object()
    draft = {"findings": "Updated", "impression": "Updated"}

    with (
        patch.object(
            services.ImagingReport.objects,
            "select_for_update",
            return_value=manager,
        ) as lock_report,
        patch.object(services.ImagingReportVersion.objects, "create") as create_version,
        patch.object(services, "transition") as transition,
    ):
        services.amend_report.__wrapped__(report, actor, draft)

    lock_report.assert_called_once_with()
    manager.get.assert_called_once_with(pk=report.pk)
    assert report.status == ImagingReportStatus.DRAFT
    assert report.current_version == 2
    assert report.approved_by is None and report.approved_at is None
    assert report.released_by is None and report.released_at is None
    report.save.assert_called_once_with()
    assert old_version.status == ImagingReportStatus.SUPERSEDED
    old_version.save.assert_called_once_with(update_fields=["status"])
    create_version.assert_called_once_with(
        report=report, version=2, authored_by=actor, **draft
    )
    transition.assert_called_once_with(
        report.order, to_status="reported", actor=actor, reason="report_amended"
    )


def test_radiology_completion_and_release_follow_report_approval_lifecycle():
    order = SimpleNamespace(pk="order-id", status="in_progress", save=Mock())
    manager = SimpleNamespace(get=Mock(return_value=order))
    actor = object()
    with (
        patch.object(services.ImagingOrder.objects, "select_for_update", return_value=manager),
        patch.object(services.ImagingOrderEvent.objects, "create") as create_event,
        patch.object(services, "timezone") as clock,
    ):
        clock.now.return_value = object()
        services.transition.__wrapped__(order, to_status="completed", actor=actor)
        assert order.status == "completed"
        services.transition.__wrapped__(order, to_status="reported", actor=actor)
        services.transition.__wrapped__(order, to_status="approved", actor=actor)
        services.transition.__wrapped__(order, to_status="released", actor=actor)
    assert manager.get.call_count == 4
    assert all(call.kwargs == {"pk": order.pk} for call in manager.get.call_args_list)
    assert create_event.call_count == 4
