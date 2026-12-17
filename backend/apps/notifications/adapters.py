from __future__ import annotations

import uuid
from typing import Protocol

from apps.common.exceptions import NextCareApiError


class ExternalChannelAdapter(Protocol):
    """Approved external SMS/Email/WhatsApp gateway boundary (never simulates delivery)."""

    adapter_key: str

    def send(
        self,
        *,
        channel: str,
        destination: str,
        subject: str,
        body: str,
        language: str,
        correlation_id: uuid.UUID,
    ) -> dict[str, str]: ...


class FailClosedExternalChannelAdapter:
    """Default fail-closed adapter until vendor credentials and business contracts exist."""

    adapter_key = "fail_closed"

    def send(
        self,
        *,
        channel: str,
        destination: str,
        subject: str,
        body: str,
        language: str,
        correlation_id: uuid.UUID,
    ) -> dict[str, str]:
        raise NextCareApiError(
            code="FR_COM_PROVIDER_UNAVAILABLE",
            message=(
                f"External {channel.upper()} gateway credentials and business contracts are not configured; "
                "cannot dispatch outside in-app notifications."
            ),
            status_code=424,
        )


def get_external_channel_adapter(channel: str) -> ExternalChannelAdapter:
    return FailClosedExternalChannelAdapter()


def assert_external_channel_gateway_available(channel: str) -> None:
    """Verify live external channel provider availability (fails closed 424 by default)."""
    adapter = get_external_channel_adapter(channel)
    if isinstance(adapter, FailClosedExternalChannelAdapter):
        raise NextCareApiError(
            code="FR_COM_PROVIDER_UNAVAILABLE",
            message=(
                f"External {channel.upper()} gateway provider is not configured; "
                "external delivery fails closed without fabricated success."
            ),
            status_code=424,
        )
