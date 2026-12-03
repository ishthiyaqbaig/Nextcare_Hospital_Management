from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Role, User, UserRole, Workspace, WorkspaceGrant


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


admin.site.register(Role)
admin.site.register(Workspace)
admin.site.register(UserRole)
admin.site.register(WorkspaceGrant)
