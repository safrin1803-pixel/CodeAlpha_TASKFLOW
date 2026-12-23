from django.urls import path
from apps.tasks import views

urlpatterns = [
    path("projects/<int:project_id>/boards/", views.ProjectBoardsView.as_view(), name="project-boards"),
    path("projects/<int:project_id>/board-data/", views.ProjectBoardDataView.as_view(), name="project-board-data"),
    path("projects/<int:project_id>/labels/", views.ProjectLabelsView.as_view(), name="project-labels"),
    path("tasks/", views.TaskListCreateView.as_view(), name="task-list"),
    path("tasks/<int:pk>/", views.TaskDetailView.as_view(), name="task-detail"),
    path("tasks/<int:pk>/move/", views.TaskMoveView.as_view(), name="task-move"),
    path("tasks/<int:pk>/smart-priority/", views.TaskSmartPriorityView.as_view(), name="task-smart-priority"),
    path("tasks/<int:task_id>/subtasks/", views.SubtaskListCreateView.as_view(), name="subtask-create"),
    path("subtasks/<int:pk>/", views.SubtaskDetailView.as_view(), name="subtask-detail"),
    path("tasks/<int:task_id>/comments/", views.TaskCommentListCreateView.as_view(), name="comment-list"),
    path("comments/<int:pk>/", views.TaskCommentDetailView.as_view(), name="comment-detail"),
    path("comments/<int:comment_id>/replies/", views.CommentReplyCreateView.as_view(), name="reply-create"),
    path("replies/<int:pk>/", views.CommentReplyDetailView.as_view(), name="reply-detail"),
    path("tasks/<int:task_id>/attachments/", views.TaskAttachmentUploadView.as_view(), name="attachment-upload"),
    path("attachments/<int:pk>/", views.TaskAttachmentDeleteView.as_view(), name="attachment-delete"),
]
