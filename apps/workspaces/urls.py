from django.urls import path
from apps.workspaces import views

urlpatterns = [
    path("templates/", views.ProjectTemplatesView.as_view(), name="project-templates"),
    path("workspaces/", views.WorkspaceListCreateView.as_view(), name="workspace-list"),
    path("workspaces/<int:pk>/", views.WorkspaceDetailView.as_view(), name="workspace-detail"),
    path("workspaces/<int:pk>/members/", views.WorkspaceMembersView.as_view(), name="workspace-members"),
    path("projects/", views.ProjectListCreateView.as_view(), name="project-list"),
    path("projects/<int:pk>/", views.ProjectDetailView.as_view(), name="project-detail"),
    path("projects/<int:pk>/members/", views.ProjectMembersView.as_view(), name="project-members"),
    path("projects/<int:pk>/members/<int:member_id>/", views.ProjectMemberDetailView.as_view(), name="project-member-detail"),
    path("projects/<int:pk>/invite/", views.ProjectInviteView.as_view(), name="project-invite"),
    path("invitations/", views.MyInvitationsView.as_view(), name="my-invitations"),
    path("invitations/<int:pk>/respond/", views.RespondInvitationView.as_view(), name="respond-invitation"),
]
