"""Django Channels WebSocket consumers for real-time collaboration & presence."""
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone
from apps.workspaces.models import Project
from apps.workspaces.permissions import can_view_project

# In-process presence registry (single-process dev/demo; swap to Redis set in multi-worker prod)
PROJECT_PRESENCE = {}  # {project_id: {user_id: {id, username, display_name, initials, avatar_color, connections}}}


class ProjectConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        self.project_id = int(self.scope["url_route"]["kwargs"]["project_id"])
        self.group_name = f"project_{self.project_id}"

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4401)
            return

        allowed = await self._check_access(self.user, self.project_id)
        if not allowed:
            await self.close(code=4403)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # Register presence
        user_info = await self._get_user_info(self.user)
        room = PROJECT_PRESENCE.setdefault(self.project_id, {})
        entry = room.get(self.user.id)
        if entry:
            entry["connections"] += 1
        else:
            room[self.user.id] = {**user_info, "connections": 1}

        await self.send_json({
            "event": "connection.ready",
            "payload": {
                "project_id": self.project_id,
                "online_members": self._public_presence(self.project_id),
                "connected_at": timezone.now().isoformat(),
            },
        })
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "taskflow_event",
                "event": "presence.update",
                "payload": {"online_members": self._public_presence(self.project_id)},
            },
        )

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        if hasattr(self, "project_id") and hasattr(self, "user") and self.user and self.user.is_authenticated:
            room = PROJECT_PRESENCE.get(self.project_id, {})
            entry = room.get(self.user.id)
            if entry:
                entry["connections"] -= 1
                if entry["connections"] <= 0:
                    room.pop(self.user.id, None)
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "taskflow_event",
                    "event": "presence.update",
                    "payload": {"online_members": self._public_presence(self.project_id)},
                },
            )

    async def receive_json(self, content, **kwargs):
        msg_type = content.get("type")
        if msg_type == "ping":
            await self.send_json({"event": "pong", "payload": {"ts": timezone.now().isoformat()}})
        elif msg_type == "typing":
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "taskflow_event",
                    "event": "user.typing",
                    "payload": {
                        "user_id": self.user.id,
                        "display_name": self.user.display_name,
                        "task_id": content.get("task_id"),
                    },
                },
            )

    async def taskflow_event(self, event):
        await self.send_json({
            "event": event["event"],
            "payload": event["payload"],
        })

    def _public_presence(self, project_id):
        room = PROJECT_PRESENCE.get(project_id, {})
        return [
            {k: v for k, v in info.items() if k != "connections"}
            for info in room.values()
        ]

    @database_sync_to_async
    def _check_access(self, user, project_id):
        project = Project.objects.filter(pk=project_id).first()
        if not project:
            return False
        return can_view_project(user, project)

    @database_sync_to_async
    def _get_user_info(self, user):
        color = user.profile.avatar_color if hasattr(user, "profile") else "#4F46E5"
        return {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "initials": user.initials,
            "avatar_color": color,
        }


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4401)
            return
        self.group_name = f"notifications_{self.user.id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({
            "event": "connection.ready",
            "payload": {"user_id": self.user.id, "connected_at": timezone.now().isoformat()},
        })

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"event": "pong", "payload": {"ts": timezone.now().isoformat()}})

    async def taskflow_event(self, event):
        await self.send_json({
            "event": event["event"],
            "payload": event["payload"],
        })
