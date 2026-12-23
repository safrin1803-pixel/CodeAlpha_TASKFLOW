"""Idempotent management command to seed realistic TASKFLOW demo data."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.collaboration.models import ActivityLog, Notification
from apps.tasks.models import (
    Board, BoardColumn, TaskLabel, Task, TaskAssignment,
    Subtask, TaskComment, CommentReply, DEFAULT_COLUMNS,
)
from apps.workspaces.models import (
    Workspace, WorkspaceMember, Project, ProjectMember, ProjectInvitation, RoleChoices,
)

User = get_user_model()


class Command(BaseCommand):
    help = "Seed TASKFLOW with realistic demo workspaces, 12 users, projects, 40+ tasks, comments, and analytics."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        now = timezone.now()

        # 1. Create 12 diverse demo users
        users_spec = [
            ("aarav", "aarav@taskflow.demo", "Aarav", "Mehta", "VP of Engineering", "Engineering", "#4F46E5", True, "TaskFlow@2026"),
            ("maya", "maya@taskflow.demo", "Maya", "Lin", "Principal Product Manager", "Product", "#7C3AED", True, "TaskFlow@2026"),
            ("rohan", "rohan@taskflow.demo", "Rohan", "Kapoor", "Lead Backend Engineer", "Engineering", "#2563EB", False, "TaskFlow@2026"),
            ("elena", "elena@taskflow.demo", "Elena", "Rostova", "Staff Frontend Architect", "Design", "#0891B2", False, "TaskFlow@2026"),
            ("liam", "liam@taskflow.demo", "Liam", "O'Connor", "DevOps & SRE Lead", "Infrastructure", "#059669", False, "TaskFlow@2026"),
            ("priya", "priya@taskflow.demo", "Priya", "Nair", "Senior UX Designer", "Design", "#DB2777", False, "TaskFlow@2026"),
            ("marcus", "marcus@taskflow.demo", "Marcus", "Chen", "QA Automation Lead", "Quality", "#D97706", False, "TaskFlow@2026"),
            ("sofia", "sofia@taskflow.demo", "Sofia", "Martinez", "Growth Marketing Lead", "Marketing", "#DC2626", False, "TaskFlow@2026"),
            ("noah", "noah@taskflow.demo", "Noah", "Patel", "Content Strategist", "Marketing", "#6366F1", False, "TaskFlow@2026"),
            ("ananya", "ananya@taskflow.demo", "Ananya", "Iyer", "Data Analyst", "Analytics", "#0EA5E9", False, "TaskFlow@2026"),
            ("david", "david@taskflow.demo", "David", "Kim", "Security Engineer", "Security", "#14B8A6", False, "TaskFlow@2026"),
            ("chloe", "chloe@taskflow.demo", "Chloe", "Bennett", "Event Coordinator", "Operations", "#F43F5E", False, "TaskFlow@2026"),
        ]

        users = {}
        for username, email, first, last, title, dept, color, is_staff, password in users_spec:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": first,
                    "last_name": last,
                    "job_title": title,
                    "department": dept,
                    "bio": f"{title} focused on high-velocity collaboration inside TASKFLOW.",
                    "location": "Bengaluru / Remote",
                    "is_staff": is_staff,
                    "is_superuser": username == "aarav",
                    "last_seen_at": now - timedelta(minutes=(hash(username) % 120)),
                },
            )
            if created:
                user.set_password(password)
                user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.avatar_color = color
            profile.save(update_fields=["avatar_color"])
            users[username] = user

        # 2. Workspaces (3)
        ws_specs = [
            ("Acme Cloud Labs", "acme-cloud-labs", "Core SaaS product engineering, platform reliability, and mobile initiatives.", "#4F46E5", "AC", users["aarav"]),
            ("Growth & Launch Studio", "growth-launch-studio", "Brand campaigns, product launches, community events, and demand generation.", "#7C3AED", "GL", users["maya"]),
            ("University Innovation Hub", "university-innovation-hub", "Capstone research projects, hackathon prototypes, and tech symposium planning.", "#0891B2", "UI", users["ananya"]),
        ]
        workspaces = {}
        for name, slug, desc, color, icon, owner in ws_specs:
            ws, _ = Workspace.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "description": desc, "color": color, "icon": icon, "owner": owner},
            )
            workspaces[slug] = ws
            WorkspaceMember.objects.get_or_create(workspace=ws, user=owner, defaults={"role": RoleChoices.OWNER})

        # Add members to workspaces
        for uname in ("aarav", "maya", "rohan", "elena", "liam", "priya", "marcus", "david", "ananya"):
            role = RoleChoices.OWNER if uname == "aarav" else (RoleChoices.ADMIN if uname == "maya" else (RoleChoices.MANAGER if uname in ("rohan", "elena") else RoleChoices.MEMBER))
            WorkspaceMember.objects.get_or_create(workspace=workspaces["acme-cloud-labs"], user=users[uname], defaults={"role": role})
        for uname in ("maya", "aarav", "sofia", "noah", "priya", "chloe", "ananya"):
            role = RoleChoices.OWNER if uname == "maya" else (RoleChoices.ADMIN if uname == "sofia" else RoleChoices.MEMBER)
            WorkspaceMember.objects.get_or_create(workspace=workspaces["growth-launch-studio"], user=users[uname], defaults={"role": role})
        for uname in ("ananya", "aarav", "rohan", "elena", "chloe", "marcus"):
            role = RoleChoices.OWNER if uname == "ananya" else RoleChoices.MEMBER
            WorkspaceMember.objects.get_or_create(workspace=workspaces["university-innovation-hub"], user=users[uname], defaults={"role": role})

        # 3. Projects (5)
        project_specs = [
            {
                "workspace": workspaces["acme-cloud-labs"],
                "key": "TF",
                "name": "TASKFLOW Platform v2.0",
                "desc": "Next-generation collaborative workspace engine with real-time WebSockets, Smart Priority scoring, and advanced analytics.",
                "priority": "critical",
                "status": "active",
                "template": "software",
                "private": True,
                "color": "#4F46E5",
                "start": -30,
                "deadline": 18,
                "creator": users["aarav"],
                "members": [
                    ("aarav", "owner"), ("maya", "admin"), ("rohan", "manager"),
                    ("elena", "manager"), ("liam", "member"), ("priya", "member"),
                    ("marcus", "member"), ("david", "member"),
                ],
                "labels": [("Backend", "#4F46E5"), ("Frontend", "#0891B2"), ("Realtime", "#7C3AED"), ("Security", "#DC2626"), ("UX", "#DB2777")],
            },
            {
                "workspace": workspaces["acme-cloud-labs"],
                "key": "MOB",
                "name": "Mobile Sync API",
                "desc": "Offline-first REST synchronization, push notification gateway, and battery-efficient delta endpoints for iOS and Android.",
                "priority": "high",
                "status": "active",
                "template": "software",
                "private": True,
                "color": "#2563EB",
                "start": -18,
                "deadline": 26,
                "creator": users["rohan"],
                "members": [("aarav", "owner"), ("rohan", "admin"), ("liam", "manager"), ("david", "member"), ("marcus", "member")],
                "labels": [("API", "#2563EB"), ("Performance", "#059669"), ("Database", "#4F46E5"), ("QA", "#D97706")],
            },
            {
                "workspace": workspaces["growth-launch-studio"],
                "key": "Q4L",
                "name": "Q4 Global Product Launch",
                "desc": "Coordinated press release, interactive landing page, customer case studies, and paid acquisition campaign.",
                "priority": "high",
                "status": "active",
                "template": "marketing",
                "private": False,
                "color": "#7C3AED",
                "start": -14,
                "deadline": 12,
                "creator": users["maya"],
                "members": [("maya", "owner"), ("aarav", "admin"), ("sofia", "manager"), ("noah", "member"), ("priya", "member"), ("ananya", "member")],
                "labels": [("Campaign", "#7C3AED"), ("Design", "#DB2777"), ("Content", "#2563EB"), ("Analytics", "#059669")],
            },
            {
                "workspace": workspaces["growth-launch-studio"],
                "key": "EVT",
                "name": "Annual Summit 2027",
                "desc": "Flagship developer and product leadership conference featuring 20+ speakers, live workshops, and sponsor booths.",
                "priority": "medium",
                "status": "active",
                "template": "event",
                "private": False,
                "color": "#059669",
                "start": -10,
                "deadline": 42,
                "creator": users["chloe"],
                "members": [("maya", "owner"), ("chloe", "admin"), ("sofia", "manager"), ("noah", "member"), ("aarav", "member")],
                "labels": [("Venue", "#059669"), ("Speakers", "#7C3AED"), ("Logistics", "#2563EB"), ("Budget", "#D97706")],
            },
            {
                "workspace": workspaces["university-innovation-hub"],
                "key": "CAP",
                "name": "AI Campus Capstone",
                "desc": "Collaborative final-year engineering project researching intelligent task scheduling and team workload balancing.",
                "priority": "high",
                "status": "active",
                "template": "college",
                "private": True,
                "color": "#0891B2",
                "start": -22,
                "deadline": 15,
                "creator": users["ananya"],
                "members": [("ananya", "owner"), ("aarav", "admin"), ("rohan", "member"), ("elena", "member"), ("marcus", "member")],
                "labels": [("Research", "#0891B2"), ("Prototype", "#4F46E5"), ("Report", "#7C3AED"), ("Defense", "#D97706")],
            },
        ]

        projects = {}
        boards = {}
        cols_map = {}
        labels_map = {}

        for spec in project_specs:
            p, _ = Project.objects.get_or_create(
                workspace=spec["workspace"],
                key=spec["key"],
                defaults={
                    "name": spec["name"],
                    "description": spec["desc"],
                    "priority": spec["priority"],
                    "status": spec["status"],
                    "template_type": spec["template"],
                    "is_private": spec["private"],
                    "color": spec["color"],
                    "start_date": today + timedelta(days=spec["start"]),
                    "deadline": today + timedelta(days=spec["deadline"]),
                    "created_by": spec["creator"],
                },
            )
            projects[spec["key"]] = p
            for uname, role in spec["members"]:
                ProjectMember.objects.get_or_create(project=p, user=users[uname], defaults={"role": role, "added_by": spec["creator"]})

            board, _ = Board.objects.get_or_create(
                project=p,
                is_default=True,
                defaults={"name": "Main Kanban Board", "description": f"Sprint board for {p.name}"},
            )
            boards[spec["key"]] = board
            cols_map[spec["key"]] = {}
            for cname, cslug, ccolor, cpos in DEFAULT_COLUMNS:
                col, _ = BoardColumn.objects.get_or_create(
                    board=board,
                    slug=cslug,
                    defaults={"name": cname, "status_key": cslug, "color": ccolor, "position": cpos},
                )
                cols_map[spec["key"]][cslug] = col

            labels_map[spec["key"]] = {}
            for lname, lcolor in spec["labels"]:
                lbl, _ = TaskLabel.objects.get_or_create(project=p, name=lname, defaults={"color": lcolor})
                labels_map[spec["key"]][lname] = lbl

        # Skip duplicating tasks if already seeded
        if Task.objects.count() >= 35:
            self.stdout.write(self.style.WARNING("Demo data already exists (>= 35 tasks). Skipping duplicate seed."))
            return

        # 4. Create 42 realistic tasks across all 5 projects
        tasks_data = [
            # TF (12 tasks)
            ("TF", "Implement Django Channels WebSocket presence tracker", "Broadcast online member avatars and typing indicators per project room.", "completed", "high", "rohan", "aarav", -2, 10, 100, ["Backend", "Realtime"], -5),
            ("TF", "Design light and dark mode CSS design token system", "Define accessible indigo/violet accent tokens, neutral surfaces, and elevation shadows.", "completed", "high", "priya", "maya", -4, 8, 100, ["UX", "Frontend"], -6),
            ("TF", "Harden private project RBAC authorization guards", "Verify workspace owner, admin, manager, and member boundaries across REST & WS.", "completed", "critical", "david", "aarav", -1, 12, 100, ["Security", "Backend"], -3),
            ("TF", "Build drag-and-drop Kanban board persistence API", "Use atomic transactions to update column_id and card positions safely.", "completed", "high", "rohan", "maya", -1, 9, 100, ["Backend"], -2),
            ("TF", "Add Smart Priority scoring badge to task cards", "Surface deadline risk, project priority, and urgency cues directly on cards.", "in_review", "high", "elena", "maya", 1, 7, 85, ["Frontend", "UX"], None),
            ("TF", "Audit file upload validation for task attachments", "Enforce MIME/extension allowlist and 10 MB payload limit.", "in_review", "critical", "david", "aarav", -1, 5, 90, ["Security"], None),
            ("TF", "Optimize real-time polling fallback under reconnects", "Ensure board refreshes cleanly with ?since timestamp when WS is unavailable.", "in_progress", "high", "rohan", "aarav", 2, 6, 55, ["Realtime", "Backend"], None),
            ("TF", "Refine responsive mobile drawer for Kanban filters", "Make search, priority, assignee, and sort controls accessible on 375px screens.", "in_progress", "medium", "elena", "priya", 5, 8, 45, ["Frontend", "UX"], None),
            ("TF", "Add @mention autocomplete popup inside comments", "Trigger dropdown when users type '@' and notify mentioned project members.", "todo", "high", "elena", "maya", 3, 6, 0, ["Frontend"], None),
            ("TF", "Write end-to-end Playwright smoke checks for board flow", "Cover login, task creation, drag-and-drop, and notification badge updates.", "todo", "medium", "marcus", "aarav", 7, 10, 0, ["Backend"], None),
            ("TF", "Prepare Redis channel layer production deployment guide", "Document docker-compose Redis setup and Daphne worker scaling.", "backlog", "low", "liam", "aarav", 14, 4, 0, ["Realtime"], None),
            ("TF", "Investigate occasional notification sound throttling", "Check browser autoplay policy and add silent preference toggle.", "backlog", "low", "priya", "maya", 16, 3, 0, ["UX"], None),

            # MOB (8 tasks)
            ("MOB", "Design incremental sync cursor schema", "Track updated_at monotonic checkpoints for mobile clients.", "completed", "high", "rohan", "aarav", -5, 8, 100, ["Database", "API"], -8),
            ("MOB", "Benchmark PostgreSQL composite index query plans", "Verify sub-20ms board fetch latency with 50k synthetic rows.", "completed", "medium", "liam", "rohan", -3, 6, 100, ["Database", "Performance"], -4),
            ("MOB", "Fix token refresh race condition on flaky networks", "Blocker bug reported during QA airplane-mode reconnect testing.", "in_progress", "critical", "david", "marcus", -2, 8, 60, ["API", "QA"], None),
            ("MOB", "Implement gzip compression for delta sync responses", "Reduce mobile payload footprint by at least 60%.", "in_review", "high", "liam", "rohan", 1, 5, 80, ["Performance"], None),
            ("MOB", "Write contract tests for task attachment upload", "Validate multipart error responses and 413 handling.", "todo", "medium", "marcus", "rohan", 4, 6, 0, ["QA"], None),
            ("MOB", "Configure Prometheus alerts for p99 API latency", "Fire alert if sync endpoint exceeds 400ms for 5 minutes.", "todo", "high", "liam", "aarav", 6, 5, 0, ["Performance"], None),
            ("MOB", "Draft OpenAPI 3.1 schema for mobile engineering", "Export annotated DRF endpoints and error payload examples.", "backlog", "low", "rohan", "aarav", 15, 7, 0, ["API"], None),
            ("MOB", "Evaluate batch comment prefetch optimization", "Combine replies and attachments into single JSON query.", "backlog", "medium", "rohan", "liam", 12, 4, 0, ["Database"], None),

            # Q4L (8 tasks)
            ("Q4L", "Approve launch tagline and messaging hierarchy", "Aligned across product, sales, and executive leadership.", "completed", "high", "maya", "aarav", -6, 6, 100, ["Campaign", "Content"], -7),
            ("Q4L", "Produce dark/light hero visuals for landing page", "Export SVG icons and Retina PNG mockups of the Kanban board.", "completed", "high", "priya", "maya", -3, 10, 100, ["Design"], -2),
            ("Q4L", "Publish founder product vision blog post", "Include real-time collaboration GIFs and customer quotes.", "in_review", "high", "noah", "sofia", 0, 7, 85, ["Content"], None),
            ("Q4L", "Finalize LinkedIn & X paid campaign creative set", "Test 3 headline variants against engineering manager persona.", "in_progress", "high", "sofia", "maya", 2, 8, 50, ["Campaign", "Design"], None),
            ("Q4L", "Build launch week attribution & UTM funnel report", "Track signups, workspace creation, and day-7 retention.", "in_progress", "medium", "ananya", "sofia", 4, 6, 40, ["Analytics"], None),
            ("Q4L", "Schedule customer webinar rehearsal with speakers", "Confirm slide transitions, Q&A moderator, and backup link.", "todo", "medium", "sofia", "maya", 6, 4, 0, ["Campaign"], None),
            ("Q4L", "Prepare Product Hunt launch day checklist", "Coordinate hunter outreach, first comment, and support rotation.", "todo", "critical", "maya", "aarav", -1, 5, 0, ["Campaign", "Content"], None),
            ("Q4L", "Compile Q4 post-launch ROI executive deck", "Aggregate CAC, pipeline influenced, and press mentions.", "backlog", "low", "ananya", "maya", 18, 6, 0, ["Analytics"], None),

            # EVT (7 tasks)
            ("EVT", "Lock main auditorium contract & Wi-Fi SLA", "Verified 1Gbps dedicated uplink for live demos.", "completed", "critical", "chloe", "maya", -7, 8, 100, ["Venue", "Budget"], -9),
            ("EVT", "Confirm keynote speakers and travel itineraries", "Collect high-res headshots and session titles.", "in_progress", "high", "chloe", "maya", 3, 6, 65, ["Speakers"], None),
            ("EVT", "Design summit badges, lanyards, and stage backdrop", "Follow deep indigo & violet brand kit guidelines.", "in_progress", "medium", "noah", "sofia", 8, 7, 35, ["Logistics"], None),
            ("EVT", "Publish early-bird ticket promo email blast", "Target previous attendees and university partner clubs.", "todo", "high", "sofia", "chloe", 2, 4, 0, ["Speakers"], None),
            ("EVT", "Finalize catering menu with dietary accommodations", "Include vegan, gluten-free, and nut-free stations.", "todo", "medium", "chloe", "aarav", 10, 3, 0, ["Logistics", "Budget"], None),
            ("EVT", "Brief 15 event volunteers on QR check-in flow", "Dry run check-in desk bottleneck scenario.", "backlog", "low", "chloe", "maya", 25, 4, 0, ["Logistics"], None),
            ("EVT", "Set up sponsor booth floorplan map", "Allocate power outlets and monitor stands per tier.", "backlog", "medium", "noah", "chloe", 19, 5, 0, ["Venue"], None),

            # CAP (7 tasks)
            ("CAP", "Complete literature survey of agile prioritization", "Reviewed 14 papers on ML & heuristic task triage.", "completed", "high", "ananya", "aarav", -8, 12, 100, ["Research"], -10),
            ("CAP", "Design relational ER schema for collaborative PM tool", "Normalize 18 entities across auth, workspaces, tasks, and comms.", "completed", "high", "rohan", "ananya", -4, 8, 100, ["Prototype"], -5),
            ("CAP", "Implement interactive productivity charts with Canvas", "Render completion trends, status donut, and workload bars.", "in_progress", "high", "elena", "ananya", 2, 10, 70, ["Prototype"], None),
            ("CAP", "Run usability testing with 8 student project teams", "Record task completion time and SUS satisfaction scores.", "in_review", "high", "marcus", "ananya", -1, 6, 80, ["Research"], None),
            ("CAP", "Draft Chapter 4: System Implementation & Evaluation", "Embed benchmark tables and security test coverage.", "todo", "high", "ananya", "aarav", 5, 14, 0, ["Report"], None),
            ("CAP", "Rehearse 10-minute final capstone defense presentation", "Prepare live WebSocket drag-and-drop demo across two tabs.", "todo", "medium", "ananya", "rohan", 11, 5, 0, ["Defense"], None),
            ("CAP", "Package final submission zip & deployment README", "Verify fresh DB migration and seed_demo instructions.", "backlog", "medium", "marcus", "ananya", 13, 3, 0, ["Report"], None),
        ]

        created_tasks = []
        for idx, (pkey, title, desc, status_key, prio, assignee_u, reporter_u, due_off, est_h, pct, lnames, comp_off) in enumerate(tasks_data):
            p = projects[pkey]
            b = boards[pkey]
            col = cols_map[pkey][status_key]
            p.task_counter += 1
            p.save(update_fields=["task_counter"])
            code = f"{pkey}-{p.task_counter}"
            completed_dt = (now + timedelta(days=comp_off)) if status_key == "completed" and comp_off is not None else (now if status_key == "completed" else None)
            created_dt = now - timedelta(days=max(2, (idx % 12) + 2))
            t = Task.objects.create(
                project=p,
                board=b,
                column=col,
                task_code=code,
                title=title,
                description=desc,
                assignee=users[assignee_u],
                reporter=users[reporter_u],
                priority=prio,
                status=status_key,
                position=Task.objects.filter(column=col).count(),
                due_date=today + timedelta(days=due_off),
                estimated_hours=est_h,
                actual_hours=round(est_h * (pct / 100.0), 1),
                completion_percentage=pct,
                completed_at=completed_dt,
            )
            Task.objects.filter(pk=t.pk).update(created_at=created_dt)
            for ln in lnames:
                if ln in labels_map[pkey]:
                    t.labels.add(labels_map[pkey][ln])
            TaskAssignment.objects.get_or_create(task=t, user=users[assignee_u], defaults={"assigned_by": users[reporter_u]})
            created_tasks.append(t)

            # Seed subtasks for the first 10 tasks
            if idx < 10:
                Subtask.objects.create(task=t, title="Review requirements & acceptance criteria", is_completed=True, assignee=users[assignee_u], position=0, completed_at=now - timedelta(days=1))
                Subtask.objects.create(task=t, title="Implement core logic & validation", is_completed=(status_key in ("completed", "in_review")), assignee=users[assignee_u], position=1)
                Subtask.objects.create(task=t, title="Run peer review & automated checks", is_completed=(status_key == "completed"), assignee=users[reporter_u], position=2)

        # 5. Realistic comments & threaded replies
        comments_seed = [
            (created_tasks[4], users["elena"], "Smart Priority card badges are ready for visual QA. @priya can you double-check dark mode contrast?"),
            (created_tasks[5], users["david"], "Validated extension allowlist and 10MB file size guard. Blocking executable uploads cleanly."),
            (created_tasks[6], users["rohan"], "Polling fallback now uses `?since=` ISO timestamp so only deltas are transferred every 8s when WS drops."),
            (created_tasks[7], users["priya"], "Tested on iPhone 14 width — moving filter selects into a horizontal scroll strip feels much cleaner."),
            (created_tasks[14], users["marcus"], "Reproduced the refresh race twice on slow 3G. @rohan priority bumped to critical."),
            (created_tasks[22], users["noah"], "Draft blog post is in review — added screenshots of the live Kanban board and analytics view."),
            (created_tasks[26], users["maya"], "Need to lock the hunter checklist before tomorrow's standup. @sofia let's sync at 10 AM."),
            (created_tasks[37], users["elena"], "Canvas charts render crisp on Retina displays with zero external CDN dependencies."),
        ]
        for task, author, body in comments_seed:
            c = TaskComment.objects.create(task=task, author=author, content=body)
            if author.username == "elena":
                CommentReply.objects.create(comment=c, author=users["priya"], content="Checked! Contrast passes WCAG AA in both light and dark modes.")
            elif author.username == "david":
                CommentReply.objects.create(comment=c, author=users["aarav"], content="Great catch — let's keep the validator shared across avatar and task uploads.")
            elif author.username == "rohan":
                CommentReply.objects.create(comment=c, author=users["maya"], content="Awesome resilience fallback for restricted corporate proxies.")

        # 6. Pending Invitation demo
        ProjectInvitation.objects.get_or_create(
            project=projects["TF"],
            email="sofia@taskflow.demo",
            defaults={
                "workspace": workspaces["acme-cloud-labs"],
                "inviter": users["aarav"],
                "invited_user": users["sofia"],
                "role": RoleChoices.MEMBER,
                "message": "Join the v2.0 board to coordinate launch release notes with engineering!",
            },
        )

        # 7. Notifications for Aarav & Maya
        notif_seeds = [
            (users["aarav"], users["rohan"], projects["TF"], created_tasks[6], "status_change", "TF-7 moved to In Progress", "Rohan Kapoor started optimizing real-time polling fallback.", False),
            (users["aarav"], users["david"], projects["TF"], created_tasks[5], "task_completed", "Security audit ready for review", "David Kim updated TF-6 to 90% completion in In Review.", False),
            (users["aarav"], users["marcus"], projects["MOB"], created_tasks[14], "mention", "Critical blocker in MOB-3", "Marcus Chen flagged a token refresh race condition.", False),
            (users["aarav"], users["maya"], projects["Q4L"], created_tasks[26], "deadline_reminder", "Overdue: Q4L-7", "'Prepare Product Hunt launch day checklist' was due yesterday.", False),
            (users["maya"], users["elena"], projects["TF"], created_tasks[4], "comment", "New comment on TF-5", "Elena Rostova updated Smart Priority badges for visual QA.", False),
            (users["sofia"], users["aarav"], projects["TF"], None, "invitation", "Invitation to TASKFLOW Platform v2.0", "Aarav Mehta invited you to join TF as Team Member.", False),
        ]
        for rec, act, proj, tsk, ntype, title, msg, is_read in notif_seeds:
            Notification.objects.create(
                recipient=rec,
                actor=act,
                workspace=proj.workspace if proj else None,
                project=proj,
                task=tsk,
                notification_type=ntype,
                title=title,
                message=msg,
                is_read=is_read,
                action_url=f"/projects/{proj.id}/board/?task={tsk.id}" if tsk else "/notifications/",
            )

        # 8. Activity history
        for idx, t in enumerate(created_tasks[:14]):
            ActivityLog.objects.create(
                workspace=t.project.workspace,
                project=t.project,
                task=t,
                actor=t.assignee or users["aarav"],
                action="task.completed" if t.status == "completed" else "task.updated",
                entity_type="task",
                entity_id=t.id,
                description=f"{(t.assignee or users['aarav']).display_name} {'completed' if t.status == 'completed' else 'updated'} {t.task_code}: '{t.title}'.",
            )

        self.stdout.write(self.style.SUCCESS(
            f"Seeded TASKFLOW demo data: {User.objects.count()} users, {Workspace.objects.count()} workspaces, "
            f"{Project.objects.count()} projects, {Task.objects.count()} tasks, {TaskComment.objects.count()} comments."
        ))
