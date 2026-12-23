"""Views for Notifications, Activity Timeline, Analytics, Calendar, Team Workload, Polling Fallback, Dashboard Summary."""
from collections import defaultdict
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.collaboration.models import ActivityLog, Notification
from apps.collaboration.serializers import ActivityLogSerializer, NotificationSerializer
from apps.collaboration.services import generate_deadline_reminders
from apps.tasks.models import Task
from apps.tasks.serializers import TaskSummarySerializer
from apps.tasks.smart_priority import suggest_task_priority
from apps.workspaces.models import Project, ProjectMember, Workspace
from apps.workspaces.permissions import accessible_projects_qs, accessible_workspaces_qs, can_view_project

User = get_user_model()


class DashboardSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Generate due/overdue reminders smoothly without duplicating
        generate_deadline_reminders(request.user, days_ahead=2)

        today = timezone.localdate()
        workspaces = accessible_workspaces_qs(request.user)
        projects = accessible_projects_qs(request.user)
        tasks_qs = Task.objects.filter(project__in=projects, is_archived=False).select_related(
            "project", "column", "assignee", "assignee__profile"
        ).prefetch_related("labels", "subtasks", "comments", "attachments")

        total_tasks = tasks_qs.count()
        completed_tasks = tasks_qs.filter(status="completed").count()
        pending_tasks = total_tasks - completed_tasks
        overdue_tasks = tasks_qs.filter(due_date__lt=today).exclude(status="completed").count()
        my_tasks_count = tasks_qs.filter(assignee=request.user).exclude(status="completed").count()
        completion_pct = round((completed_tasks / total_tasks) * 100) if total_tasks else 0

        # Smart priority recommendations across user's active tasks
        my_active = list(
            tasks_qs.filter(Q(assignee=request.user) | Q(project__memberships__user=request.user))
            .exclude(status="completed")
            .distinct()[:25]
        )
        smart_alerts = []
        for t in my_active:
            rec = suggest_task_priority(t)
            if rec["should_change"] and rec["suggested_priority"] in ("critical", "high"):
                smart_alerts.append({
                    "task_id": t.id,
                    "task_code": t.task_code,
                    "title": t.title,
                    "project_id": t.project_id,
                    "project_key": t.project.key,
                    "current_priority": t.priority,
                    "suggested_priority": rec["suggested_priority"],
                    "score": rec["score"],
                    "reasons": rec["reasons"][:2],
                })
        smart_alerts.sort(key=lambda x: -x["score"])

        upcoming = tasks_qs.filter(due_date__gte=today, due_date__lte=today + timedelta(days=7)).exclude(status="completed").order_by("due_date")[:8]
        recent_activity = ActivityLog.objects.filter(
            Q(project__in=projects) | Q(workspace__in=workspaces)
        ).select_related("actor", "actor__profile", "project", "workspace", "task").distinct()[:12]

        unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()

        # Project health breakdown
        project_health = []
        for p in projects[:8]:
            p_tasks = tasks_qs.filter(project=p)
            pt = p_tasks.count()
            pc = p_tasks.filter(status="completed").count()
            po = p_tasks.filter(due_date__lt=today).exclude(status="completed").count()
            pct = round((pc / pt) * 100) if pt else 0
            project_health.append({
                "id": p.id,
                "name": p.name,
                "key": p.key,
                "color": p.color,
                "priority": p.priority,
                "deadline": p.deadline.isoformat() if p.deadline else None,
                "total_tasks": pt,
                "completed_tasks": pc,
                "pending_tasks": pt - pc,
                "overdue_tasks": po,
                "completion_percentage": pct,
                "deadline_status": "overdue" if (p.deadline and p.deadline < today and p.status != "completed") else ("at_risk" if po > 0 else "on_track"),
            })

        return Response({
            "metrics": {
                "workspaces_count": workspaces.count(),
                "projects_count": projects.count(),
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "pending_tasks": pending_tasks,
                "overdue_tasks": overdue_tasks,
                "my_open_tasks": my_tasks_count,
                "completion_percentage": completion_pct,
                "unread_notifications": unread_count,
            },
            "project_health": project_health,
            "smart_alerts": smart_alerts[:5],
            "upcoming_deadlines": TaskSummarySerializer(upcoming, many=True, context={"request": request}).data,
            "recent_activity": ActivityLogSerializer(recent_activity, many=True, context={"request": request}).data,
        })


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        generate_deadline_reminders(request.user, days_ahead=2)
        qs = Notification.objects.filter(recipient=request.user).select_related(
            "actor", "actor__profile", "project", "task"
        )
        filter_read = request.query_params.get("unread")
        since = request.query_params.get("since")
        if filter_read in ("1", "true"):
            qs = qs.filter(is_read=False)
        if since:
            qs = qs.filter(created_at__gt=since)
        unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return Response({
            "unread_count": unread_count,
            "results": NotificationSerializer(qs[:80], many=True, context={"request": request}).data,
            "server_time": timezone.now().isoformat(),
        })


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        note = get_object_or_404(Notification, pk=pk, recipient=request.user)
        note.is_read = True
        note.read_at = timezone.now()
        note.save(update_fields=["is_read", "read_at"])
        unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return Response({"message": "Marked as read.", "unread_count": unread_count})


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(recipient=request.user, is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
        return Response({"message": f"Marked {updated} notification(s) as read.", "unread_count": 0})


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return Response({"unread_count": count, "server_time": timezone.now().isoformat()})


class ActivityListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects = accessible_projects_qs(request.user)
        workspaces = accessible_workspaces_qs(request.user)
        qs = ActivityLog.objects.filter(
            Q(project__in=projects) | Q(workspace__in=workspaces)
        ).select_related("actor", "actor__profile", "project", "workspace", "task").distinct()

        project_id = request.query_params.get("project")
        action = request.query_params.get("action")
        if project_id:
            qs = qs.filter(project_id=project_id)
        if action:
            qs = qs.filter(action__icontains=action)
        return Response(ActivityLogSerializer(qs[:100], many=True, context={"request": request}).data)


class ProjectPollingUpdatesView(APIView):
    """Documented HTTP polling fallback if WebSocket connectivity is unavailable."""
    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id)
        if not can_view_project(request.user, project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        since = request.query_params.get("since")
        tasks_qs = Task.objects.filter(project=project, is_archived=False).select_related(
            "project", "column", "assignee", "assignee__profile", "reporter", "reporter__profile"
        ).prefetch_related("labels", "subtasks", "comments", "attachments")
        activity_qs = ActivityLog.objects.filter(project=project).select_related("actor", "actor__profile", "project", "task")
        if since:
            tasks_qs = tasks_qs.filter(updated_at__gt=since)
            activity_qs = activity_qs.filter(created_at__gt=since)
        return Response({
            "server_time": timezone.now().isoformat(),
            "updated_tasks": TaskSummarySerializer(tasks_qs[:50], many=True, context={"request": request}).data,
            "new_activities": ActivityLogSerializer(activity_qs[:30], many=True, context={"request": request}).data,
        })


class CalendarTasksView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects = accessible_projects_qs(request.user)
        project_id = request.query_params.get("project")
        month_str = request.query_params.get("month")  # YYYY-MM
        qs = Task.objects.filter(project__in=projects, is_archived=False, due_date__isnull=False).select_related(
            "project", "column", "assignee", "assignee__profile"
        ).prefetch_related("labels", "subtasks", "comments", "attachments")
        if project_id:
            qs = qs.filter(project_id=project_id)
        if month_str and len(month_str) == 7:
            try:
                year, month = int(month_str[:4]), int(month_str[5:7])
                qs = qs.filter(due_date__year=year, due_date__month=month)
            except ValueError:
                pass
        return Response({
            "tasks": TaskSummarySerializer(qs.order_by("due_date"), many=True, context={"request": request}).data,
            "project_deadlines": [
                {
                    "id": p.id,
                    "name": p.name,
                    "key": p.key,
                    "color": p.color,
                    "deadline": p.deadline.isoformat(),
                    "priority": p.priority,
                }
                for p in projects.filter(deadline__isnull=False)
            ],
        })


class AnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects = accessible_projects_qs(request.user)
        project_id = request.query_params.get("project")
        if project_id:
            projects = projects.filter(pk=project_id)
        days = min(max(int(request.query_params.get("days", 14)), 7), 90)
        today = timezone.localdate()

        tasks_qs = Task.objects.filter(project__in=projects, is_archived=False).select_related("assignee", "assignee__profile", "project")
        total = tasks_qs.count()
        completed = tasks_qs.filter(status="completed").count()
        overdue = tasks_qs.filter(due_date__lt=today).exclude(status="completed").count()
        pending = total - completed

        # Status & Priority breakdown
        status_counts = {
            row["status"]: row["c"]
            for row in tasks_qs.values("status").annotate(c=Count("id"))
        }
        priority_counts = {
            row["priority"]: row["c"]
            for row in tasks_qs.values("priority").annotate(c=Count("id"))
        }

        # Daily completion trend for last N days
        start_date = today - timedelta(days=days - 1)
        created_by_day = defaultdict(int)
        completed_by_day = defaultdict(int)
        for t in tasks_qs:
            c_day = t.created_at.date()
            if c_day >= start_date:
                created_by_day[c_day] += 1
            if t.completed_at and t.completed_at.date() >= start_date:
                completed_by_day[t.completed_at.date()] += 1
        trend = []
        for i in range(days):
            d = start_date + timedelta(days=i)
            trend.append({
                "date": d.isoformat(),
                "label": d.strftime("%b %d"),
                "created": created_by_day[d],
                "completed": completed_by_day[d],
            })

        # Team workload
        member_map = {}
        for t in tasks_qs:
            if not t.assignee:
                continue
            u = t.assignee
            if u.id not in member_map:
                member_map[u.id] = {
                    "user_id": u.id,
                    "display_name": u.display_name,
                    "username": u.username,
                    "initials": u.initials,
                    "avatar_color": u.profile.avatar_color if hasattr(u, "profile") else "#4F46E5",
                    "job_title": u.job_title,
                    "assigned": 0,
                    "completed": 0,
                    "pending": 0,
                    "overdue": 0,
                    "estimated_hours": 0.0,
                }
            m = member_map[u.id]
            m["assigned"] += 1
            m["estimated_hours"] = round(m["estimated_hours"] + float(t.estimated_hours or 0), 1)
            if t.status == "completed":
                m["completed"] += 1
            else:
                m["pending"] += 1
                if t.due_date and t.due_date < today:
                    m["overdue"] += 1

        # Project progress comparison
        project_progress = []
        for p in projects:
            pt = tasks_qs.filter(project=p).count()
            pc = tasks_qs.filter(project=p, status="completed").count()
            po = tasks_qs.filter(project=p, due_date__lt=today).exclude(status="completed").count()
            project_progress.append({
                "id": p.id,
                "name": p.name,
                "key": p.key,
                "color": p.color,
                "total": pt,
                "completed": pc,
                "overdue": po,
                "percentage": round((pc / pt) * 100) if pt else 0,
            })

        return Response({
            "summary": {
                "total_tasks": total,
                "completed_tasks": completed,
                "pending_tasks": pending,
                "overdue_tasks": overdue,
                "completion_rate": round((completed / total) * 100) if total else 0,
            },
            "by_status": {
                "backlog": status_counts.get("backlog", 0),
                "todo": status_counts.get("todo", 0),
                "in_progress": status_counts.get("in_progress", 0),
                "in_review": status_counts.get("in_review", 0),
                "completed": status_counts.get("completed", 0),
            },
            "by_priority": {
                "low": priority_counts.get("low", 0),
                "medium": priority_counts.get("medium", 0),
                "high": priority_counts.get("high", 0),
                "critical": priority_counts.get("critical", 0),
            },
            "completion_trend": trend,
            "team_workload": sorted(member_map.values(), key=lambda x: (-x["assigned"], x["display_name"])),
            "project_progress": project_progress,
        })


class TeamWorkloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects = accessible_projects_qs(request.user)
        project_id = request.query_params.get("project")
        if project_id:
            projects = projects.filter(pk=project_id)
        today = timezone.localdate()

        memberships = ProjectMember.objects.filter(project__in=projects).select_related("user", "user__profile", "project")
        user_map = {}
        for pm in memberships:
            u = pm.user
            if u.id not in user_map:
                user_map[u.id] = {
                    "id": u.id,
                    "username": u.username,
                    "display_name": u.display_name,
                    "initials": u.initials,
                    "email": u.email,
                    "job_title": u.job_title,
                    "department": u.department,
                    "avatar_color": u.profile.avatar_color if hasattr(u, "profile") else "#4F46E5",
                    "last_seen_at": u.last_seen_at.isoformat() if u.last_seen_at else None,
                    "roles": [],
                    "projects": [],
                    "assigned": 0,
                    "completed": 0,
                    "pending": 0,
                    "overdue": 0,
                }
            if pm.project.key not in [p["key"] for p in user_map[u.id]["projects"]]:
                user_map[u.id]["projects"].append({"id": pm.project.id, "key": pm.project.key, "name": pm.project.name, "role": pm.role})
                if pm.role not in user_map[u.id]["roles"]:
                    user_map[u.id]["roles"].append(pm.role)

        for t in Task.objects.filter(project__in=projects, is_archived=False, assignee__isnull=False):
            if t.assignee_id in user_map:
                m = user_map[t.assignee_id]
                m["assigned"] += 1
                if t.status == "completed":
                    m["completed"] += 1
                else:
                    m["pending"] += 1
                    if t.due_date and t.due_date < today:
                        m["overdue"] += 1

        return Response(sorted(user_map.values(), key=lambda x: (-x["assigned"], x["display_name"])))


class AdminReportsView(APIView):
    """System-wide administrative summary report."""
    permission_classes = [IsAdminUser]

    def get(self, request):
        today = timezone.localdate()
        return Response({
            "total_users": User.objects.count(),
            "active_users": User.objects.filter(is_active=True).count(),
            "total_workspaces": Workspace.objects.count(),
            "total_projects": Project.objects.count(),
            "private_projects": Project.objects.filter(is_private=True).count(),
            "total_tasks": Task.objects.count(),
            "completed_tasks": Task.objects.filter(status="completed").count(),
            "overdue_tasks": Task.objects.filter(due_date__lt=today).exclude(status="completed").count(),
            "total_notifications": Notification.objects.count(),
            "total_activities": ActivityLog.objects.count(),
        })
