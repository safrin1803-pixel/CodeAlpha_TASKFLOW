from django.urls import path
from apps.collaboration import views

urlpatterns = [
    path("dashboard/", views.DashboardSummaryView.as_view(), name="dashboard-summary"),
    path("notifications/", views.NotificationListView.as_view(), name="notification-list"),
    path("notifications/unread-count/", views.NotificationUnreadCountView.as_view(), name="notification-unread-count"),
    path("notifications/<int:pk>/read/", views.NotificationMarkReadView.as_view(), name="notification-read"),
    path("notifications/mark-all-read/", views.NotificationMarkAllReadView.as_view(), name="notification-mark-all-read"),
    path("activity/", views.ActivityListView.as_view(), name="activity-list"),
    path("projects/<int:project_id>/updates/", views.ProjectPollingUpdatesView.as_view(), name="project-polling-updates"),
    path("calendar/", views.CalendarTasksView.as_view(), name="calendar-tasks"),
    path("analytics/", views.AnalyticsView.as_view(), name="analytics"),
    path("team/", views.TeamWorkloadView.as_view(), name="team-workload"),
    path("admin-reports/", views.AdminReportsView.as_view(), name="admin-reports"),
]
