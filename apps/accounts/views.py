"""Authentication, Profile, Password Reset, and Session views."""
from django.conf import settings
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.contrib.sessions.models import Session
from django.core.mail import send_mail
from django.db.models import Q
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserProfile
from apps.accounts.serializers import (
    CurrentUserSerializer,
    ForgotPasswordConfirmSerializer,
    ForgotPasswordRequestSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserBriefSerializer,
)
from apps.core.validators import validate_avatar_file
from apps.workspaces.models import Workspace

User = get_user_model()


class CSRFView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        user.last_seen_at = timezone.now()
        user.save(update_fields=["last_seen_at"])
        login(request, user)
        return Response(
            {
                "message": "Account created successfully.",
                "user": CurrentUserSerializer(user, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        remember_me = serializer.validated_data.get("remember_me", True)
        login(request, user)
        if not remember_me:
            request.session.set_expiry(0)  # Expire on browser close
        else:
            request.session.set_expiry(settings.SESSION_COOKIE_AGE)
        user.last_seen_at = timezone.now()
        user.save(update_fields=["last_seen_at"])
        return Response(
            {
                "message": "Signed in successfully.",
                "user": CurrentUserSerializer(user, context={"request": request}).data,
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({"message": "Signed out successfully."})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        User.objects.filter(pk=request.user.pk).update(last_seen_at=timezone.now())
        request.user.refresh_from_db()
        return Response(CurrentUserSerializer(request.user, context={"request": request}).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user
        profile, _ = UserProfile.objects.get_or_create(user=user)

        for field in ("first_name", "last_name", "job_title", "department", "bio", "phone", "location"):
            if field in data:
                setattr(user, field, data[field])
        user.save()

        for field in ("theme_preference", "timezone", "avatar_color", "email_notifications", "push_notifications", "weekly_digest"):
            if field in data:
                setattr(profile, field, data[field])
        if "default_workspace" in data:
            ws_id = data["default_workspace"]
            if ws_id is None:
                profile.default_workspace = None
            else:
                ws = Workspace.objects.filter(
                    Q(owner=user) | Q(memberships__user=user), pk=ws_id
                ).first()
                if not ws:
                    return Response({"error": True, "message": "Invalid default workspace."}, status=400)
                profile.default_workspace = ws
        profile.save()

        return Response(
            {
                "message": "Profile updated.",
                "user": CurrentUserSerializer(user, context={"request": request}).data,
            }
        )


class AvatarUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        avatar_file = request.FILES.get("avatar")
        if not avatar_file:
            return Response({"error": True, "message": "Please attach an image file."}, status=400)
        try:
            validate_avatar_file(avatar_file)
        except Exception as exc:
            return Response({"error": True, "message": str(exc)}, status=400)
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if profile.avatar:
            profile.avatar.delete(save=False)
        profile.avatar = avatar_file
        profile.save()
        return Response(
            {
                "message": "Avatar updated.",
                "user": CurrentUserSerializer(request.user, context={"request": request}).data,
            }
        )


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save()
        update_session_auth_hash(request, user)
        return Response({"message": "Password changed successfully."})


class ForgotPasswordRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower().strip()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        payload = {
            "message": "If an account with that email exists, a password reset link has been generated.",
        }
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_url = request.build_absolute_uri(f"/forgot-password/?uid={uid}&token={token}")
            send_mail(
                subject="TASKFLOW Password Reset",
                message=f"Reset your TASKFLOW password using this link:\n\n{reset_url}\n\nIf you did not request this, ignore this email.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
            if settings.DEBUG:
                payload["dev_reset_link"] = f"/forgot-password/?uid={uid}&token={token}"
                payload["dev_uid"] = uid
                payload["dev_token"] = token
        return Response(payload)


class ForgotPasswordConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            uid = force_str(urlsafe_base64_decode(serializer.validated_data["uid"]))
            user = User.objects.get(pk=uid, is_active=True)
        except Exception:
            return Response({"error": True, "message": "Invalid reset link."}, status=400)
        if not default_token_generator.check_token(user, serializer.validated_data["token"]):
            return Response({"error": True, "message": "Reset link is invalid or has expired."}, status=400)
        user.set_password(serializer.validated_data["new_password"])
        user.save()
        return Response({"message": "Password has been reset. You can now sign in with your new password."})


class SessionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        current_key = request.session.session_key
        active_sessions = []
        for s in Session.objects.filter(expire_date__gt=timezone.now()):
            data = s.get_decoded()
            if str(data.get("_auth_user_id")) == str(request.user.pk):
                active_sessions.append({
                    "session_key_preview": f"...{s.session_key[-6:]}",
                    "is_current": s.session_key == current_key,
                    "expires_at": s.expire_date.isoformat(),
                })
        return Response({"sessions": active_sessions, "count": len(active_sessions)})

    def delete(self, request):
        """Log out all other sessions except the current one."""
        current_key = request.session.session_key
        revoked = 0
        for s in Session.objects.filter(expire_date__gt=timezone.now()):
            if s.session_key == current_key:
                continue
            data = s.get_decoded()
            if str(data.get("_auth_user_id")) == str(request.user.pk):
                s.delete()
                revoked += 1
        return Response({"message": f"Signed out of {revoked} other session(s).", "revoked": revoked})


class UserSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        q = request.query_params.get("q", "").strip()
        qs = User.objects.filter(is_active=True).select_related("profile")
        if q:
            qs = qs.filter(
                Q(username__icontains=q)
                | Q(email__icontains=q)
                | Q(first_name__icontains=q)
                | Q(last_name__icontains=q)
            )
        return Response(UserBriefSerializer(qs[:20], many=True, context={"request": request}).data)
