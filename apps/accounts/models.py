"""User and UserProfile models for TASKFLOW."""
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.core.validators import validate_avatar_file


class User(AbstractUser):
    email = models.EmailField(unique=True, db_index=True)
    job_title = models.CharField(max_length=120, blank=True, default="")
    department = models.CharField(max_length=120, blank=True, default="")
    bio = models.TextField(max_length=1000, blank=True, default="")
    phone = models.CharField(max_length=32, blank=True, default="")
    location = models.CharField(max_length=120, blank=True, default="")
    last_seen_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    REQUIRED_FIELDS = ["email"]

    class Meta:
        db_table = "tf_users"
        ordering = ["username"]
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["is_active", "last_seen_at"]),
        ]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def display_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full or self.username

    @property
    def initials(self):
        parts = self.display_name.split()
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[-1][0]}".upper()
        return self.display_name[:2].upper()


class UserProfile(models.Model):
    THEME_CHOICES = [
        ("light", "Light"),
        ("dark", "Dark"),
        ("system", "System"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    avatar = models.ImageField(
        upload_to="avatars/%Y/%m/",
        null=True,
        blank=True,
        validators=[validate_avatar_file],
    )
    avatar_color = models.CharField(max_length=7, default="#4F46E5")
    theme_preference = models.CharField(max_length=10, choices=THEME_CHOICES, default="light")
    timezone = models.CharField(max_length=64, default="UTC")
    email_notifications = models.BooleanField(default=True)
    push_notifications = models.BooleanField(default=True)
    weekly_digest = models.BooleanField(default=True)
    default_workspace = models.ForeignKey(
        "workspaces.Workspace",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="default_for_profiles",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tf_user_profiles"

    def __str__(self):
        return f"Profile({self.user.username})"


PALETTE = [
    "#4F46E5", "#7C3AED", "#2563EB", "#0891B2",
    "#059669", "#D97706", "#DC2626", "#DB2777",
]


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        color = PALETTE[instance.id % len(PALETTE)] if instance.id else "#4F46E5"
        UserProfile.objects.get_or_create(user=instance, defaults={"avatar_color": color})
