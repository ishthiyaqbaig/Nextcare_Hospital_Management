from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from apps.common.exceptions import NextCareApiError

from .models import TelemedicineConsultation, TelemedicineProviderConfig


@dataclass(frozen=True)
class VideoSessionProvisionResult:
    """Normalized response returned by a verified external video provider adapter."""

    adapter_key: str
    external_room_ref: str
    participant_join_endpoint: str | None
    expires_at: datetime


class TelemedicineVideoProviderAdapter(Protocol):
    """Documented adapter boundary isolating vendor SDKs/credentials from clinical workflows."""

    adapter_key: str

    def provision_session(
        self,
        *,
        consultation: TelemedicineConsultation,
        provider_config: TelemedicineProviderConfig,
    ) -> VideoSessionProvisionResult: ...

    def issue_participant_join(
        self,
        *,
        consultation: TelemedicineConsultation,
        provider_config: TelemedicineProviderConfig,
        role_type: str,
        participant_user_id: str,
        expires_at: datetime,
    ) -> dict[str, Any]: ...

    def revoke_session(
        self,
        *,
        consultation: TelemedicineConsultation,
        provider_config: TelemedicineProviderConfig,
        reason: str,
    ) -> dict[str, Any]: ...


class FailClosedVideoProviderAdapter:
    """Default fail-closed adapter when no approved external vendor SDK is configured."""

    adapter_key = "fail_closed"

    def provision_session(
        self,
        *,
        consultation: TelemedicineConsultation,
        provider_config: TelemedicineProviderConfig,
    ) -> VideoSessionProvisionResult:
        raise NextCareApiError(
            code="TELEMEDICINE_PROVIDER_UNAVAILABLE",
            message=(
                f"Video provider adapter '{provider_config.adapter_key}' is not configured "
                "for live session provisioning; refusing to fabricate session URLs or credentials."
            ),
            status_code=424,
        )

    def issue_participant_join(
        self,
        *,
        consultation: TelemedicineConsultation,
        provider_config: TelemedicineProviderConfig,
        role_type: str,
        participant_user_id: str,
        expires_at: datetime,
    ) -> dict[str, Any]:
        raise NextCareApiError(
            code="TELEMEDICINE_PROVIDER_UNAVAILABLE",
            message=(
                f"Video provider adapter '{provider_config.adapter_key}' is not configured "
                "for participant join tokens."
            ),
            status_code=424,
        )

    def revoke_session(
        self,
        *,
        consultation: TelemedicineConsultation,
        provider_config: TelemedicineProviderConfig,
        reason: str,
    ) -> dict[str, Any]:
        raise NextCareApiError(
            code="TELEMEDICINE_PROVIDER_REVOCATION_UNAVAILABLE",
            message=(
                f"Video provider adapter '{provider_config.adapter_key}' does not implement remote "
                "session/participant revocation; provider-side termination remains blocked pending vendor SDK."
            ),
            status_code=424,
        )


def validate_provider_and_regulatory_readiness(
    hospital, provider_config: TelemedicineProviderConfig | None = None
) -> TelemedicineProviderConfig:
    """Fail closed unless the hospital has an active, regulatory-approved provider config."""
    cfg = provider_config
    if cfg is None:
        cfg = (
            TelemedicineProviderConfig.objects.filter(
                hospital=hospital, is_active=True
            )
            .order_by("-is_regulatory_approved", "provider_code")
            .first()
        )
    if cfg is None or not cfg.is_active:
        raise NextCareApiError(
            code="TELEMEDICINE_PROVIDER_UNAVAILABLE",
            message="No active telemedicine video provider configuration exists for this hospital.",
            status_code=424,
        )
    if not cfg.is_regulatory_approved or not (cfg.regulatory_reference or "").strip():
        raise NextCareApiError(
            code="TELEMEDICINE_REGULATORY_APPROVAL_REQUIRED",
            message=(
                "Telemedicine session activation is blocked until documented regulatory approval "
                "is recorded on the hospital provider configuration."
            ),
            status_code=424,
        )
    return cfg


def get_video_provider_adapter(
    provider_config: TelemedicineProviderConfig,
) -> TelemedicineVideoProviderAdapter:
    """Resolve the active vendor adapter; defaults strictly to fail-closed."""
    return FailClosedVideoProviderAdapter()
