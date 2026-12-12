from __future__ import annotations

from typing import Protocol

from django.apps import apps as django_apps

from apps.common.exceptions import NextCareApiError

from .models import InsurerMaster, PatientInsurancePolicy


class ExternalPayerAdapter(Protocol):
    """Documented payer/TPA API boundary; never fabricates insurer approvals or settlements."""

    adapter_key: str

    def verify_eligibility(
        self, *, insurer: InsurerMaster, policy: PatientInsurancePolicy
    ) -> dict: ...


class FailClosedExternalPayerAdapter:
    """Default adapter failing closed when no verified external payer/TPA gateway exists."""

    adapter_key = "fail_closed"

    def verify_eligibility(
        self, *, insurer: InsurerMaster, policy: PatientInsurancePolicy
    ) -> dict:
        raise NextCareApiError(
            code="INSURANCE_PAYER_ADAPTER_UNAVAILABLE",
            message=(
                f"External insurer/TPA verification adapter '{insurer.external_adapter_key}' "
                "is not configured; never represent unverified eligibility as approved coverage."
            ),
            status_code=424,
        )


def get_external_payer_adapter(insurer: InsurerMaster) -> ExternalPayerAdapter:
    return FailClosedExternalPayerAdapter()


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
    """Fail closed with HTTP 424 until Abhiram's FR-FIN (apps.finance) ledger posting exists."""
    if not django_apps.is_installed("apps.finance"):
        raise NextCareApiError(
            code="FR_FIN_LEDGER_UNAVAILABLE",
            message=(
                "Automated Finance & Accounting ledger posting requires FR-FIN (apps.finance), "
                "which is not yet available."
            ),
            status_code=424,
        )
