from django.contrib import admin
from apps.workspaces.models import Workspace, WorkspaceMember, Project, ProjectMember, ProjectInvitation


class WorkspaceMemberInline(admin.TabularInline):
    model = WorkspaceMember
    extra = 0


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "owner", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "owner__username")
    inlines = [WorkspaceMemberInline]


@admin.register(WorkspaceMember)
class WorkspaceMemberAdmin(admin.ModelAdmin):
    list_display = ("workspace", "user", "role", "joined_at")
    list_filter = ("role", "workspace")
    search_fields = ("user__username", "workspace__name")


class ProjectMemberInline(admin.TabularInline):
    model = ProjectMember
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("key", "name", "workspace", "status", "priority", "is_private", "deadline", "created_by")
    list_filter = ("status", "priority", "is_private", "template_type", "workspace")
    search_fields = ("key", "name", "description")
    inlines = [ProjectMemberInline]


@admin.register(ProjectMember)
class ProjectMemberAdmin(admin.ModelAdmin):
    list_display = ("project", "user", "role", "added_by", "joined_at")
    list_filter = ("role", "project")
    search_fields = ("project__name", "user__username", "user__email")


@admin.register(ProjectInvitation)
class ProjectInvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "project", "role", "status", "inviter", "expires_at", "created_at")
    list_filter = ("status", "role")
    search_fields = ("email", "project__name")
