"""Role-based access control (RBAC) helpers and DRF permission classes."""
from django.db.models import Q
from apps.workspaces.models import (
    Workspace,
    WorkspaceMember,
    Project,
    ProjectMember,
    RoleChoices,
    ROLE_RANK,
)


def get_workspace_role(user, workspace):
    if not user or not user.is_authenticated or not workspace:
        return None
    if user.is_superuser:
        return RoleChoices.OWNER
    if workspace.owner_id == user.id:
        return RoleChoices.OWNER
    membership = WorkspaceMember.objects.filter(workspace=workspace, user=user).first()
    return membership.role if membership else None


def get_project_role(user, project):
    if not user or not user.is_authenticated or not project:
        return None
    if user.is_superuser:
        return RoleChoices.OWNER
    ws_role = get_workspace_role(user, project.workspace)
    pm = ProjectMember.objects.filter(project=project, user=user).first()
    if pm:
        # Workspace owner always has owner privileges inside their workspace's projects
        if ws_role == RoleChoices.OWNER:
            return RoleChoices.OWNER
        return pm.role
    if ws_role == RoleChoices.OWNER:
        return RoleChoices.OWNER
    if not project.is_private and ws_role:
        return RoleChoices.MEMBER
    return None


def has_role_at_least(role, min_role):
    if not role:
        return False
    return ROLE_RANK.get(role, 0) >= ROLE_RANK.get(min_role, 99)


def can_view_workspace(user, workspace):
    return get_workspace_role(user, workspace) is not None


def can_manage_workspace(user, workspace):
    return has_role_at_least(get_workspace_role(user, workspace), RoleChoices.ADMIN)


def can_view_project(user, project):
    return get_project_role(user, project) is not None


def can_edit_project(user, project):
    return has_role_at_least(get_project_role(user, project), RoleChoices.MANAGER)


def can_manage_project_members(user, project):
    return has_role_at_least(get_project_role(user, project), RoleChoices.ADMIN)


def can_delete_project(user, project):
    return has_role_at_least(get_project_role(user, project), RoleChoices.ADMIN)


def can_edit_tasks(user, project):
    """Any project member (member, manager, admin, owner) can create/move/comment on tasks."""
    return has_role_at_least(get_project_role(user, project), RoleChoices.MEMBER)


def can_delete_task(user, task):
    role = get_project_role(user, task.project)
    if has_role_at_least(role, RoleChoices.MANAGER):
        return True
    return task.reporter_id == user.id


def accessible_workspaces_qs(user):
    if user.is_superuser:
        return Workspace.objects.filter(is_active=True)
    return Workspace.objects.filter(
        Q(owner=user) | Q(memberships__user=user),
        is_active=True,
    ).distinct()


def accessible_projects_qs(user, workspace_id=None):
    qs = Project.objects.select_related("workspace", "created_by")
    if workspace_id:
        qs = qs.filter(workspace_id=workspace_id)
    if user.is_superuser:
        return qs.distinct()
    return qs.filter(
        Q(workspace__owner=user)
        | Q(memberships__user=user)
        | Q(is_private=False, workspace__memberships__user=user)
    ).distinct()
