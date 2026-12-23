"""Collaboration services: Activity logging, Notifications, @Mentions, WebSocket broadcasting."""
import logging
import re
from datetime import timedelta
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.collaboration.models import ActivityLog, Notification

logger = logging.getLogger(__name__)
User = get_user_model()

MENTION_PATTERN = re.compile(r"@([a-zA-Z0-9._-]{2,50})")


def broadcast_to_group(group_name, event_type, payload):
    """Best-effort broadcast to a Django Channels group."""
    try:
        channel_layer = get_channel_layer()
        if not channel_layer:
            return
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "taskflow_event",
                "event": event_type,
                "payload": payload,
            },
        )
    except Exception as exc:
        logger.warning("WebSocket broadcast skipped for %s: %s", group_name, exc)


def broadcast_project_event(project_id, event_type, payload):
    if project_id:
        broadcast_to_group(f"project_{project_id}", event_type, payload)


def broadcast_user_notification(user_id, notification_data):
    if user_id:
        broadcast_to_group(f"notifications_{user_id}", "notification.created", notification_data)


def serialize_activity_brief(activity):
    actor = activity.actor
    return {
        "id": activity.id,
        "action": activity.action,
        "entity_type": activity.entity_type,
        "entity_id": activity.entity_id,
        "description": activity.description,
        "project_id": activity.project_id,
        "project_name": activity.project.name if activity.project else None,
        "task_id": activity.task_id,
        "metadata": activity.metadata,
        "created_at": activity.created_at.isoformat(),
        "actor": {
            "id": actor.id,
            "username": actor.username,
            "display_name": actor.display_name,
            "initials": actor.initials,
            "avatar_color": actor.profile.avatar_color if hasattr(actor, "profile") else "#4F46E5",
        } if actor else None,
    }


def serialize_notification_brief(notification):
    actor = notification.actor
    return {
        "id": notification.id,
        "notification_type": notification.notification_type,
        "title": notification.title,
        "message": notification.message,
        "is_read": notification.is_read,
        "action_url": notification.action_url,
        "project_id": notification.project_id,
        "task_id": notification.task_id,
        "metadata": notification.metadata,
        "created_at": notification.created_at.isoformat(),
        "actor": {
            "id": actor.id,
            "username": actor.username,
            "display_name": actor.display_name,
            "initials": actor.initials,
            "avatar_color": actor.profile.avatar_color if hasattr(actor, "profile") else "#4F46E5",
        } if actor else None,
    }


def log_activity(
    *,
    action,
    description,
    actor=None,
    workspace=None,
    project=None,
    task=None,
    entity_type="task",
    entity_id=None,
    metadata=None,
):
    if project and not workspace:
        workspace = project.workspace
    entry = ActivityLog.objects.create(
        workspace=workspace,
        project=project,
        task=task,
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id or (task.id if task else (project.id if project else None)),
        description=description,
        metadata=metadata or {},
    )
    if project:
        broadcast_project_event(
            project.id,
            "activity.created",
            serialize_activity_brief(entry),
        )
    return entry


def notify_user(
    *,
    recipient,
    notification_type,
    title,
    message,
    actor=None,
    workspace=None,
    project=None,
    task=None,
    action_url="/notifications/",
    metadata=None,
    allow_self=False,
):
    if not recipient or (actor and recipient.id == actor.id and not allow_self):
        return None
    if project and not workspace:
        workspace = project.workspace
    note = Notification.objects.create(
        recipient=recipient,
        actor=actor,
        workspace=workspace,
        project=project,
        task=task,
        notification_type=notification_type,
        title=title,
        message=message,
        action_url=action_url,
        metadata=metadata or {},
    )
    broadcast_user_notification(recipient.id, serialize_notification_brief(note))
    return note


def extract_mentioned_users(text, project):
    """Find @username mentions matching members of the project/workspace."""
    if not text:
        return []
    usernames = {m.lower() for m in MENTION_PATTERN.findall(text)}
    if not usernames:
        return []
    users = User.objects.filter(username__in=usernames, is_active=True)
    # Only notify people who can actually access the project
    from apps.workspaces.permissions import can_view_project
    return [u for u in users if can_view_project(u, project)]


def generate_deadline_reminders(user, days_ahead=2):
    """Create non-duplicate upcoming/overdue deadline reminders for a user's assigned tasks."""
    from apps.tasks.models import Task
    today = timezone.localdate()
    horizon = today + timedelta(days=days_ahead)
    recent_cutoff = timezone.now() - timedelta(hours=20)

    tasks = Task.objects.select_related("project").filter(
        assignee=user,
        is_archived=False,
        due_date__isnull=False,
        due_date__lte=horizon,
    ).exclude(status=Task.Status.COMPLETED)

    created = 0
    for task in tasks:
        already_sent = Notification.objects.filter(
            recipient=user,
            task=task,
            notification_type=Notification.Type.DEADLINE_REMINDER,
            created_at__gte=recent_cutoff,
        ).exists()
        if already_sent:
            continue
        delta = (task.due_date - today).days
        if delta < 0:
            title = f"Overdue task: {task.task_code}"
            msg = f"'{task.title}' is overdue by {abs(delta)} day(s)."
        elif delta == 0:
            title = f"Due today: {task.task_code}"
            msg = f"'{task.title}' is due today."
        else:
            title = f"Upcoming deadline: {task.task_code}"
            msg = f"'{task.title}' is due in {delta} day(s) on {task.due_date.isoformat()}."
        notify_user(
            recipient=user,
            notification_type=Notification.Type.DEADLINE_REMINDER,
            title=title,
            message=msg,
            project=task.project,
            task=task,
            action_url=f"/projects/{task.project_id}/board/?task={task.id}",
            allow_self=True,
        )
        created += 1
    return created
