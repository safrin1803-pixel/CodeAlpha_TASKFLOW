from django.contrib import admin
from apps.tasks.models import (
    Board, BoardColumn, TaskLabel, Task, TaskAssignment,
    Subtask, TaskComment, CommentReply, TaskAttachment,
)


class BoardColumnInline(admin.TabularInline):
    model = BoardColumn
    extra = 0


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    list_display = ("name", "project", "is_default", "created_at")
    list_filter = ("is_default", "project")
    inlines = [BoardColumnInline]


@admin.register(TaskLabel)
class TaskLabelAdmin(admin.ModelAdmin):
    list_display = ("name", "project", "color")
    list_filter = ("project",)


class SubtaskInline(admin.TabularInline):
    model = Subtask
    extra = 0


class TaskCommentInline(admin.TabularInline):
    model = TaskComment
    extra = 0


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("task_code", "title", "project", "status", "priority", "assignee", "due_date", "completion_percentage")
    list_filter = ("status", "priority", "project", "is_archived")
    search_fields = ("task_code", "title", "description")
    inlines = [SubtaskInline, TaskCommentInline]


@admin.register(TaskAssignment)
class TaskAssignmentAdmin(admin.ModelAdmin):
    list_display = ("task", "user", "assigned_by", "assigned_at")
    search_fields = ("task__task_code", "user__username")


@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display = ("task", "author", "is_edited", "created_at")
    list_filter = ("is_edited",)
    search_fields = ("content", "task__task_code", "author__username")


@admin.register(CommentReply)
class CommentReplyAdmin(admin.ModelAdmin):
    list_display = ("comment", "author", "is_edited", "created_at")


@admin.register(TaskAttachment)
class TaskAttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "task", "uploaded_by", "file_size", "created_at")
