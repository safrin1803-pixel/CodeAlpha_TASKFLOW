"""Frontend page views and health endpoint."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.views.decorators.csrf import ensure_csrf_cookie


def health_view(request):
    return JsonResponse({"status": "ok", "service": "TASKFLOW"})


@ensure_csrf_cookie
def landing_view(request):
    if request.user.is_authenticated and request.GET.get("stay") != "1":
        return redirect("/dashboard/")
    return render(request, "index.html")


@ensure_csrf_cookie
def login_page_view(request):
    if request.user.is_authenticated:
        return redirect("/dashboard/")
    return render(request, "auth/login.html")


@ensure_csrf_cookie
def register_page_view(request):
    if request.user.is_authenticated:
        return redirect("/dashboard/")
    return render(request, "auth/register.html")


@ensure_csrf_cookie
def forgot_password_page_view(request):
    return render(request, "auth/forgot_password.html")


@login_required
@ensure_csrf_cookie
def app_shell_view(request, **kwargs):
    return render(request, "app.html")
