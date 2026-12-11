"""PACS boundary; vendor connectivity is deliberately opt-in and not fabricated."""
from dataclasses import dataclass
from typing import Protocol

from django.conf import settings


@dataclass(frozen=True)
class PACSStudyResult:
    external_study_id: str | None
    status: str
    detail: str = ""


class PACSAdapter(Protocol):
    def register_study(self, *, order_id: str, modality_code: str) -> PACSStudyResult: ...


class NullPACSAdapter:
    """Safe fallback for deployments without an approved PACS vendor adapter."""
    def register_study(self, *, order_id: str, modality_code: str) -> PACSStudyResult:
        return PACSStudyResult(
            external_study_id=None,
            status="not_configured",
            detail="PACS integration is not configured for this deployment.",
        )


def get_pacs_adapter() -> PACSAdapter:
    configured = getattr(settings, "RADIOLOGY_PACS_ADAPTER", "null")
    if configured != "null":
        raise RuntimeError("Configured PACS adapter is not available in this deployment.")
    return NullPACSAdapter()
