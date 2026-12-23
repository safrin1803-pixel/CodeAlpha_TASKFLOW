"""ActivityLog and Notification models."""
from django.conf import settings
from django.db import models


class ActivityLog(models.Model):
    workspace = models.ForeignKey(
        "workspaces.Workspace",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities",
    )
    project = models.ForeignKey(
        "workspaces.Project",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities",
    )
    task = models.ForeignKey(
        "tasks.Task",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="performed_activities",
    )
    action = models.CharField(max_length=64, db_index=True)
    entity_type = models.CharField(max_length=40, default="task")
    entity_id = models.PositiveIntegerField(null=True, blank=True)
    description = models.TextField(max_length=600)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "tf_activity_logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "-created_at"]),
            models.Index(fields=["workspace", "-created_at"]),
            models.Index(fields=["task", "-created_at"]),
        ]

    def __str__(self):
        return f"[{self.action}] {self.description[:60]}"


class Notification(models.Model):
    class Type(models.TextChoices):
        INVITATION = "invitation", "Project Invitation"
        TASK_ASSIGNED = "task_assigned", "Task Assigned"
        MENTION = "mention", "Mentioned in Comment"
        COMMENT = "comment", "New Comment"
        DEADLINE_REMINDER = "deadline_reminder", "Deadline Reminder"
        STATUS_CHANGE = "status_change", "Status Change"
        TASK_COMPLETED = "task_completed", "Task Completed"
        PROJECT_UPDATE = "project_update", "Project Update"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
    )
    workspace = models.ForeignKey(
        "workspaces.Workspace",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    project = models.ForeignKey(
        "workspaces.Project",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    task = models.ForeignKey(
        "tasks.Task",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    notification_type = models.CharField(max_length=24, choices=Type.choices, db_index=True)
    title = models.CharField(max_length=180)
    message = models.TextField(max_length=600)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    action_url = models.CharField(max_length=300, blank=True, default="/notifications/")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "tf_notifications"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
            models.Index(fields=["recipient", "-created_at"]),
        ]

    def __str__(self):
        return f"Notify {self.recipient}: {self.title}"
