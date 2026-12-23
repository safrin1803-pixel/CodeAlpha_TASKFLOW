from django.urls import path
from apps.accounts import views

urlpatterns = [
    path("csrf/", views.CSRFView.as_view(), name="auth-csrf"),
    path("register/", views.RegisterView.as_view(), name="auth-register"),
    path("login/", views.LoginView.as_view(), name="auth-login"),
    path("logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("me/", views.MeView.as_view(), name="auth-me"),
    path("me/avatar/", views.AvatarUploadView.as_view(), name="auth-avatar"),
    path("password/change/", views.PasswordChangeView.as_view(), name="auth-password-change"),
    path("password/forgot/", views.ForgotPasswordRequestView.as_view(), name="auth-password-forgot"),
    path("password/reset/", views.ForgotPasswordConfirmView.as_view(), name="auth-password-reset"),
    path("sessions/", views.SessionListView.as_view(), name="auth-sessions"),
    path("users/search/", views.UserSearchView.as_view(), name="auth-users-search"),
]
