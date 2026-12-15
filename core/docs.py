from drf_spectacular.extensions import OpenApiAuthenticationExtension
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, inline_serializer
from rest_framework import serializers


class LiftOSJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    """Register LiftOSJWTAuthentication so Swagger UI renders the Bearer JWT Authorize dialog."""

    target_class = "apps.users.authentication.LiftOSJWTAuthentication"
    name = "BearerJWTAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Paste the JWT access token obtained from POST /api/v1/auth/login/.",
        }


class ErrorDetailDocSerializer(serializers.Serializer):
    """Matches custom_exception_handler's inner error payload."""

    code = serializers.CharField(help_text="Machine-readable LiftOS error code.")
    details = serializers.JSONField(
        allow_null=True,
        required=False,
        help_text="Optional field validation errors or throttle wait metadata.",
    )


class ErrorEnvelopeDocSerializer(serializers.Serializer):
    """Matches core.exceptions.custom_exception_handler JSON envelope."""

    success = serializers.BooleanField(default=False)
    message = serializers.CharField()
    error = ErrorDetailDocSerializer()


def build_success_envelope(
    name: str,
    data_serializer=None,
    default_message: str = "Success.",
    allow_null: bool = False,
):
    """Build an OpenAPI schema matching LiftOSJSONRenderer ({success, message, data})."""
    if data_serializer is None:
        data_field = serializers.JSONField(allow_null=True, default=None)
    elif isinstance(data_serializer, type):
        data_field = data_serializer(allow_null=allow_null)
    else:
        data_field = data_serializer

    return inline_serializer(
        name=name,
        fields={
            "success": serializers.BooleanField(default=True),
            "message": serializers.CharField(default=default_message),
            "data": data_field,
        },
    )


def ok_response(
    name: str,
    description: str,
    data_serializer=None,
    default_message: str = "Success.",
    allow_null: bool = False,
    examples: list[OpenApiExample] | None = None,
) -> OpenApiResponse:
    """Standard 200 OK response wrapped in the LiftOS JSON envelope."""
    return OpenApiResponse(
        response=build_success_envelope(
            name=name,
            data_serializer=data_serializer,
            default_message=default_message,
            allow_null=allow_null,
        ),
        description=description,
        examples=examples or [],
    )


def created_response(
    name: str,
    description: str,
    data_serializer,
    default_message: str = "Resource created successfully.",
    examples: list[OpenApiExample] | None = None,
) -> OpenApiResponse:
    """Standard 201 Created response wrapped in the LiftOS JSON envelope (reusable across all apps)."""
    return OpenApiResponse(
        response=build_success_envelope(
            name=name,
            data_serializer=data_serializer,
            default_message=default_message,
        ),
        description=description,
        examples=examples or [],
    )


def error_example(name: str, code: str, message: str, details=None) -> OpenApiExample:
    """Build a Swagger UI response-only example matching custom_exception_handler."""
    return OpenApiExample(
        name=name,
        value={
            "success": False,
            "message": message,
            "error": {
                "code": code,
                "details": details,
            },
        },
        response_only=True,
    )


def error_response(description: str, examples: list[OpenApiExample]) -> OpenApiResponse:
    """Standard error OpenApiResponse (400, 401, 403, 404, 409, 429) with selectable Swagger examples."""
    return OpenApiResponse(
        response=ErrorEnvelopeDocSerializer,
        description=description,
        examples=examples,
    )


UNAUTHORIZED_RESPONSE = error_response(
    description="Missing, expired, revoked, or invalidated Bearer JWT access token.",
    examples=[
        error_example(
            name="Missing or Invalid Token",
            code="AUTHENTICATION_ERROR",
            message="Authentication credentials were not provided.",
        ),
        error_example(
            name="Token Revoked (Logged Out)",
            code="TOKEN_REVOKED",
            message="Access token has been revoked. Please sign in again.",
        ),
        error_example(
            name="Session Invalidated (Password Changed)",
            code="SESSION_INVALIDATED",
            message="Session has been invalidated. Please sign in again.",
        ),
    ],
)

FORBIDDEN_RESPONSE = error_response(
    description="Authenticated user lacks required RBAC role permission.",
    examples=[
        error_example(
            name="Permission Denied",
            code="PERMISSION_DENIED",
            message="You do not have permission to perform this action.",
        ),
    ],
)

NOT_FOUND_RESPONSE = error_response(
    description="Requested resource does not exist.",
    examples=[
        error_example(
            name="Not Found",
            code="NOT_FOUND",
            message="Not found.",
        ),
    ],
)


def throttled_response(rate_limit: str) -> OpenApiResponse:
    """Standard 429 Too Many Requests response with wait_seconds metadata."""
    return error_response(
        description=f"Rate limit exceeded ({rate_limit}).",
        examples=[
            error_example(
                name="Rate Limit Exceeded",
                code="RATE_LIMIT_EXCEEDED",
                message="Request was throttled. Expected available in 60 seconds.",
                details={"wait_seconds": 60},
            ),
        ],
    )
