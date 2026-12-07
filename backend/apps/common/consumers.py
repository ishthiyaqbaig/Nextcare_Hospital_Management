import json
import logging
import uuid
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

from apps.iam.authentication import hash_session_token
from apps.iam.models import AccountState, UserSession
from apps.iam.services import (
    active_grants_for_user,
    is_workspace_department_authorized,
)

from .realtime import RealtimePayloadError, validate_realtime_envelope_async

logger = logging.getLogger("nextcare.realtime")


class HealthConsumer(AsyncWebsocketConsumer):
    """Public diagnostic WebSocket consumer for /ws/v1/health/ (never broadcasts PHI)."""

    async def connect(self):
        await self.accept()
        await self.send(
            text_data=json.dumps(
                {
                    "event_type": "system.ws.connected",
                    "schema_version": 1,
                }
            )
        )

    async def receive(self, text_data=None, bytes_data=None):
        await self.send(
            text_data=json.dumps(
                {
                    "event_type": "system.ws.pong",
                    "schema_version": 1,
                }
            )
        )


@database_sync_to_async
def _is_authorized_for_workspace(
    user, session, workspace_slug: str, department_id: str | None = None
) -> tuple[bool, str | None, str | None]:
    if not user or not user.is_authenticated:
        return False, None, None
    if not user.is_active or user.account_state != AccountState.ACTIVE:
        return False, None, None
    raw_token = session.get("nc_session_token") if session else None
    if not raw_token:
        return False, None, None
    session_hash = hash_session_token(raw_token)
    now = timezone.now()
    valid_session = UserSession.objects.filter(
        user=user,
        session_hash=session_hash,
        revoked_at__isnull=True,
        expires_at__gt=now,
    ).exists()
    if not valid_session:
        return False, None, None

    grants = list(active_grants_for_user(user).filter(workspace__slug=workspace_slug))
    if not grants:
        return False, None, None

    if department_id is not None:
        try:
            normalized_dept = str(uuid.UUID(department_id))
        except (TypeError, ValueError):
            return False, None, None
        for grant in grants:
            if is_workspace_department_authorized(
                user,
                grant,
                workspace_slug=workspace_slug,
                department_id=normalized_dept,
            ):
                return True, session_hash, normalized_dept
        return False, None, None

    primary_dept = grants[0].user_role.department_id
    return True, session_hash, (str(primary_dept) if primary_dept else None)


def _extract_department_id(scope: dict) -> str | None:
    raw_qs = scope.get("query_string", b"")
    if isinstance(raw_qs, bytes):
        qs = raw_qs.decode("utf-8", errors="ignore")
    else:
        qs = str(raw_qs)
    params = parse_qs(qs)
    values = params.get("department_id")
    if not values:
        return None
    candidate = values[0].strip()
    return candidate or None


class WorkspaceNotificationConsumer(AsyncWebsocketConsumer):
    """Authenticated, workspace-scoped WebSocket channel rejecting unauthorized clients."""

    async def connect(self):
        user = self.scope.get("user")
        session = self.scope.get("session")
        workspace_slug = self.scope["url_route"]["kwargs"]["workspace_slug"]
        requested_dept_id = _extract_department_id(self.scope)

        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        allowed, session_hash, authorized_dept_id = await _is_authorized_for_workspace(
            user, session, workspace_slug, requested_dept_id
        )
        if not allowed or session_hash is None:
            await self.close(code=4403)
            return

        self.workspace_slug = workspace_slug
        self.requested_department_id = requested_dept_id
        self.group_name = f"workspace_{workspace_slug}"
        self.user_group_name = f"user_{user.id}"
        self.user_workspace_group_name = f"user_{user.id}_ws_{workspace_slug}"
        self.session_group_name = f"session_{session_hash[:24]}"
        self.department_group_name = (
            f"department_{authorized_dept_id}" if authorized_dept_id else None
        )

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.channel_layer.group_add(self.user_group_name, self.channel_name)
        await self.channel_layer.group_add(
            self.user_workspace_group_name, self.channel_name
        )
        await self.channel_layer.group_add(self.session_group_name, self.channel_name)
        if self.department_group_name:
            await self.channel_layer.group_add(
                self.department_group_name, self.channel_name
            )

        await self.accept()
        await self.send(
            text_data=json.dumps(
                {
                    "event_type": "workspace.ws.connected",
                    "schema_version": 1,
                    "workspace_slug": workspace_slug,
                }
            )
        )

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        if hasattr(self, "user_group_name"):
            await self.channel_layer.group_discard(
                self.user_group_name, self.channel_name
            )
        if hasattr(self, "user_workspace_group_name"):
            await self.channel_layer.group_discard(
                self.user_workspace_group_name, self.channel_name
            )
        if hasattr(self, "session_group_name"):
            await self.channel_layer.group_discard(
                self.session_group_name, self.channel_name
            )
        if getattr(self, "department_group_name", None):
            await self.channel_layer.group_discard(
                self.department_group_name, self.channel_name
            )

    async def receive(self, text_data=None, bytes_data=None):
        await self.send(
            text_data=json.dumps(
                {
                    "event_type": "workspace.ws.pong",
                    "schema_version": 1,
                    "workspace_slug": self.workspace_slug,
                }
            )
        )

    async def workspace_event(self, event):
        """Re-verify live DB authorization and strict envelope contract before sending."""
        user = self.scope.get("user")
        session = self.scope.get("session")
        allowed, _, _ = await _is_authorized_for_workspace(
            user,
            session,
            self.workspace_slug,
            getattr(self, "requested_department_id", None),
        )
        if not allowed:
            await self.close(code=4403)
            return

        raw_payload = (
            event.get("payload")
            if "payload" in event
            else {k: v for k, v in event.items() if k != "type"}
        )
        try:
            validated = await validate_realtime_envelope_async(raw_payload)
        except RealtimePayloadError as exc:
            logger.warning("ws_event_rejected reason=%s", exc.reason_code)
            return

        event_dept_id = validated.get("department_id")
        if event_dept_id is not None:
            dept_allowed, _, _ = await _is_authorized_for_workspace(
                user, session, self.workspace_slug, event_dept_id
            )
            if not dept_allowed:
                logger.warning(
                    "ws_event_department_denied workspace=%s correlation_id=%s",
                    self.workspace_slug,
                    validated.get("correlation_id"),
                )
                return

        await self.send(text_data=json.dumps(validated))

    async def force_disconnect(self, event):
        """Terminate socket immediately when the underlying user session is revoked."""
        code = int(event.get("code", 4401))
        await self.close(code=code)
