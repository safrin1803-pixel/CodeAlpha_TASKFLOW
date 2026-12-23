"""Board, Column, Task, Assignment, Label, Comment, Reply, Attachment, and Subtask models."""
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone
from apps.core.validators import validate_attachment_file


DEFAULT_COLUMNS = [
    ("Backlog", "backlog", "#64748B", 0),
    ("To Do", "todo", "#3B82F6", 1),
    ("In Progress", "in_progress", "#F59E0B", 2),
    ("In Review", "in_review", "#8B5CF6", 3),
    ("Completed", "completed", "#10B981", 4),
]


class Board(models.Model):
    project = models.ForeignKey(
        "workspaces.Project",
        on_delete=models.CASCADE,
        related_name="boards",
    )
    name = models.CharField(max_length=140, default="Main Kanban Board")
    description = models.TextField(blank=True, default="")
    is_default = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_boards"
        ordering = ["-is_default", "created_at"]
        indexes = [
            models.Index(fields=["project", "is_default"]),
        ]

    def __str__(self):
        return f"{self.project.key} - {self.name}"


class BoardColumn(models.Model):
    class StatusKey(models.TextChoices):
        BACKLOG = "backlog", "Backlog"
        TODO = "todo", "To Do"
        IN_PROGRESS = "in_progress", "In Progress"
        IN_REVIEW = "in_review", "In Review"
        COMPLETED = "completed", "Completed"

    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name="columns")
    name = models.CharField(max_length=64)
    slug = models.SlugField(max_length=64)
    status_key = models.CharField(max_length=20, choices=StatusKey.choices, default=StatusKey.BACKLOG)
    position = models.PositiveIntegerField(default=0)
    color = models.CharField(max_length=7, default="#64748B")
    wip_limit = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_board_columns"
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["board", "slug"], name="uniq_board_column_slug"),
        ]
        indexes = [
            models.Index(fields=["board", "position"]),
        ]

    def __str__(self):
        return f"{self.board.project.key}: {self.name}"


class TaskLabel(models.Model):
    project = models.ForeignKey(
        "workspaces.Project",
        on_delete=models.CASCADE,
        related_name="labels",
    )
    name = models.CharField(max_length=40)
    color = models.CharField(max_length=7, default="#4F46E5")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tf_task_labels"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["project", "name"], name="uniq_label_per_project"),
        ]

    def __str__(self):
        return f"{self.project.key}:{self.name}"


class Task(models.Model):
    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        BACKLOG = "backlog", "Backlog"
        TODO = "todo", "To Do"
        IN_PROGRESS = "in_progress", "In Progress"
        IN_REVIEW = "in_review", "In Review"
        COMPLETED = "completed", "Completed"

    project = models.ForeignKey(
        "workspaces.Project",
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name="tasks")
    column = models.ForeignKey(BoardColumn, on_delete=models.CASCADE, related_name="tasks")
    task_code = models.CharField(max_length=24, unique=True, db_index=True)
    title = models.CharField(max_length=240)
    description = models.TextField(blank=True, default="")
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="primary_tasks",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_tasks",
    )
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.MEDIUM, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.BACKLOG, db_index=True)
    position = models.PositiveIntegerField(default=0)
    due_date = models.DateField(null=True, blank=True, db_index=True)
    estimated_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    actual_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    completion_percentage = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    labels = models.ManyToManyField(TaskLabel, blank=True, related_name="tasks")
    is_archived = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_tasks"
        ordering = ["position", "-updated_at"]
        indexes = [
            models.Index(fields=["project", "status"]),
            models.Index(fields=["column", "position"]),
            models.Index(fields=["assignee", "status"]),
            models.Index(fields=["due_date", "status"]),
            models.Index(fields=["updated_at"]),
        ]

    def __str__(self):
        return f"{self.task_code}: {self.title}"

    @property
    def is_overdue(self):
        if not self.due_date or self.status == self.Status.COMPLETED:
            return False
        from datetime import date
        from django.utils.dateparse import parse_date
        due = parse_date(self.due_date) if isinstance(self.due_date, str) else self.due_date
        if not isinstance(due, date):
            return False
        return due < timezone.localdate()

    def recalculate_completion_from_subtasks(self, save=True):
        total = self.subtasks.count()
        if total > 0:
            done = self.subtasks.filter(is_completed=True).count()
            self.completion_percentage = round((done / total) * 100)
            if save:
                self.save(update_fields=["completion_percentage", "updated_at"])


class TaskAssignment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="assignments")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="task_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delegated_assignments",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tf_task_assignments"
        constraints = [
            models.UniqueConstraint(fields=["task", "user"], name="uniq_task_user_assignment"),
        ]
        indexes = [
            models.Index(fields=["user"]),
            models.Index(fields=["task"]),
        ]

    def __str__(self):
        return f"{self.task.task_code} -> {self.user}"


class Subtask(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="subtasks")
    title = models.CharField(max_length=220)
    is_completed = models.BooleanField(default=False)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_subtasks",
    )
    position = models.PositiveIntegerField(default=0)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_subtasks"
        ordering = ["position", "id"]
        indexes = [
            models.Index(fields=["task", "is_completed"]),
        ]

    def __str__(self):
        return f"{self.task.task_code} subtask: {self.title}"


class TaskComment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="task_comments",
    )
    content = models.TextField(max_length=5000)
    is_edited = models.BooleanField(default=False)
    edited_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_task_comments"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["task", "created_at"]),
            models.Index(fields=["author"]),
        ]

    def __str__(self):
        return f"Comment by {self.author} on {self.task.task_code}"


class CommentReply(models.Model):
    comment = models.ForeignKey(TaskComment, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comment_replies",
    )
    content = models.TextField(max_length=3000)
    is_edited = models.BooleanField(default=False)
    edited_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_comment_replies"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["comment", "created_at"]),
        ]

    def __str__(self):
        return f"Reply by {self.author} on comment #{self.comment_id}"


class TaskAttachment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="attachments")
    comment = models.ForeignKey(
        TaskComment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attachments",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_attachments",
    )
    file = models.FileField(
        upload_to="task_attachments/%Y/%m/",
        validators=[validate_attachment_file],
    )
    original_filename = models.CharField(max_length=255)
    file_size = models.PositiveIntegerField(default=0)
    content_type = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tf_task_attachments"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["task"]),
        ]

    def __str__(self):
        return f"{self.original_filename} ({self.task.task_code})"
