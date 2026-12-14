from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)


class BusinessRuleError(APIException):
    """Custom exception for domain/business rules (BR-01..BR-13)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Business rule violation."
    default_code = "BUSINESS_RULE_ERROR"

    def __init__(self, message=None, code=None, status_code=None, details=None):
        if status_code is not None:
            self.status_code = status_code
        self.custom_code = code or self.default_code
        self.custom_details = details
        super().__init__(detail=message or self.default_detail, code=self.custom_code)


def custom_exception_handler(exc, context):
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    if response is None:
        return None  # Let Django handle unexpected 500 errors (or log & wrap in prod)

    if isinstance(exc, BusinessRuleError):
        code = exc.custom_code
        message = str(exc.detail)
        details = exc.custom_details
    elif isinstance(exc, ValidationError):
        code = "VALIDATION_ERROR"
        message = "Validation failed."
        details = response.data
    elif isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        code = "AUTHENTICATION_ERROR"
        message = str(exc.detail)
        details = None
    elif isinstance(exc, PermissionDenied):
        code = "PERMISSION_DENIED"
        message = str(exc.detail)
        details = None
    elif isinstance(exc, NotFound):
        code = "NOT_FOUND"
        message = str(exc.detail)
        details = None
    elif isinstance(exc, Throttled):
        code = "RATE_LIMIT_EXCEEDED"
        message = str(exc.detail)
        details = {"wait_seconds": exc.wait}
    else:
        code = getattr(exc, "default_code", "ERROR").upper()
        message = str(getattr(exc, "detail", "An error occurred."))
        details = None

    response.data = {
        "success": False,
        "message": message,
        "error": {
            "code": code,
            "details": details,
        },
    }
    return response