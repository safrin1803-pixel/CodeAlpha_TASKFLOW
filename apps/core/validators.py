"""Security validators for file uploads and input hygiene."""
import os
from django.conf import settings
from django.core.exceptions import ValidationError


def validate_attachment_file(file_obj):
    if not file_obj:
        raise ValidationError("No file provided.")
    if file_obj.size > settings.MAX_UPLOAD_SIZE:
        max_mb = settings.MAX_UPLOAD_SIZE / (1024 * 1024)
        raise ValidationError(f"File exceeds maximum allowed size of {max_mb:.1f} MB.")
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(settings.ALLOWED_UPLOAD_EXTENSIONS))
        raise ValidationError(f"File type '{ext}' is not allowed. Allowed: {allowed}")


def validate_avatar_file(file_obj):
    if not file_obj:
        return
    if file_obj.size > 5 * 1024 * 1024:
        raise ValidationError("Avatar image must be smaller than 5 MB.")
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in settings.ALLOWED_AVATAR_EXTENSIONS:
        raise ValidationError("Avatar must be a PNG, JPG, GIF, or WEBP image.")
