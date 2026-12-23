"""Views for Workspaces, Projects, Members, Roles, Invitations, and Templates."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.collaboration.models import Notification
from apps.collaboration.services import log_activity, notify_user
from apps.tasks.models import Board, BoardColumn, DEFAULT_COLUMNS
from apps.workspaces.models import (
    Workspace,
    WorkspaceMember,
    Project,
    ProjectMember,
    ProjectInvitation,
    RoleChoices,
)
from apps.workspaces.permissions import (
    accessible_workspaces_qs,
    accessible_projects_qs,
    can_view_workspace,
    can_manage_workspace,
    can_view_project,
    can_edit_project,
    can_manage_project_members,
    can_delete_project,
    get_workspace_role,
)
from apps.workspaces.serializers import (
    WorkspaceSerializer,
    WorkspaceMemberSerializer,
    ProjectSerializer,
    ProjectMemberSerializer,
    ProjectInvitationSerializer,
    InviteMemberSerializer,
)
from apps.workspaces.templates_data import list_template_summaries, apply_project_template

User = get_user_model()


class ProjectTemplatesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(list_template_summaries())


class WorkspaceListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = accessible_workspaces_qs(request.user).select_related("owner")
        return Response(WorkspaceSerializer(qs, many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request):
        serializer = WorkspaceSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        ws = serializer.save(owner=request.user)
        WorkspaceMember.objects.get_or_create(
            workspace=ws, user=request.user, defaults={"role": RoleChoices.OWNER}
        )
        log_activity(
            actor=request.user,
            workspace=ws,
            action="workspace.created",
            entity_type="workspace",
            entity_id=ws.id,
            description=f"{request.user.display_name} created workspace '{ws.name}'.",
        )
        return Response(
            WorkspaceSerializer(ws, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class WorkspaceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        ws = get_object_or_404(Workspace, pk=pk, is_active=True)
        if not can_view_workspace(request.user, ws):
            return Response({"error": True, "message": "You do not have access to this workspace."}, status=403)
        data = WorkspaceSerializer(ws, context={"request": request}).data
        data["members"] = WorkspaceMemberSerializer(
            ws.memberships.select_related("user", "user__profile"),
            many=True,
            context={"request": request},
        ).data
        projects = accessible_projects_qs(request.user, workspace_id=ws.id)
        data["projects"] = ProjectSerializer(projects, many=True, context={"request": request}).data
        return Response(data)

    def patch(self, request, pk):
        ws = get_object_or_404(Workspace, pk=pk, is_active=True)
        if not can_manage_workspace(request.user, ws):
            return Response({"error": True, "message": "Insufficient permissions to edit this workspace."}, status=403)
        serializer = WorkspaceSerializer(ws, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_activity(
            actor=request.user,
            workspace=ws,
            action="workspace.updated",
            entity_type="workspace",
            entity_id=ws.id,
            description=f"{request.user.display_name} updated workspace '{ws.name}'.",
        )
        return Response(WorkspaceSerializer(ws, context={"request": request}).data)

    def delete(self, request, pk):
        ws = get_object_or_404(Workspace, pk=pk, is_active=True)
        if get_workspace_role(request.user, ws) != RoleChoices.OWNER and not request.user.is_superuser:
            return Response({"error": True, "message": "Only the workspace owner can delete this workspace."}, status=403)
        ws.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceMembersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        ws = get_object_or_404(Workspace, pk=pk, is_active=True)
        if not can_view_workspace(request.user, ws):
            return Response({"error": True, "message": "Access denied."}, status=403)
        members = ws.memberships.select_related("user", "user__profile")
        return Response(WorkspaceMemberSerializer(members, many=True, context={"request": request}).data)

    def post(self, request, pk):
        ws = get_object_or_404(Workspace, pk=pk, is_active=True)
        if not can_manage_workspace(request.user, ws):
            return Response({"error": True, "message": "Insufficient permissions."}, status=403)
        email = request.data.get("email", "").strip().lower()
        user_id = request.data.get("user_id")
        role = request.data.get("role", RoleChoices.MEMBER)
        if role not in RoleChoices.values:
            return Response({"error": True, "message": "Invalid role."}, status=400)
        if role == RoleChoices.OWNER and get_workspace_role(request.user, ws) != RoleChoices.OWNER:
            return Response({"error": True, "message": "Only owners can assign the owner role."}, status=403)
        user = User.objects.filter(pk=user_id).first() if user_id else User.objects.filter(email__iexact=email).first()
        if not user:
            return Response({"error": True, "message": "User not found. Ask them to register first."}, status=404)
        member, created = WorkspaceMember.objects.get_or_create(
            workspace=ws, user=user, defaults={"role": role}
        )
        if not created:
            member.role = role
            member.save(update_fields=["role"])
        log_activity(
            actor=request.user,
            workspace=ws,
            action="workspace.member_added",
            entity_type="workspace",
            entity_id=ws.id,
            description=f"{request.user.display_name} added {user.display_name} as {member.get_role_display()} in '{ws.name}'.",
        )
        return Response(
            WorkspaceMemberSerializer(member, context={"request": request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ProjectListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        workspace_id = request.query_params.get("workspace")
        status_filter = request.query_params.get("status")
        q = request.query_params.get("q", "").strip()
        qs = accessible_projects_qs(request.user, workspace_id=workspace_id)
        if status_filter:
            qs = qs.filter(status=status_filter)
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(key__icontains=q) | Q(description__icontains=q))
        return Response(ProjectSerializer(qs, many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request):
        workspace_id = request.data.get("workspace")
        ws = get_object_or_404(Workspace, pk=workspace_id, is_active=True)
        if not can_view_workspace(request.user, ws):
            return Response({"error": True, "message": "You must belong to this workspace to create a project."}, status=403)
        data = request.data.copy()
        # Generate unique key inside workspace if not provided or colliding
        raw_key = data.get("key", "").strip().upper()
        if not raw_key:
            base = "".join(ch for ch in (data.get("name", "PRJ").upper()) if ch.isalpha())[:3] or "PRJ"
            raw_key = base
        candidate = raw_key[:10]
        suffix = 1
        while Project.objects.filter(workspace=ws, key=candidate).exists():
            suffix += 1
            candidate = f"{raw_key[:7]}{suffix}"
        data["key"] = candidate

        serializer = ProjectSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        project = serializer.save(created_by=request.user)
        ProjectMember.objects.create(
            project=project,
            user=request.user,
            role=RoleChoices.OWNER if get_workspace_role(request.user, ws) == RoleChoices.OWNER else RoleChoices.ADMIN,
            added_by=request.user,
        )
        # Create default Kanban board & 5 mandatory columns
        board = Board.objects.create(
            project=project,
            name="Main Kanban Board",
            description=f"Default workflow board for {project.name}.",
            is_default=True,
        )
        for col_name, col_slug, col_color, pos in DEFAULT_COLUMNS:
            BoardColumn.objects.create(
                board=board,
                name=col_name,
                slug=col_slug,
                status_key=col_slug,
                color=col_color,
                position=pos,
            )
        # Apply reusable template if requested
        if project.template_type and project.template_type != Project.TemplateType.BLANK:
            apply_project_template(project, board, request.user, project.template_type)

        log_activity(
            actor=request.user,
            project=project,
            action="project.created",
            entity_type="project",
            entity_id=project.id,
            description=f"{request.user.display_name} created project '{project.name}' ({project.key}).",
        )
        return Response(
            ProjectSerializer(project, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        project = get_object_or_404(Project.objects.select_related("workspace", "created_by"), pk=pk)
        if not can_view_project(request.user, project):
            return Response({"error": True, "message": "You do not have access to this private project."}, status=403)
        data = ProjectSerializer(project, context={"request": request}).data
        data["members"] = ProjectMemberSerializer(
            project.memberships.select_related("user", "user__profile", "added_by"),
            many=True,
            context={"request": request},
        ).data
        data["invitations"] = ProjectInvitationSerializer(
            project.invitations.filter(status=ProjectInvitation.Status.PENDING).select_related("inviter", "invited_user"),
            many=True,
            context={"request": request},
        ).data
        return Response(data)

    def patch(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        if not can_edit_project(request.user, project):
            return Response({"error": True, "message": "You need manager, admin, or owner role to edit this project."}, status=403)
        serializer = ProjectSerializer(project, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_activity(
            actor=request.user,
            project=project,
            action="project.updated",
            entity_type="project",
            entity_id=project.id,
            description=f"{request.user.display_name} updated project '{project.name}'.",
        )
        # Notify members on meaningful project updates
        for pm in project.memberships.select_related("user").exclude(user=request.user):
            notify_user(
                recipient=pm.user,
                actor=request.user,
                notification_type=Notification.Type.PROJECT_UPDATE,
                title=f"Project updated: {project.key}",
                message=f"{request.user.display_name} updated details for '{project.name}'.",
                project=project,
                action_url=f"/projects/{project.id}/",
            )
        return Response(ProjectSerializer(project, context={"request": request}).data)

    def delete(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        if not can_delete_project(request.user, project):
            return Response({"error": True, "message": "Only project administrators or workspace owners can delete projects."}, status=403)
        project.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectMembersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        if not can_view_project(request.user, project):
            return Response({"error": True, "message": "Access denied."}, status=403)
        members = project.memberships.select_related("user", "user__profile", "added_by")
        return Response(ProjectMemberSerializer(members, many=True, context={"request": request}).data)

    def post(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        if not can_manage_project_members(request.user, project):
            return Response({"error": True, "message": "Only administrators or owners can add project members."}, status=403)
        user_id = request.data.get("user_id")
        email = request.data.get("email", "").strip().lower()
        role = request.data.get("role", RoleChoices.MEMBER)
        if role not in RoleChoices.values:
            return Response({"error": True, "message": "Invalid project role."}, status=400)
        user = User.objects.filter(pk=user_id).first() if user_id else User.objects.filter(email__iexact=email).first()
        if not user:
            return Response({"error": True, "message": "User not found."}, status=404)
        WorkspaceMember.objects.get_or_create(
            workspace=project.workspace, user=user, defaults={"role": RoleChoices.MEMBER}
        )
        pm, created = ProjectMember.objects.get_or_create(
            project=project,
            user=user,
            defaults={"role": role, "added_by": request.user},
        )
        if not created:
            pm.role = role
            pm.save(update_fields=["role"])
        log_activity(
            actor=request.user,
            project=project,
            action="member.added",
            entity_type="member",
            entity_id=pm.id,
            description=f"{request.user.display_name} added {user.display_name} to {project.key} as {pm.get_role_display()}.",
        )
        notify_user(
            recipient=user,
            actor=request.user,
            notification_type=Notification.Type.INVITATION,
            title=f"Added to project {project.name}",
            message=f"{request.user.display_name} added you to '{project.name}' as {pm.get_role_display()}.",
            project=project,
            action_url=f"/projects/{project.id}/board/",
        )
        return Response(
            ProjectMemberSerializer(pm, context={"request": request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ProjectMemberDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk, member_id):
        project = get_object_or_404(Project, pk=pk)
        if not can_manage_project_members(request.user, project):
            return Response({"error": True, "message": "Insufficient permissions to update roles."}, status=403)
        pm = get_object_or_404(ProjectMember, pk=member_id, project=project)
        role = request.data.get("role")
        if role not in RoleChoices.values:
            return Response({"error": True, "message": "Invalid role."}, status=400)
        pm.role = role
        pm.save(update_fields=["role"])
        log_activity(
            actor=request.user,
            project=project,
            action="member.role_changed",
            entity_type="member",
            entity_id=pm.id,
            description=f"{request.user.display_name} changed {pm.user.display_name}'s role to {pm.get_role_display()}.",
        )
        return Response(ProjectMemberSerializer(pm, context={"request": request}).data)

    def delete(self, request, pk, member_id):
        project = get_object_or_404(Project, pk=pk)
        if not can_manage_project_members(request.user, project):
            return Response({"error": True, "message": "Insufficient permissions to remove members."}, status=403)
        pm = get_object_or_404(ProjectMember, pk=member_id, project=project)
        if pm.user_id == project.workspace.owner_id:
            return Response({"error": True, "message": "Cannot remove the workspace owner from a project."}, status=400)
        removed_name = pm.user.display_name
        pm.delete()
        log_activity(
            actor=request.user,
            project=project,
            action="member.removed",
            entity_type="member",
            description=f"{request.user.display_name} removed {removed_name} from {project.key}.",
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectInviteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        if not can_manage_project_members(request.user, project):
            return Response({"error": True, "message": "Insufficient permissions to invite members."}, status=403)
        serializer = InviteMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower().strip()
        role = serializer.validated_data["role"]
        message = serializer.validated_data.get("message", "")
        existing_user = User.objects.filter(email__iexact=email).first()

        inv = ProjectInvitation.objects.create(
            project=project,
            workspace=project.workspace,
            inviter=request.user,
            email=email,
            invited_user=existing_user,
            role=role,
            message=message,
        )
        if existing_user:
            notify_user(
                recipient=existing_user,
                actor=request.user,
                notification_type=Notification.Type.INVITATION,
                title=f"Invitation to {project.name}",
                message=f"{request.user.display_name} invited you to join '{project.name}' as {inv.get_role_display()}.",
                project=project,
                action_url="/notifications/",
                metadata={"invitation_id": inv.id},
            )
        log_activity(
            actor=request.user,
            project=project,
            action="invitation.sent",
            entity_type="invitation",
            entity_id=inv.id,
            description=f"{request.user.display_name} invited {email} to {project.key} as {inv.get_role_display()}.",
        )
        return Response(
            ProjectInvitationSerializer(inv, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class MyInvitationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = ProjectInvitation.objects.filter(
            Q(invited_user=request.user) | Q(email__iexact=request.user.email),
            status=ProjectInvitation.Status.PENDING,
        ).select_related("project", "workspace", "inviter")
        return Response(ProjectInvitationSerializer(qs, many=True, context={"request": request}).data)


class RespondInvitationView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        inv = get_object_or_404(ProjectInvitation.objects.select_related("project", "workspace"), pk=pk)
        if inv.email.lower() != request.user.email.lower() and inv.invited_user_id != request.user.id:
            return Response({"error": True, "message": "This invitation is not addressed to you."}, status=403)
        if inv.status != ProjectInvitation.Status.PENDING:
            return Response({"error": True, "message": "This invitation has already been answered."}, status=400)
        if inv.is_expired:
            inv.status = ProjectInvitation.Status.EXPIRED
            inv.save(update_fields=["status"])
            return Response({"error": True, "message": "This invitation has expired."}, status=400)
        decision = request.data.get("action", "accept")
        if decision == "accept":
            inv.status = ProjectInvitation.Status.ACCEPTED
            inv.invited_user = request.user
            inv.responded_at = timezone.now()
            inv.save()
            WorkspaceMember.objects.get_or_create(
                workspace=inv.project.workspace, user=request.user, defaults={"role": RoleChoices.MEMBER}
            )
            ProjectMember.objects.get_or_create(
                project=inv.project,
                user=request.user,
                defaults={"role": inv.role, "added_by": inv.inviter},
            )
            log_activity(
                actor=request.user,
                project=inv.project,
                action="invitation.accepted",
                entity_type="invitation",
                entity_id=inv.id,
                description=f"{request.user.display_name} accepted the invitation to {inv.project.key}.",
            )
            notify_user(
                recipient=inv.inviter,
                actor=request.user,
                notification_type=Notification.Type.PROJECT_UPDATE,
                title=f"{request.user.display_name} joined {inv.project.key}",
                message=f"{request.user.display_name} accepted your invitation to '{inv.project.name}'.",
                project=inv.project,
                action_url=f"/projects/{inv.project_id}/",
            )
            return Response({"message": f"Joined project '{inv.project.name}'.", "project_id": inv.project_id})
        elif decision == "decline":
            inv.status = ProjectInvitation.Status.DECLINED
            inv.responded_at = timezone.now()
            inv.save()
            return Response({"message": "Invitation declined."})
        return Response({"error": True, "message": "Invalid action. Use 'accept' or 'decline'."}, status=400)
