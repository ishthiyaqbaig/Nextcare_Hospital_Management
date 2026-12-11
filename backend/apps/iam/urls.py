from django.urls import path

from .views import (
    LoginView,
    UnifiedLoginView,
    LogoutView,
    MeView,
    PublicPortalCatalogView,
    WorkspaceListView,
    WorkspaceSelectView,
)

urlpatterns = [
    path("portals/", PublicPortalCatalogView.as_view(), name="auth-portals"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("unified-login/", UnifiedLoginView.as_view(), name="auth-unified-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("workspaces/", WorkspaceListView.as_view(), name="auth-workspaces"),
    path("workspaces/select/", WorkspaceSelectView.as_view(), name="auth-workspaces-select"),
]
