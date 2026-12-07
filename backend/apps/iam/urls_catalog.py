from django.urls import path

from .views import PermissionListView, RoleListView

urlpatterns = [
    path("roles/", RoleListView.as_view(), name="iam-roles-list"),
    path("permissions/", PermissionListView.as_view(), name="iam-permissions-list"),
]
