"""Serializers for Boards, Columns, Labels, Tasks, Subtasks, Comments, Replies, Attachments."""
from rest_framework import serializers
from apps.accounts.serializers import UserBriefSerializer
from apps.tasks.models import (
    Board,
    BoardColumn,
    TaskLabel,
    Task,
    TaskAssignment,
    Subtask,
    TaskComment,
    CommentReply,
    TaskAttachment,
)
from apps.tasks.smart_priority import suggest_task_priority


class TaskLabelSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskLabel
        fields = ["id", "project", "name", "color", "created_at"]
        read_only_fields = ["id", "project", "created_at"]


class BoardColumnSerializer(serializers.ModelSerializer):
    task_count = serializers.SerializerMethodField()

    class Meta:
        model = BoardColumn
        fields = ["id", "board", "name", "slug", "status_key", "position", "color", "wip_limit", "task_count"]
        read_only_fields = ["id", "board"]

    def get_task_count(self, obj):
        return obj.tasks.filter(is_archived=False).count()


class BoardSerializer(serializers.ModelSerializer):
    columns = BoardColumnSerializer(many=True, read_only=True)

    class Meta:
        model = Board
        fields = ["id", "project", "name", "description", "is_default", "columns", "created_at", "updated_at"]
        read_only_fields = ["id", "project", "created_at", "updated_at"]


class SubtaskSerializer(serializers.ModelSerializer):
    assignee_detail = UserBriefSerializer(source="assignee", read_only=True)

    class Meta:
        model = Subtask
        fields = [
            "id", "task", "title", "is_completed", "assignee", "assignee_detail",
            "position", "due_date", "completed_at", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "task", "completed_at", "created_at", "updated_at"]


class TaskAttachmentSerializer(serializers.ModelSerializer):
    uploaded_by = UserBriefSerializer(read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = TaskAttachment
        fields = [
            "id", "task", "comment", "uploaded_by", "file_url",
            "original_filename", "file_size", "content_type", "created_at",
        ]
        read_only_fields = ["id", "task", "uploaded_by", "file_url", "original_filename", "file_size", "content_type", "created_at"]

    def get_file_url(self, obj):
        if obj.file:
            request = self.context.get("request")
            return request.build_absolute_uri(obj.file.url) if request else obj.file.url
        return None


class CommentReplySerializer(serializers.ModelSerializer):
    author = UserBriefSerializer(read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = CommentReply
        fields = [
            "id", "comment", "author", "content", "is_edited",
            "edited_at", "can_edit", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "comment", "author", "is_edited", "edited_at", "created_at", "updated_at"]

    def get_can_edit(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.author_id == request.user.id or request.user.is_superuser


class TaskCommentSerializer(serializers.ModelSerializer):
    author = UserBriefSerializer(read_only=True)
    replies = CommentReplySerializer(many=True, read_only=True)
    attachments = TaskAttachmentSerializer(many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = TaskComment
        fields = [
            "id", "task", "author", "content", "is_edited", "edited_at",
            "replies", "attachments", "can_edit", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "task", "author", "is_edited", "edited_at", "created_at", "updated_at"]

    def get_can_edit(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.author_id == request.user.id or request.user.is_superuser


class TaskSummarySerializer(serializers.ModelSerializer):
    assignee_detail = UserBriefSerializer(source="assignee", read_only=True)
    reporter_detail = UserBriefSerializer(source="reporter", read_only=True)
    labels_detail = TaskLabelSerializer(source="labels", many=True, read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    project_key = serializers.CharField(source="project.key", read_only=True)
    project_color = serializers.CharField(source="project.color", read_only=True)
    column_name = serializers.CharField(source="column.name", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    subtask_total = serializers.SerializerMethodField()
    subtask_done = serializers.SerializerMethodField()
    comment_count = serializers.SerializerMethodField()
    attachment_count = serializers.SerializerMethodField()
    smart_priority = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id", "project", "project_name", "project_key", "project_color",
            "board", "column", "column_name", "task_code", "title", "description",
            "assignee", "assignee_detail", "reporter", "reporter_detail",
            "priority", "status", "position", "due_date",
            "estimated_hours", "actual_hours", "completion_percentage",
            "labels", "labels_detail", "is_archived", "is_overdue",
            "subtask_total", "subtask_done", "comment_count", "attachment_count",
            "smart_priority", "completed_at", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "task_code", "reporter", "completed_at", "created_at", "updated_at"]

    def get_subtask_total(self, obj):
        return obj.subtasks.count()

    def get_subtask_done(self, obj):
        return obj.subtasks.filter(is_completed=True).count()

    def get_comment_count(self, obj):
        return obj.comments.count()

    def get_attachment_count(self, obj):
        return obj.attachments.count()

    def get_smart_priority(self, obj):
        return suggest_task_priority(obj)


class TaskDetailSerializer(TaskSummarySerializer):
    subtasks = SubtaskSerializer(many=True, read_only=True)
    comments = TaskCommentSerializer(many=True, read_only=True)
    attachments = TaskAttachmentSerializer(many=True, read_only=True)
    assigned_members = serializers.SerializerMethodField()

    class Meta(TaskSummarySerializer.Meta):
        fields = TaskSummarySerializer.Meta.fields + [
            "subtasks", "comments", "attachments", "assigned_members",
        ]

    def get_assigned_members(self, obj):
        users = [a.user for a in obj.assignments.select_related("user", "user__profile")]
        return UserBriefSerializer(users, many=True, context=self.context).data
