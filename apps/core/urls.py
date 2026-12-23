from django.urls import path
from apps.core import views

urlpatterns = [
    path("health/", views.health_view, name="health"),
    path("", views.landing_view, name="landing"),
    path("login/", views.login_page_view, name="login-page"),
    path("register/", views.register_page_view, name="register-page"),
    path("forgot-password/", views.forgot_password_page_view, name="forgot-password-page"),
    # Authenticated SPA shell routes
    path("app/", views.app_shell_view, name="app-root"),
    path("dashboard/", views.app_shell_view, name="dashboard-page"),
    path("workspaces/", views.app_shell_view, name="workspaces-page"),
    path("workspaces/<int:workspace_id>/", views.app_shell_view, name="workspace-detail-page"),
    path("projects/<int:project_id>/", views.app_shell_view, name="project-overview-page"),
    path("projects/<int:project_id>/board/", views.app_shell_view, name="project-board-page"),
    path("team/", views.app_shell_view, name="team-page"),
    path("notifications/", views.app_shell_view, name="notifications-page"),
    path("calendar/", views.app_shell_view, name="calendar-page"),
    path("analytics/", views.app_shell_view, name="analytics-page"),
    path("activity/", views.app_shell_view, name="activity-page"),
    path("profile/", views.app_shell_view, name="profile-page"),
    path("settings/", views.app_shell_view, name="settings-page"),
]
