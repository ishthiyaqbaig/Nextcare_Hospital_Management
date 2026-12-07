from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Role, User, UserRole, Workspace, WorkspaceGrant
from .services import (
    admin_delete_workspace_grant,
    admin_save_user_state,
    admin_save_workspace_grant,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "first_name", "identity_type", "account_state", "is_active")
    list_filter = ("identity_type", "account_state", "is_active")
    ordering = ("username",)
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Identity", {"fields": ("first_name", "last_name", "email", "phone", "identity_type", "account_state")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "mfa_enabled", "groups", "user_permissions")}),
    )

    def save_model(self, request, obj, form, change):
        previous_state = None
        previous_is_active = None
        if change and obj.pk:
            prev = User.objects.filter(pk=obj.pk).values_list("account_state", "is_active").first()
            if prev is not None:
                previous_state, previous_is_active = prev
        admin_save_user_state(
            actor_user=getattr(request, "user", None),
            target_user=obj,
            previous_state=previous_state,
            previous_is_active=previous_is_active,
            change=change,
            request=request,
        )


@admin.register(WorkspaceGrant)
class WorkspaceGrantAdmin(admin.ModelAdmin):
    list_display = ("user_role", "workspace", "valid_from", "valid_until", "revoked_at")
    list_filter = ("workspace", "revoked_at")

    def save_model(self, request, obj, form, change):
        admin_save_workspace_grant(
            actor_user=getattr(request, "user", None),
            grant=obj,
            change=change,
            request=request,
        )

    def delete_model(self, request, obj):
        admin_delete_workspace_grant(
            actor_user=getattr(request, "user", None),
            grant=obj,
            request=request,
        )


admin.site.register(Role)
admin.site.register(Workspace)
admin.site.register(UserRole)
