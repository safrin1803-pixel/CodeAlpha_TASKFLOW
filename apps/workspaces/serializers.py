"""Serializers for Workspaces, Projects, Memberships, and Invitations."""
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers
from apps.accounts.serializers import UserBriefSerializer
from apps.workspaces.models import (
    Workspace,
    WorkspaceMember,
    Project,
    ProjectMember,
    ProjectInvitation,
    RoleChoices,
)
from apps.workspaces.permissions import get_workspace_role, get_project_role

User = get_user_model()


class WorkspaceMemberSerializer(serializers.ModelSerializer):
    user = UserBriefSerializer(read_only=True)

    class Meta:
        model = WorkspaceMember
        fields = ["id", "user", "role", "joined_at"]


class WorkspaceSerializer(serializers.ModelSerializer):
    owner = UserBriefSerializer(read_only=True)
    member_count = serializers.SerializerMethodField()
    project_count = serializers.SerializerMethodField()
    my_role = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = [
            "id", "name", "slug", "description", "color", "icon",
            "owner", "is_active", "member_count", "project_count",
            "my_role", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "owner", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.memberships.count()

    def get_project_count(self, obj):
        return obj.projects.exclude(status=Project.Status.ARCHIVED).count()

    def get_my_role(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return get_workspace_role(request.user, obj)
        return None


class ProjectMemberSerializer(serializers.ModelSerializer):
    user = UserBriefSerializer(read_only=True)
    added_by = UserBriefSerializer(read_only=True)

    class Meta:
        model = ProjectMember
        fields = ["id", "user", "role", "added_by", "joined_at"]


class ProjectSerializer(serializers.ModelSerializer):
    workspace_name = serializers.CharField(source="workspace.name", read_only=True)
    created_by = UserBriefSerializer(read_only=True)
    my_role = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    health = serializers.SerializerMethodField()
    default_board_id = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id", "workspace", "workspace_name", "name", "key", "description",
            "priority", "status", "template_type", "is_private", "color",
            "start_date", "deadline", "created_by", "my_role", "member_count",
            "health", "default_board_id", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]

    def validate_key(self, value):
        cleaned = "".join(ch for ch in (value or "").upper() if ch.isalnum())[:10]
        return cleaned or "TF"

    def get_my_role(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return get_project_role(request.user, obj)
        return None

    def get_member_count(self, obj):
        return obj.memberships.count()

    def get_default_board_id(self, obj):
        board = obj.boards.filter(is_default=True).first() or obj.boards.first()
        return board.id if board else None

    def get_health(self, obj):
        today = timezone.localdate()
        qs = obj.tasks.filter(is_archived=False)
        total = qs.count()
        completed = qs.filter(status="completed").count()
        pending = total - completed
        overdue = qs.filter(due_date__lt=today).exclude(status="completed").count()
        pct = round((completed / total) * 100) if total else 0
        deadline_status = "on_track"
        days_left = None
        if obj.deadline:
            days_left = (obj.deadline - today).days
            if obj.status == Project.Status.COMPLETED:
                deadline_status = "completed"
            elif days_left < 0:
                deadline_status = "overdue"
            elif days_left <= 5 and pct < 80:
                deadline_status = "at_risk"
            elif overdue > 0:
                deadline_status = "attention"
        elif overdue > 0:
            deadline_status = "attention"
        return {
            "total_tasks": total,
            "completed_tasks": completed,
            "pending_tasks": pending,
            "overdue_tasks": overdue,
            "completion_percentage": pct,
            "deadline_status": deadline_status,
            "days_until_deadline": days_left,
        }


class ProjectInvitationSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    project_key = serializers.CharField(source="project.key", read_only=True)
    workspace_name = serializers.CharField(source="workspace.name", read_only=True)
    inviter = UserBriefSerializer(read_only=True)
    invited_user = UserBriefSerializer(read_only=True)
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = ProjectInvitation
        fields = [
            "id", "project", "project_name", "project_key",
            "workspace", "workspace_name", "inviter", "email",
            "invited_user", "role", "status", "message",
            "is_expired", "expires_at", "responded_at", "created_at",
        ]
        read_only_fields = [
            "id", "inviter", "invited_user", "status", "expires_at",
            "responded_at", "created_at",
        ]


class InviteMemberSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=RoleChoices.choices, default=RoleChoices.MEMBER)
    message = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    add_directly_if_exists = serializers.BooleanField(default=True, required=False)
