"""Serializers for ActivityLog and Notification."""
from rest_framework import serializers
from apps.accounts.serializers import UserBriefSerializer
from apps.collaboration.models import ActivityLog, Notification


class ActivityLogSerializer(serializers.ModelSerializer):
    actor = UserBriefSerializer(read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    project_key = serializers.CharField(source="project.key", read_only=True)
    workspace_name = serializers.CharField(source="workspace.name", read_only=True)
    task_code = serializers.CharField(source="task.task_code", read_only=True)

    class Meta:
        model = ActivityLog
        fields = [
            "id", "workspace", "workspace_name", "project", "project_name", "project_key",
            "task", "task_code", "actor", "action", "entity_type", "entity_id",
            "description", "metadata", "created_at",
        ]


class NotificationSerializer(serializers.ModelSerializer):
    actor = UserBriefSerializer(read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    task_code = serializers.CharField(source="task.task_code", read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id", "notification_type", "title", "message", "is_read", "read_at",
            "action_url", "actor", "project", "project_name", "task", "task_code",
            "metadata", "created_at",
        ]
