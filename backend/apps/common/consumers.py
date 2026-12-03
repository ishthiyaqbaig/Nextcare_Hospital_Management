import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

from apps.iam.authentication import hash_session_token
from apps.iam.models import AccountState, UserSession
from apps.iam.services import active_grants_for_user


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
def _is_authorized_for_workspace(user, session, workspace_slug: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    if not user.is_active or user.account_state != AccountState.ACTIVE:
        return False
    raw_token = session.get("nc_session_token") if session else None
    if not raw_token:
        return False
    now = timezone.now()
    valid_session = UserSession.objects.filter(
        user=user,
        session_hash=hash_session_token(raw_token),
        revoked_at__isnull=True,
        expires_at__gt=now,
    ).exists()
    if not valid_session:
        return False
    return active_grants_for_user(user).filter(workspace__slug=workspace_slug).exists()


class WorkspaceNotificationConsumer(AsyncWebsocketConsumer):
    """Authenticated, workspace-scoped WebSocket channel rejecting unauthorized clients."""

    async def connect(self):
        user = self.scope.get("user")
        session = self.scope.get("session")
        workspace_slug = self.scope["url_route"]["kwargs"]["workspace_slug"]

        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        allowed = await _is_authorized_for_workspace(user, session, workspace_slug)
        if not allowed:
            await self.close(code=4403)
            return

        self.workspace_slug = workspace_slug
        self.group_name = f"workspace_{workspace_slug}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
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
