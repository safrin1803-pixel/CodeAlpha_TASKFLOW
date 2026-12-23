"""Consistent JSON error formatting for DRF APIs."""
import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        detail = response.data
        if isinstance(detail, dict):
            message = detail.get("detail")
            if not message:
                first_key = next(iter(detail), None)
                first_val = detail[first_key] if first_key else "Validation error"
                if isinstance(first_val, list) and first_val:
                    message = f"{first_key}: {first_val[0]}" if first_key != "non_field_errors" else str(first_val[0])
                else:
                    message = str(first_val)
            response.data = {
                "error": True,
                "message": str(message),
                "details": detail,
            }
        elif isinstance(detail, list):
            response.data = {
                "error": True,
                "message": str(detail[0]) if detail else "Request error",
                "details": detail,
            }
        return response

    logger.exception("Unhandled API exception in %s", context.get("view"))
    return Response(
        {"error": True, "message": "An unexpected server error occurred."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
