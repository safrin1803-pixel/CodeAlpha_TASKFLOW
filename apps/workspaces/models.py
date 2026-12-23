"""Workspace, Project, Membership, and Invitation models."""
import secrets
from datetime import timedelta
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class RoleChoices(models.TextChoices):
    OWNER = "owner", "Workspace Owner"
    ADMIN = "admin", "Project Administrator"
    MANAGER = "manager", "Project Manager"
    MEMBER = "member", "Team Member"


ROLE_RANK = {
    RoleChoices.MEMBER: 1,
    RoleChoices.MANAGER: 2,
    RoleChoices.ADMIN: 3,
    RoleChoices.OWNER: 4,
}


class Workspace(models.Model):
    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True)
    description = models.TextField(blank=True, default="")
    color = models.CharField(max_length=7, default="#4F46E5")
    icon = models.CharField(max_length=16, default="TF")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_workspaces",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_workspaces"
        ordering = ["-updated_at", "name"]
        indexes = [
            models.Index(fields=["owner", "is_active"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "workspace"
            candidate = base
            counter = 1
            while Workspace.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                counter += 1
                candidate = f"{base}-{counter}"
            self.slug = candidate
        if not self.icon and self.name:
            self.icon = self.name[:2].upper()
        super().save(*args, **kwargs)


class WorkspaceMember(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workspace_memberships",
    )
    role = models.CharField(max_length=16, choices=RoleChoices.choices, default=RoleChoices.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tf_workspace_members"
        ordering = ["joined_at"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "user"], name="uniq_workspace_user"),
        ]
        indexes = [
            models.Index(fields=["workspace", "role"]),
            models.Index(fields=["user"]),
        ]

    def __str__(self):
        return f"{self.user} in {self.workspace} ({self.role})"


class Project(models.Model):
    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        PLANNING = "planning", "Planning"
        ACTIVE = "active", "Active"
        ON_HOLD = "on_hold", "On Hold"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    class TemplateType(models.TextChoices):
        BLANK = "blank", "Blank Project"
        SOFTWARE = "software", "Software Development"
        MARKETING = "marketing", "Marketing Campaign"
        COLLEGE = "college", "College Project"
        EVENT = "event", "Event Planning"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="projects")
    name = models.CharField(max_length=160)
    key = models.CharField(max_length=10, default="TF")
    description = models.TextField(blank=True, default="")
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    template_type = models.CharField(max_length=20, choices=TemplateType.choices, default=TemplateType.BLANK)
    is_private = models.BooleanField(default=True)
    color = models.CharField(max_length=7, default="#6366F1")
    start_date = models.DateField(null=True, blank=True)
    deadline = models.DateField(null=True, blank=True, db_index=True)
    task_counter = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_projects",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_projects"
        ordering = ["-updated_at", "name"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "key"], name="uniq_project_key_per_workspace"),
        ]
        indexes = [
            models.Index(fields=["workspace", "status"]),
            models.Index(fields=["deadline"]),
            models.Index(fields=["is_private"]),
        ]

    def __str__(self):
        return f"[{self.key}] {self.name}"

    def save(self, *args, **kwargs):
        if self.key:
            self.key = "".join(ch for ch in self.key.upper() if ch.isalnum())[:10] or "TF"
        else:
            letters = "".join(ch for ch in self.name.upper() if ch.isalpha())
            self.key = (letters[:3] or "PRJ")[:10]
        super().save(*args, **kwargs)


class ProjectMember(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_memberships",
    )
    role = models.CharField(max_length=16, choices=RoleChoices.choices, default=RoleChoices.MEMBER)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="added_project_members",
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tf_project_members"
        ordering = ["joined_at"]
        constraints = [
            models.UniqueConstraint(fields=["project", "user"], name="uniq_project_user"),
        ]
        indexes = [
            models.Index(fields=["project", "role"]),
            models.Index(fields=["user"]),
        ]

    def __str__(self):
        return f"{self.user} -> {self.project.key} ({self.role})"


def default_invitation_expiry():
    return timezone.now() + timedelta(days=7)


def generate_invite_token():
    return secrets.token_urlsafe(32)


class ProjectInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="invitations")
    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="invitations",
    )
    inviter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_invitations",
    )
    email = models.EmailField(db_index=True)
    invited_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_invitations",
    )
    role = models.CharField(max_length=16, choices=RoleChoices.choices, default=RoleChoices.MEMBER)
    token = models.CharField(max_length=80, unique=True, default=generate_invite_token)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    message = models.TextField(blank=True, default="")
    expires_at = models.DateTimeField(default=default_invitation_expiry)
    responded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tf_project_invitations"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["email", "status"]),
            models.Index(fields=["project", "status"]),
            models.Index(fields=["token"]),
        ]

    def __str__(self):
        return f"Invite {self.email} to {self.project.key} ({self.status})"

    @property
    def is_expired(self):
        return self.status == self.Status.PENDING and timezone.now() > self.expires_at
