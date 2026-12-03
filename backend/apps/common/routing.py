from django.urls import path

from .consumers import HealthConsumer, WorkspaceNotificationConsumer

websocket_urlpatterns = [
    path("ws/v1/health/", HealthConsumer.as_asgi()),
    path("ws/v1/workspace/<slug:workspace_slug>/", WorkspaceNotificationConsumer.as_asgi()),
]
