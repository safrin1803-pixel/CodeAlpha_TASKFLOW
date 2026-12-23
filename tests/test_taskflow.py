"""Comprehensive automated test suite for TASKFLOW covering all 17 mandatory workflows, RBAC, and WebSockets."""
import asyncio
from datetime import timedelta
from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, TransactionTestCase, Client
from django.utils import timezone

from config.asgi import application
from apps.collaboration.models import Notification
from apps.tasks.models import BoardColumn, Task, TaskComment
from apps.workspaces.models import Project, ProjectMember, RoleChoices, Workspace

User = get_user_model()


class TaskflowEndToEndTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.other_client = Client()
        self.owner = User.objects.create_user(
            username="alice", email="alice@test.local", password="StrongPassword123!",
            first_name="Alice", last_name="Owner",
        )
        self.member = User.objects.create_user(
            username="bob", email="bob@test.local", password="StrongPassword123!",
            first_name="Bob", last_name="Member",
        )
        self.outsider = User.objects.create_user(
            username="eve", email="eve@test.local", password="StrongPassword123!",
            first_name="Eve", last_name="Outsider",
        )

    def test_01_register_login_logout_profile(self):
        # Register new user
        res = self.client.post("/api/auth/register/", {
            "username": "charlie",
            "email": "charlie@test.local",
            "first_name": "Charlie",
            "last_name": "Dev",
            "password": "StrongPassword123!",
            "password_confirm": "StrongPassword123!",
        }, content_type="application/json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["user"]["username"], "charlie")

        # Update profile & theme
        res = self.client.patch("/api/auth/me/", {
            "job_title": "Senior Engineer",
            "theme_preference": "dark",
        }, content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["user"]["profile"]["theme_preference"], "dark")

        # Logout and login again with email
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 200)
        res = self.client.post("/api/auth/login/", {
            "identifier": "charlie@test.local",
            "password": "StrongPassword123!",
        }, content_type="application/json")
        self.assertEqual(res.status_code, 200)

        # Password forgot & reset flow
        req = self.client.post("/api/auth/password/forgot/", {"email": "charlie@test.local"}, content_type="application/json")
        self.assertEqual(req.status_code, 200)
        data = req.json()
        if "dev_token" in data:
            rst = self.client.post("/api/auth/password/reset/", {
                "uid": data["dev_uid"],
                "token": data["dev_token"],
                "new_password": "NewStrongPassword456!",
                "new_password_confirm": "NewStrongPassword456!",
            }, content_type="application/json")
            self.assertEqual(rst.status_code, 200)

    def test_02_full_project_board_task_comment_rbac_flow(self):
        self.client.force_login(self.owner)

        # Create workspace
        ws_res = self.client.post("/api/workspaces/", {
            "name": "Engineering HQ",
            "description": "Main engineering workspace",
        }, content_type="application/json")
        self.assertEqual(ws_res.status_code, 201)
        ws_id = ws_res.json()["id"]

        # Create private group project from Software template
        proj_res = self.client.post("/api/projects/", {
            "workspace": ws_id,
            "name": "Alpha Release",
            "key": "ALP",
            "template_type": "software",
            "priority": "high",
            "is_private": True,
            "deadline": (timezone.localdate() + timedelta(days=10)).isoformat(),
        }, content_type="application/json")
        self.assertEqual(proj_res.status_code, 201)
        proj_id = proj_res.json()["id"]

        # Verify 5 mandatory columns created automatically
        board_res = self.client.get(f"/api/projects/{proj_id}/board-data/")
        self.assertEqual(board_res.status_code, 200)
        cols = board_res.json()["columns"]
        self.assertEqual([c["status_key"] for c in cols], ["backlog", "todo", "in_progress", "in_review", "completed"])
        self.assertEqual(len(board_res.json()["tasks"]), 5)

        # Verify outsider cannot access private project or board
        self.other_client.force_login(self.outsider)
        self.assertEqual(self.other_client.get(f"/api/projects/{proj_id}/").status_code, 403)
        self.assertEqual(self.other_client.get(f"/api/projects/{proj_id}/board-data/").status_code, 403)
        sample_task_id = board_res.json()["tasks"][0]["id"]
        self.assertEqual(self.other_client.patch(f"/api/tasks/{sample_task_id}/", {"title": "Hacked"}, content_type="application/json").status_code, 403)
        self.assertEqual(self.other_client.delete(f"/api/tasks/{sample_task_id}/").status_code, 403)

        # Invite Bob to project
        inv_res = self.client.post(f"/api/projects/{proj_id}/invite/", {
            "email": "bob@test.local",
            "role": "manager",
            "message": "Welcome aboard!",
        }, content_type="application/json")
        self.assertEqual(inv_res.status_code, 201)
        inv_id = inv_res.json()["id"]

        # Bob sees invitation notification & accepts
        bob_client = Client()
        bob_client.force_login(self.member)
        self.assertTrue(Notification.objects.filter(recipient=self.member, notification_type="invitation").exists())
        acc_res = bob_client.post(f"/api/invitations/{inv_id}/respond/", {"action": "accept"}, content_type="application/json")
        self.assertEqual(acc_res.status_code, 200)
        self.assertTrue(ProjectMember.objects.filter(project_id=proj_id, user=self.member, role="manager").exists())

        # Create task & assign to Bob
        due_soon = (timezone.localdate() + timedelta(days=1)).isoformat()
        t_res = self.client.post("/api/tasks/", {
            "project": proj_id,
            "title": "Fix critical production outage bug",
            "description": "Urgent hotfix before launch.",
            "priority": "low",
            "status": "todo",
            "assignee": self.member.id,
            "due_date": due_soon,
            "estimated_hours": 6,
        }, content_type="application/json")
        self.assertEqual(t_res.status_code, 201)
        task_id = t_res.json()["id"]
        self.assertTrue(t_res.json()["task_code"].startswith("ALP-"))

        # Smart priority suggests upgrading from low -> critical/high
        sp_res = self.client.get(f"/api/tasks/{task_id}/smart-priority/")
        self.assertEqual(sp_res.status_code, 200)
        self.assertIn(sp_res.json()["suggested_priority"], ("high", "critical"))
        self.assertTrue(sp_res.json()["should_change"])

        # Apply smart priority
        sp_apply = self.client.post(f"/api/tasks/{task_id}/smart-priority/")
        self.assertEqual(sp_apply.status_code, 200)

        # Drag-and-drop move to "Completed" column
        completed_col_id = next(c["id"] for c in cols if c["status_key"] == "completed")
        mv_res = bob_client.post(f"/api/tasks/{task_id}/move/", {
            "column_id": completed_col_id,
            "position": 0,
        }, content_type="application/json")
        self.assertEqual(mv_res.status_code, 200)
        self.assertEqual(mv_res.json()["status"], "completed")
        self.assertEqual(mv_res.json()["completion_percentage"], 100)

        # Verify persisted in PostgreSQL/DB
        db_task = Task.objects.get(pk=task_id)
        self.assertEqual(db_task.column_id, completed_col_id)

        # Subtask creation & auto completion %
        st_res = bob_client.post(f"/api/tasks/{task_id}/subtasks/", {"title": "Verify patch"}, content_type="application/json")
        self.assertEqual(st_res.status_code, 201)
        st_id = st_res.json()["subtask"]["id"]
        self.assertEqual(bob_client.patch(f"/api/subtasks/{st_id}/", {"is_completed": True}, content_type="application/json").json()["completion_percentage"], 100)

        # Comments, @mentions, edit, reply, and ownership enforcement
        c_res = bob_client.post(f"/api/tasks/{task_id}/comments/", {
            "content": "Patch verified! Ready for @alice sign-off.",
        }, content_type="application/json")
        self.assertEqual(c_res.status_code, 201)
        comment_id = c_res.json()["id"]
        self.assertTrue(Notification.objects.filter(recipient=self.owner, notification_type="mention").exists())

        # Alice cannot edit/delete Bob's comment (ownership check)
        self.assertEqual(self.client.patch(f"/api/comments/{comment_id}/", {"content": "tamper"}, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/comments/{comment_id}/").status_code, 403)

        # Bob edits own comment and Alice posts a reply
        self.assertEqual(bob_client.patch(f"/api/comments/{comment_id}/", {"content": "Patch verified! Updated notes."}, content_type="application/json").status_code, 200)
        r_res = self.client.post(f"/api/comments/{comment_id}/replies/", {"content": "Approved!"}, content_type="application/json")
        self.assertEqual(r_res.status_code, 201)

        # File upload validation: reject .exe, accept .txt
        bad_file = SimpleUploadedFile("malware.exe", b"MZ...", content_type="application/octet-stream")
        self.assertEqual(bob_client.post(f"/api/tasks/{task_id}/attachments/", {"file": bad_file}).status_code, 400)
        good_file = SimpleUploadedFile("notes.txt", b"Release notes ok", content_type="text/plain")
        self.assertEqual(bob_client.post(f"/api/tasks/{task_id}/attachments/", {"file": good_file}).status_code, 201)

        # Bob deletes own comment
        self.assertEqual(bob_client.delete(f"/api/comments/{comment_id}/").status_code, 204)

        # Analytics, Calendar, Team Workload, Dashboard, Polling fallback
        self.assertEqual(self.client.get("/api/dashboard/").status_code, 200)
        self.assertEqual(self.client.get("/api/analytics/?days=14").status_code, 200)
        self.assertEqual(self.client.get("/api/calendar/").status_code, 200)
        self.assertEqual(self.client.get("/api/team/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/projects/{proj_id}/updates/").status_code, 200)

        # Notifications mark all read
        mark_res = self.client.post("/api/notifications/mark-all-read/")
        self.assertEqual(mark_res.status_code, 200)
        self.assertEqual(mark_res.json()["unread_count"], 0)

        # Member role cannot delete project; owner can
        ProjectMember.objects.filter(project_id=proj_id, user=self.member).update(role=RoleChoices.MEMBER)
        self.assertEqual(bob_client.delete(f"/api/projects/{proj_id}/").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/projects/{proj_id}/").status_code, 204)

    def test_03_frontend_pages_render(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/login/").status_code, 200)
        self.assertEqual(self.client.get("/register/").status_code, 200)
        self.assertEqual(self.client.get("/forgot-password/").status_code, 200)
        self.assertEqual(self.client.get("/health/").status_code, 200)
        # Protected app pages redirect unauthenticated users to /login/
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
        self.client.force_login(self.owner)
        for path in ("/dashboard/", "/workspaces/", "/calendar/", "/analytics/", "/team/", "/activity/", "/notifications/", "/profile/", "/settings/"):
            self.assertEqual(self.client.get(path).status_code, 200)


class TaskflowWebSocketTests(TransactionTestCase):
    def test_websocket_auth_and_presence(self):
        from django.db import connections
        from channels.routing import URLRouter
        from apps.collaboration.routing import websocket_urlpatterns

        owner = User.objects.create_user(
            username="wsalice", email="wsalice@test.local", password="StrongPassword123!",
            first_name="Alice", last_name="WS",
        )
        outsider = User.objects.create_user(
            username="wseve", email="wseve@test.local", password="StrongPassword123!",
            first_name="Eve", last_name="WS",
        )
        ws = Workspace.objects.create(name="WS Lab", owner=owner)
        proj = Project.objects.create(workspace=ws, name="Realtime Proj", key="RTP", is_private=True, created_by=owner)
        ProjectMember.objects.create(project=proj, user=owner, role=RoleChoices.OWNER)
        ws_router = URLRouter(websocket_urlpatterns)
        self.client.force_login(owner)
        session_id = self.client.cookies["sessionid"].value

        async def run_ws_checks():
            # Allowed user connects & receives connection.ready + presence
            comm = WebsocketCommunicator(ws_router, f"/ws/projects/{proj.id}/")
            comm.scope["user"] = owner
            connected, _ = await comm.connect()
            self.assertTrue(connected)
            msg = await comm.receive_json_from()
            self.assertEqual(msg["event"], "connection.ready")
            self.assertEqual(msg["payload"]["project_id"], proj.id)
            await comm.disconnect()

            # Outsider is rejected with 4403
            denied_comm = WebsocketCommunicator(ws_router, f"/ws/projects/{proj.id}/")
            denied_comm.scope["user"] = outsider
            connected, code = await denied_comm.connect()
            self.assertFalse(connected)
            self.assertEqual(code, 4403)

            # Notifications channel works for authenticated user
            ncomm = WebsocketCommunicator(ws_router, "/ws/notifications/")
            ncomm.scope["user"] = owner
            connected, _ = await ncomm.connect()
            self.assertTrue(connected)
            nmsg = await ncomm.receive_json_from()
            self.assertEqual(nmsg["event"], "connection.ready")
            await ncomm.disconnect()

            # Full ASGI app with real session cookie & Origin header
            full_comm = WebsocketCommunicator(
                application,
                f"/ws/projects/{proj.id}/",
                headers=[
                    (b"origin", b"http://127.0.0.1:8000"),
                    (b"host", b"127.0.0.1:8000"),
                    (b"cookie", f"sessionid={session_id}".encode("ascii")),
                ],
            )
            connected, _ = await full_comm.connect()
            self.assertTrue(connected)
            fmsg = await full_comm.receive_json_from()
            self.assertEqual(fmsg["event"], "connection.ready")
            await full_comm.disconnect()

            # Close worker-thread DB connections cleanly before TransactionTestCase teardown
            await sync_to_async(connections.close_all)()

        asyncio.run(run_ws_checks())
