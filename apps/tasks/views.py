"""Views for Boards, Columns, Labels, Tasks, Drag-and-Drop, Subtasks, Comments, Replies, Attachments."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.collaboration.models import Notification
from apps.collaboration.services import (
    broadcast_project_event,
    extract_mentioned_users,
    log_activity,
    notify_user,
)
from apps.core.validators import validate_attachment_file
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
    DEFAULT_COLUMNS,
)
from apps.tasks.serializers import (
    BoardSerializer,
    BoardColumnSerializer,
    TaskLabelSerializer,
    TaskSummarySerializer,
    TaskDetailSerializer,
    SubtaskSerializer,
    TaskCommentSerializer,
    CommentReplySerializer,
    TaskAttachmentSerializer,
)
from apps.tasks.smart_priority import suggest_task_priority
from apps.workspaces.models import Project
from apps.workspaces.permissions import (
    accessible_projects_qs,
    can_view_project,
    can_edit_tasks,
    can_edit_project,
    can_delete_task,
)

User = get_user_model()


class ProjectBoardsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id)
        if not can_view_project(request.user, project):
            return Response({"error": True, "message": "Access denied to this project."}, status=403)
        boards = project.boards.prefetch_related("columns")
        return Response(BoardSerializer(boards, many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id)
        if not can_edit_project(request.user, project):
            return Response({"error": True, "message": "Insufficient permissions to create a board."}, status=403)
        name = request.data.get("name", "").strip() or "New Board"
        desc = request.data.get("description", "").strip()
        board = Board.objects.create(project=project, name=name, description=desc, is_default=False)
        for col_name, col_slug, col_color, pos in DEFAULT_COLUMNS:
            BoardColumn.objects.create(
                board=board, name=col_name, slug=col_slug, status_key=col_slug, color=col_color, position=pos
            )
        log_activity(
            actor=request.user,
            project=project,
            action="board.created",
            entity_type="board",
            entity_id=board.id,
            description=f"{request.user.display_name} created board '{board.name}'.",
        )
        return Response(BoardSerializer(board, context={"request": request}).data, status=status.HTTP_201_CREATED)


class ProjectBoardDataView(APIView):
    """Returns full board structure, columns, filtered/sorted tasks, labels, and members in one call."""
    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):
        project = get_object_or_404(Project.objects.select_related("workspace"), pk=project_id)
        if not can_view_project(request.user, project):
            return Response({"error": True, "message": "Access denied to this private project."}, status=403)

        board_id = request.query_params.get("board")
        board = (
            project.boards.filter(pk=board_id).first()
            if board_id
            else (project.boards.filter(is_default=True).first() or project.boards.first())
        )
        if not board:
            board = Board.objects.create(project=project, name="Main Kanban Board", is_default=True)
            for col_name, col_slug, col_color, pos in DEFAULT_COLUMNS:
                BoardColumn.objects.create(
                    board=board, name=col_name, slug=col_slug, status_key=col_slug, color=col_color, position=pos
                )

        tasks_qs = (
            Task.objects.filter(board=board, is_archived=False)
            .select_related("project", "column", "assignee", "assignee__profile", "reporter", "reporter__profile")
            .prefetch_related("labels", "subtasks", "comments", "attachments")
        )

        # Filtering
        q = request.query_params.get("q", "").strip()
        priority = request.query_params.get("priority", "").strip()
        assignee_id = request.query_params.get("assignee", "").strip()
        label_id = request.query_params.get("label", "").strip()
        overdue_only = request.query_params.get("overdue", "").lower() in ("1", "true")
        status_filter = request.query_params.get("status", "").strip()
        sort_by = request.query_params.get("sort", "position").strip()

        if q:
            tasks_qs = tasks_qs.filter(
                Q(title__icontains=q) | Q(description__icontains=q) | Q(task_code__icontains=q)
            )
        if priority:
            tasks_qs = tasks_qs.filter(priority=priority)
        if status_filter:
            tasks_qs = tasks_qs.filter(status=status_filter)
        if assignee_id == "me":
            tasks_qs = tasks_qs.filter(assignee=request.user)
        elif assignee_id == "unassigned":
            tasks_qs = tasks_qs.filter(assignee__isnull=True)
        elif assignee_id.isdigit():
            tasks_qs = tasks_qs.filter(Q(assignee_id=int(assignee_id)) | Q(assignments__user_id=int(assignee_id))).distinct()
        if label_id.isdigit():
            tasks_qs = tasks_qs.filter(labels__id=int(label_id))
        if overdue_only:
            tasks_qs = tasks_qs.filter(due_date__lt=timezone.localdate()).exclude(status="completed")

        # Sorting
        sort_map = {
            "position": ("position", "id"),
            "due_date": (F("due_date").asc(nulls_last=True), "position"),
            "due_date_desc": (F("due_date").desc(nulls_last=True), "position"),
            "created": ("-created_at",),
            "updated": ("-updated_at",),
            "title": ("title",),
        }
        if sort_by == "priority":
            tasks_list = list(tasks_qs)
            p_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
            tasks_list.sort(key=lambda t: (p_rank.get(t.priority, 4), t.position))
        else:
            tasks_list = list(tasks_qs.order_by(*sort_map.get(sort_by, ("position", "id"))))

        columns = list(board.columns.all().order_by("position", "id"))
        labels = list(project.labels.all())
        members = [
            {
                "id": pm.user.id,
                "username": pm.user.username,
                "display_name": pm.user.display_name,
                "initials": pm.user.initials,
                "email": pm.user.email,
                "role": pm.role,
                "avatar_color": pm.user.profile.avatar_color if hasattr(pm.user, "profile") else "#4F46E5",
            }
            for pm in project.memberships.select_related("user", "user__profile")
        ]

        return Response({
            "project": {
                "id": project.id,
                "name": project.name,
                "key": project.key,
                "color": project.color,
                "priority": project.priority,
                "deadline": project.deadline.isoformat() if project.deadline else None,
                "workspace_id": project.workspace_id,
                "workspace_name": project.workspace.name,
            },
            "board": BoardSerializer(board, context={"request": request}).data,
            "columns": BoardColumnSerializer(columns, many=True).data,
            "tasks": TaskSummarySerializer(tasks_list, many=True, context={"request": request}).data,
            "labels": TaskLabelSerializer(labels, many=True).data,
            "members": members,
            "server_time": timezone.now().isoformat(),
        })


class ProjectLabelsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id)
        if not can_view_project(request.user, project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        return Response(TaskLabelSerializer(project.labels.all(), many=True).data)

    def post(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id)
        if not can_edit_tasks(request.user, project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        serializer = TaskLabelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        label, created = TaskLabel.objects.get_or_create(
            project=project,
            name=serializer.validated_data["name"].strip(),
            defaults={"color": serializer.validated_data.get("color", "#4F46E5")},
        )
        return Response(TaskLabelSerializer(label).data, status=status.HTTP_201_CREATED if created else 200)


class TaskListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projects = accessible_projects_qs(request.user)
        qs = Task.objects.filter(project__in=projects, is_archived=False).select_related(
            "project", "column", "assignee", "assignee__profile", "reporter", "reporter__profile"
        ).prefetch_related("labels", "subtasks", "comments", "attachments")

        project_id = request.query_params.get("project")
        assignee = request.query_params.get("assignee")
        status_filter = request.query_params.get("status")
        priority = request.query_params.get("priority")
        overdue = request.query_params.get("overdue")
        q = request.query_params.get("q", "").strip()

        if project_id:
            qs = qs.filter(project_id=project_id)
        if assignee == "me":
            qs = qs.filter(Q(assignee=request.user) | Q(assignments__user=request.user)).distinct()
        elif assignee and assignee.isdigit():
            qs = qs.filter(assignee_id=int(assignee))
        if status_filter:
            qs = qs.filter(status=status_filter)
        if priority:
            qs = qs.filter(priority=priority)
        if overdue in ("1", "true"):
            qs = qs.filter(due_date__lt=timezone.localdate()).exclude(status="completed")
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(task_code__icontains=q))

        limit = min(int(request.query_params.get("limit", 100)), 200)
        return Response(TaskSummarySerializer(qs.order_by("-updated_at")[:limit], many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request):
        project_id = request.data.get("project")
        project = get_object_or_404(Project.objects.select_for_update(), pk=project_id)
        if not can_edit_tasks(request.user, project):
            return Response({"error": True, "message": "You do not have permission to create tasks in this project."}, status=403)

        board = (
            project.boards.filter(pk=request.data.get("board")).first()
            if request.data.get("board")
            else (project.boards.filter(is_default=True).first() or project.boards.first())
        )
        column = None
        if request.data.get("column"):
            column = BoardColumn.objects.filter(pk=request.data.get("column"), board=board).first()
        if not column and request.data.get("status"):
            column = BoardColumn.objects.filter(board=board, status_key=request.data.get("status")).first()
        if not column:
            column = board.columns.order_by("position").first()

        project.task_counter += 1
        project.save(update_fields=["task_counter", "updated_at"])
        task_code = f"{project.key}-{project.task_counter}"

        max_pos = Task.objects.filter(column=column).count()
        assignee_id = request.data.get("assignee") or None
        assignee = User.objects.filter(pk=assignee_id).first() if assignee_id else None

        status_val = column.status_key
        completion_pct = int(request.data.get("completion_percentage") or (100 if status_val == "completed" else 0))

        raw_due = request.data.get("due_date") or None
        parsed_due = parse_date(raw_due) if isinstance(raw_due, str) else raw_due

        task = Task.objects.create(
            project=project,
            board=board,
            column=column,
            task_code=task_code,
            title=request.data.get("title", "").strip(),
            description=request.data.get("description", "").strip(),
            assignee=assignee,
            reporter=request.user,
            priority=request.data.get("priority", Task.Priority.MEDIUM),
            status=status_val,
            position=max_pos,
            due_date=parsed_due,
            estimated_hours=request.data.get("estimated_hours") or 0,
            completion_percentage=max(0, min(100, completion_pct)),
            completed_at=timezone.now() if status_val == "completed" else None,
        )

        if not task.title:
            raise ValueError("Task title is required.")

        label_ids = request.data.get("labels") or []
        if isinstance(label_ids, list) and label_ids:
            valid_labels = TaskLabel.objects.filter(project=project, id__in=label_ids)
            task.labels.set(valid_labels)

        if assignee:
            TaskAssignment.objects.get_or_create(
                task=task, user=assignee, defaults={"assigned_by": request.user}
            )
            notify_user(
                recipient=assignee,
                actor=request.user,
                notification_type=Notification.Type.TASK_ASSIGNED,
                title=f"Assigned {task.task_code}",
                message=f"{request.user.display_name} assigned you '{task.title}' in {project.name}.",
                project=project,
                task=task,
                action_url=f"/projects/{project.id}/board/?task={task.id}",
            )

        serialized = TaskDetailSerializer(task, context={"request": request}).data
        log_activity(
            actor=request.user,
            project=project,
            task=task,
            action="task.created",
            entity_type="task",
            entity_id=task.id,
            description=f"{request.user.display_name} created {task.task_code}: '{task.title}'.",
        )
        broadcast_project_event(project.id, "task.created", serialized)
        return Response(serialized, status=status.HTTP_201_CREATED)


class TaskDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        task = get_object_or_404(
            Task.objects.select_related("project", "board", "column", "assignee", "assignee__profile", "reporter", "reporter__profile")
            .prefetch_related("labels", "subtasks", "comments__author", "comments__author__profile", "comments__replies__author", "comments__replies__author__profile", "comments__attachments", "attachments__uploaded_by", "assignments__user"),
            pk=pk,
        )
        if not can_view_project(request.user, task.project):
            return Response({"error": True, "message": "Access denied to this task."}, status=403)
        return Response(TaskDetailSerializer(task, context={"request": request}).data)

    @transaction.atomic
    def patch(self, request, pk):
        task = get_object_or_404(Task.objects.select_related("project", "board", "column", "assignee"), pk=pk)
        if not can_edit_tasks(request.user, task.project):
            return Response({"error": True, "message": "You do not have permission to modify this task."}, status=403)

        old_status = task.status
        old_assignee_id = task.assignee_id
        old_priority = task.priority
        data = request.data

        if "title" in data and str(data["title"]).strip():
            task.title = str(data["title"]).strip()
        if "description" in data:
            task.description = str(data["description"]).strip()
        if "priority" in data and data["priority"] in Task.Priority.values:
            task.priority = data["priority"]
        if "due_date" in data:
            raw_due = data["due_date"] or None
            task.due_date = parse_date(raw_due) if isinstance(raw_due, str) else raw_due
        if "estimated_hours" in data:
            task.estimated_hours = data["estimated_hours"] or 0
        if "actual_hours" in data:
            task.actual_hours = data["actual_hours"] or 0
        if "completion_percentage" in data:
            task.completion_percentage = max(0, min(100, int(data["completion_percentage"] or 0)))

        if "column" in data and data["column"]:
            new_col = BoardColumn.objects.filter(pk=data["column"], board=task.board).first()
            if new_col:
                task.column = new_col
                task.status = new_col.status_key
        elif "status" in data and data["status"] in Task.Status.values:
            new_col = BoardColumn.objects.filter(board=task.board, status_key=data["status"]).first()
            if new_col:
                task.column = new_col
            task.status = data["status"]

        if task.status == Task.Status.COMPLETED and old_status != Task.Status.COMPLETED:
            task.completed_at = timezone.now()
            task.completion_percentage = 100
        elif task.status != Task.Status.COMPLETED and old_status == Task.Status.COMPLETED:
            task.completed_at = None

        if "assignee" in data:
            new_assignee_id = data["assignee"] or None
            task.assignee = User.objects.filter(pk=new_assignee_id).first() if new_assignee_id else None

        task.save()

        if "labels" in data and isinstance(data["labels"], list):
            task.labels.set(TaskLabel.objects.filter(project=task.project, id__in=data["labels"]))

        # Notifications & Activity logs
        changes = []
        if task.status != old_status:
            changes.append(f"moved from {old_status.replace('_', ' ')} to {task.status.replace('_', ' ')}")
            notif_type = Notification.Type.TASK_COMPLETED if task.status == Task.Status.COMPLETED else Notification.Type.STATUS_CHANGE
            notif_title = f"{task.task_code} completed" if task.status == Task.Status.COMPLETED else f"{task.task_code} status changed"
            for recipient in {task.assignee, task.reporter}:
                if recipient:
                    notify_user(
                        recipient=recipient,
                        actor=request.user,
                        notification_type=notif_type,
                        title=notif_title,
                        message=f"{request.user.display_name} moved '{task.title}' to {task.get_status_display()}.",
                        project=task.project,
                        task=task,
                        action_url=f"/projects/{task.project_id}/board/?task={task.id}",
                    )

        if task.assignee_id != old_assignee_id and task.assignee:
            TaskAssignment.objects.get_or_create(
                task=task, user=task.assignee, defaults={"assigned_by": request.user}
            )
            changes.append(f"assigned to {task.assignee.display_name}")
            notify_user(
                recipient=task.assignee,
                actor=request.user,
                notification_type=Notification.Type.TASK_ASSIGNED,
                title=f"Assigned {task.task_code}",
                message=f"{request.user.display_name} assigned '{task.title}' to you.",
                project=task.project,
                task=task,
                action_url=f"/projects/{task.project_id}/board/?task={task.id}",
            )

        if task.priority != old_priority:
            changes.append(f"priority set to {task.priority}")

        desc = (
            f"{request.user.display_name} updated {task.task_code}: " + ", ".join(changes) + "."
            if changes
            else f"{request.user.display_name} updated {task.task_code}: '{task.title}'."
        )
        log_activity(
            actor=request.user,
            project=task.project,
            task=task,
            action="task.completed" if task.status == "completed" and old_status != "completed" else "task.updated",
            entity_type="task",
            entity_id=task.id,
            description=desc,
        )
        serialized = TaskDetailSerializer(task, context={"request": request}).data
        broadcast_project_event(task.project_id, "task.updated", serialized)
        return Response(serialized)

    @transaction.atomic
    def delete(self, request, pk):
        task = get_object_or_404(Task.objects.select_related("project"), pk=pk)
        if not can_delete_task(request.user, task):
            return Response({"error": True, "message": "Only managers, admins, owners, or the task reporter can delete this task."}, status=403)
        project_id = task.project_id
        task_id = task.id
        code = task.task_code
        title = task.title
        project = task.project
        task.delete()
        log_activity(
            actor=request.user,
            project=project,
            action="task.deleted",
            entity_type="task",
            entity_id=task_id,
            description=f"{request.user.display_name} deleted task {code}: '{title}'.",
        )
        broadcast_project_event(project_id, "task.deleted", {"id": task_id, "task_code": code, "project_id": project_id})
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskMoveView(APIView):
    """Persist drag-and-drop card move & ordering inside a single DB transaction."""
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        task = get_object_or_404(Task.objects.select_related("project", "board", "column"), pk=pk)
        if not can_edit_tasks(request.user, task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)

        target_col_id = request.data.get("column_id")
        target_pos = max(0, int(request.data.get("position", 0)))
        target_col = get_object_or_404(BoardColumn, pk=target_col_id, board=task.board)

        old_col = task.column
        old_status = task.status

        # Remove from old column sequence if moved across columns
        if old_col.id != target_col.id:
            old_siblings = list(
                Task.objects.filter(column=old_col, is_archived=False)
                .exclude(pk=task.pk)
                .order_by("position", "id")
            )
            for idx, sib in enumerate(old_siblings):
                if sib.position != idx:
                    sib.position = idx
                    sib.save(update_fields=["position"])

        # Reorder target column sequence cleanly
        target_siblings = list(
            Task.objects.filter(column=target_col, is_archived=False)
            .exclude(pk=task.pk)
            .order_by("position", "id")
        )
        insert_idx = min(target_pos, len(target_siblings))
        target_siblings.insert(insert_idx, task)

        task.column = target_col
        task.status = target_col.status_key
        if task.status == Task.Status.COMPLETED and old_status != Task.Status.COMPLETED:
            task.completed_at = timezone.now()
            task.completion_percentage = 100
        elif task.status != Task.Status.COMPLETED and old_status == Task.Status.COMPLETED:
            task.completed_at = None

        for idx, sib in enumerate(target_siblings):
            if sib.pk == task.pk:
                task.position = idx
                task.save(update_fields=["column", "status", "position", "completed_at", "completion_percentage", "updated_at"])
            elif sib.position != idx:
                sib.position = idx
                sib.save(update_fields=["position"])

        if old_col.id != target_col.id:
            log_activity(
                actor=request.user,
                project=task.project,
                task=task,
                action="task.moved",
                entity_type="task",
                entity_id=task.id,
                description=f"{request.user.display_name} moved {task.task_code} from '{old_col.name}' to '{target_col.name}'.",
            )
            notif_type = Notification.Type.TASK_COMPLETED if task.status == "completed" else Notification.Type.STATUS_CHANGE
            for recipient in {task.assignee, task.reporter}:
                if recipient:
                    notify_user(
                        recipient=recipient,
                        actor=request.user,
                        notification_type=notif_type,
                        title=f"{task.task_code} moved to {target_col.name}",
                        message=f"{request.user.display_name} moved '{task.title}' to {target_col.name}.",
                        project=task.project,
                        task=task,
                        action_url=f"/projects/{task.project_id}/board/?task={task.id}",
                    )

        serialized = TaskSummarySerializer(task, context={"request": request}).data
        broadcast_project_event(
            task.project_id,
            "task.moved",
            {
                "task": serialized,
                "from_column_id": old_col.id,
                "to_column_id": target_col.id,
                "position": task.position,
                "actor_id": request.user.id,
            },
        )
        return Response(serialized)


class TaskSmartPriorityView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        task = get_object_or_404(Task.objects.select_related("project"), pk=pk)
        if not can_view_project(request.user, task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        return Response(suggest_task_priority(task))

    def post(self, request, pk):
        """Apply the smart priority recommendation to the task."""
        task = get_object_or_404(Task.objects.select_related("project"), pk=pk)
        if not can_edit_tasks(request.user, task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        suggestion = suggest_task_priority(task)
        task.priority = suggestion["suggested_priority"]
        task.save(update_fields=["priority", "updated_at"])
        log_activity(
            actor=request.user,
            project=task.project,
            task=task,
            action="task.priority_smart_applied",
            entity_type="task",
            entity_id=task.id,
            description=f"{request.user.display_name} applied Smart Priority ({task.priority}) to {task.task_code}.",
        )
        serialized = TaskSummarySerializer(task, context={"request": request}).data
        broadcast_project_event(task.project_id, "task.updated", serialized)
        return Response({"task": serialized, "suggestion": suggestion})


class SubtaskListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task.objects.select_related("project"), pk=task_id)
        if not can_edit_tasks(request.user, task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        title = request.data.get("title", "").strip()
        if not title:
            return Response({"error": True, "message": "Subtask title is required."}, status=400)
        subtask = Subtask.objects.create(
            task=task,
            title=title,
            position=task.subtasks.count(),
            due_date=request.data.get("due_date") or None,
        )
        task.recalculate_completion_from_subtasks()
        broadcast_project_event(task.project_id, "task.updated", TaskSummarySerializer(task, context={"request": request}).data)
        return Response(
            {"subtask": SubtaskSerializer(subtask, context={"request": request}).data, "completion_percentage": task.completion_percentage},
            status=status.HTTP_201_CREATED,
        )


class SubtaskDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        subtask = get_object_or_404(Subtask.objects.select_related("task__project"), pk=pk)
        if not can_edit_tasks(request.user, subtask.task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        if "title" in request.data and str(request.data["title"]).strip():
            subtask.title = str(request.data["title"]).strip()
        if "is_completed" in request.data:
            done = bool(request.data["is_completed"])
            subtask.is_completed = done
            subtask.completed_at = timezone.now() if done else None
        subtask.save()
        subtask.task.recalculate_completion_from_subtasks()
        broadcast_project_event(subtask.task.project_id, "task.updated", TaskSummarySerializer(subtask.task, context={"request": request}).data)
        return Response({
            "subtask": SubtaskSerializer(subtask, context={"request": request}).data,
            "completion_percentage": subtask.task.completion_percentage,
        })

    def delete(self, request, pk):
        subtask = get_object_or_404(Subtask.objects.select_related("task__project"), pk=pk)
        if not can_edit_tasks(request.user, subtask.task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        task = subtask.task
        subtask.delete()
        task.recalculate_completion_from_subtasks()
        return Response({"completion_percentage": task.completion_percentage})


class TaskCommentListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, task_id):
        task = get_object_or_404(Task.objects.select_related("project"), pk=task_id)
        if not can_view_project(request.user, task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        comments = task.comments.select_related("author", "author__profile").prefetch_related("replies__author", "replies__author__profile", "attachments")
        return Response(TaskCommentSerializer(comments, many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request, task_id):
        task = get_object_or_404(Task.objects.select_related("project", "assignee", "reporter"), pk=task_id)
        if not can_edit_tasks(request.user, task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        content = request.data.get("content", "").strip()
        if not content:
            return Response({"error": True, "message": "Comment content cannot be empty."}, status=400)

        comment = TaskComment.objects.create(task=task, author=request.user, content=content)

        # Optional inline file attachment
        upload = request.FILES.get("attachment")
        if upload:
            try:
                validate_attachment_file(upload)
            except Exception as exc:
                return Response({"error": True, "message": str(exc)}, status=400)
            TaskAttachment.objects.create(
                task=task,
                comment=comment,
                uploaded_by=request.user,
                file=upload,
                original_filename=upload.name,
                file_size=upload.size,
                content_type=getattr(upload, "content_type", ""),
            )

        # Process @mentions
        mentioned = extract_mentioned_users(content, task.project)
        notified_ids = set()
        for m_user in mentioned:
            notify_user(
                recipient=m_user,
                actor=request.user,
                notification_type=Notification.Type.MENTION,
                title=f"Mentioned in {task.task_code}",
                message=f"{request.user.display_name} mentioned you on '{task.title}': {content[:140]}",
                project=task.project,
                task=task,
                action_url=f"/projects/{task.project_id}/board/?task={task.id}",
            )
            notified_ids.add(m_user.id)

        # Notify assignee & reporter
        for recipient in {task.assignee, task.reporter}:
            if recipient and recipient.id not in notified_ids:
                notify_user(
                    recipient=recipient,
                    actor=request.user,
                    notification_type=Notification.Type.COMMENT,
                    title=f"New comment on {task.task_code}",
                    message=f"{request.user.display_name}: {content[:140]}",
                    project=task.project,
                    task=task,
                    action_url=f"/projects/{task.project_id}/board/?task={task.id}",
                )

        serialized = TaskCommentSerializer(comment, context={"request": request}).data
        log_activity(
            actor=request.user,
            project=task.project,
            task=task,
            action="comment.created",
            entity_type="comment",
            entity_id=comment.id,
            description=f"{request.user.display_name} commented on {task.task_code}.",
        )
        broadcast_project_event(
            task.project_id,
            "comment.created",
            {"task_id": task.id, "comment": serialized},
        )
        return Response(serialized, status=status.HTTP_201_CREATED)


class TaskCommentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        comment = get_object_or_404(TaskComment.objects.select_related("task__project", "author"), pk=pk)
        if not can_view_project(request.user, comment.task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        if comment.author_id != request.user.id and not request.user.is_superuser:
            return Response({"error": True, "message": "You can only edit your own comments."}, status=403)
        content = request.data.get("content", "").strip()
        if not content:
            return Response({"error": True, "message": "Comment cannot be empty."}, status=400)
        comment.content = content
        comment.is_edited = True
        comment.edited_at = timezone.now()
        comment.save(update_fields=["content", "is_edited", "edited_at", "updated_at"])
        serialized = TaskCommentSerializer(comment, context={"request": request}).data
        broadcast_project_event(
            comment.task.project_id,
            "comment.updated",
            {"task_id": comment.task_id, "comment": serialized},
        )
        return Response(serialized)

    def delete(self, request, pk):
        comment = get_object_or_404(TaskComment.objects.select_related("task__project"), pk=pk)
        if not can_view_project(request.user, comment.task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        if comment.author_id != request.user.id and not request.user.is_superuser:
            return Response({"error": True, "message": "You can only delete your own comments."}, status=403)
        project_id = comment.task.project_id
        task_id = comment.task_id
        comment_id = comment.id
        comment.delete()
        broadcast_project_event(
            project_id,
            "comment.deleted",
            {"task_id": task_id, "comment_id": comment_id},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommentReplyCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, comment_id):
        comment = get_object_or_404(TaskComment.objects.select_related("task__project", "author"), pk=comment_id)
        if not can_edit_tasks(request.user, comment.task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        content = request.data.get("content", "").strip()
        if not content:
            return Response({"error": True, "message": "Reply cannot be empty."}, status=400)
        reply = CommentReply.objects.create(comment=comment, author=request.user, content=content)
        notify_user(
            recipient=comment.author,
            actor=request.user,
            notification_type=Notification.Type.COMMENT,
            title=f"Reply on {comment.task.task_code}",
            message=f"{request.user.display_name} replied: {content[:120]}",
            project=comment.task.project,
            task=comment.task,
            action_url=f"/projects/{comment.task.project_id}/board/?task={comment.task_id}",
        )
        serialized = CommentReplySerializer(reply, context={"request": request}).data
        broadcast_project_event(
            comment.task.project_id,
            "comment.reply_created",
            {"task_id": comment.task_id, "comment_id": comment.id, "reply": serialized},
        )
        return Response(serialized, status=status.HTTP_201_CREATED)


class CommentReplyDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        reply = get_object_or_404(CommentReply.objects.select_related("comment__task__project"), pk=pk)
        if reply.author_id != request.user.id and not request.user.is_superuser:
            return Response({"error": True, "message": "You can only edit your own replies."}, status=403)
        content = request.data.get("content", "").strip()
        if not content:
            return Response({"error": True, "message": "Reply cannot be empty."}, status=400)
        reply.content = content
        reply.is_edited = True
        reply.edited_at = timezone.now()
        reply.save(update_fields=["content", "is_edited", "edited_at", "updated_at"])
        return Response(CommentReplySerializer(reply, context={"request": request}).data)

    def delete(self, request, pk):
        reply = get_object_or_404(CommentReply.objects.select_related("comment__task__project"), pk=pk)
        if reply.author_id != request.user.id and not request.user.is_superuser:
            return Response({"error": True, "message": "You can only delete your own replies."}, status=403)
        reply.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskAttachmentUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task.objects.select_related("project"), pk=task_id)
        if not can_edit_tasks(request.user, task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        upload = request.FILES.get("file")
        if not upload:
            return Response({"error": True, "message": "No file attached."}, status=400)
        try:
            validate_attachment_file(upload)
        except Exception as exc:
            return Response({"error": True, "message": str(exc)}, status=400)
        att = TaskAttachment.objects.create(
            task=task,
            uploaded_by=request.user,
            file=upload,
            original_filename=upload.name,
            file_size=upload.size,
            content_type=getattr(upload, "content_type", ""),
        )
        log_activity(
            actor=request.user,
            project=task.project,
            task=task,
            action="attachment.uploaded",
            entity_type="attachment",
            entity_id=att.id,
            description=f"{request.user.display_name} attached '{att.original_filename}' to {task.task_code}.",
        )
        return Response(TaskAttachmentSerializer(att, context={"request": request}).data, status=status.HTTP_201_CREATED)


class TaskAttachmentDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        att = get_object_or_404(TaskAttachment.objects.select_related("task__project"), pk=pk)
        if not can_edit_tasks(request.user, att.task.project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        if att.uploaded_by_id != request.user.id and not can_edit_project(request.user, att.task.project):
            return Response({"error": True, "message": "Insufficient permissions to delete this attachment."}, status=403)
        att.file.delete(save=False)
        att.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
