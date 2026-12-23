from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from apps.accounts.models import User, UserProfile


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [UserProfileInline]
    list_display = ("username", "email", "display_name", "job_title", "department", "is_staff", "is_active", "last_seen_at")
    list_filter = ("is_staff", "is_superuser", "is_active", "department")
    search_fields = ("username", "email", "first_name", "last_name", "job_title")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("TASKFLOW Profile", {"fields": ("job_title", "department", "bio", "phone", "location", "last_seen_at")}),
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "theme_preference", "timezone", "email_notifications", "push_notifications", "updated_at")
    list_filter = ("theme_preference", "email_notifications")
    search_fields = ("user__username", "user__email")
