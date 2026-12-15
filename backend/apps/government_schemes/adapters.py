from __future__ import annotations

from django.apps import apps as django_apps

from apps.common.exceptions import NextCareApiError


def assert_external_gov_gateway_available(
    *,
    scheme_code: str = "",
    error_code: str = "GOV_EXTERNAL_PORTAL_UNAVAILABLE",
) -> None:
    """Fail closed when no verified NHA/PM-JAY/State scheme gateway integration exists."""
    label = f" for scheme '{scheme_code}'" if scheme_code else ""
    raise NextCareApiError(
        code=error_code,
        message=(
            f"External government healthcare scheme portal interface{label} is not configured; "
            "cannot verify eligibility, approve package rates, or submit/settle electronically."
        ),
        status_code=424,
    )


def assert_document_file_available_for_external_attachment() -> None:
    """Fail closed with HTTP 424 until Developer A DocumentFile (apps.documents) exists."""
    if not django_apps.is_installed("apps.documents"):
        raise NextCareApiError(
            code="DOCUMENT_SERVICE_UNAVAILABLE",
            message=(
                "External DocumentFile storage service (apps.documents) is unavailable; "
                "cannot bind external binary document_file_id."
            ),
            status_code=424,
        )


def assert_finance_posting_available() -> None:
    """Fail closed while settlement-to-ledger posting and account mapping remain unwired."""
    raise NextCareApiError(
        code="FR_FIN_LEDGER_UNAVAILABLE",
        message=(
            "Automated settlement posting requires an integrated FR-FIN claim settlement "
            "consumer and approved account mapping; the general ledger module does not define it."
        ),
        status_code=424,
    )
