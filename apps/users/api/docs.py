from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import serializers

from apps.users.models import UserRole
from apps.users.api.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeSerializer,
    TokenRefreshSerializer,
)
from core.docs import (
    UNAUTHORIZED_RESPONSE,
    error_example,
    error_response,
    ok_response,
    throttled_response,
)


class AuthDocTags:
    """Logical Swagger UI tags grouping the /api/v1/auth/ endpoint family."""

    SESSIONS = "Auth — Sessions"
    ACCOUNT = "Auth — Account Settings"


class AuthUserDocSerializer(serializers.Serializer):
    """User summary returned inside POST /api/v1/auth/login/."""

    id = serializers.IntegerField(read_only=True)
    full_name = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    phone = serializers.CharField(read_only=True)
    role = serializers.ChoiceField(choices=UserRole.choices, read_only=True)


class LoginDataDocSerializer(serializers.Serializer):
    """Payload returned inside data for POST /api/v1/auth/login/."""

    access = serializers.CharField(read_only=True, help_text="30-minute Bearer JWT access token.")
    refresh = serializers.CharField(read_only=True, help_text="7-day JWT refresh token.")
    user = AuthUserDocSerializer(read_only=True)


class TokenRefreshDataDocSerializer(serializers.Serializer):
    """Payload returned inside data for POST /api/v1/auth/token/refresh/."""

    access = serializers.CharField(read_only=True, help_text="Fresh 30-minute Bearer JWT access token.")


login_docs = extend_schema(
    operation_id="auth_login",
    tags=[AuthDocTags.SESSIONS],
    summary="Sign in with email or phone",
    description=(
        "Public JWT authentication endpoint for all 4 LiftOS roles "
        "(OWNER, RECEPTIONIST, TRAINER, TRAINEE). Accepts either email or phone "
        "in the identifier field and logs an auth.login audit event."
    ),
    auth=[],
    request=LoginSerializer,
    responses={
        200: ok_response(
            name="LoginSuccessEnvelope",
            description="Authenticated successfully; returns access/refresh JWT pair and user profile.",
            data_serializer=LoginDataDocSerializer,
            default_message="Logged in successfully.",
            examples=[
                OpenApiExample(
                    name="Successful Login",
                    value={
                        "success": True,
                        "message": "Logged in successfully.",
                        "data": {
                            "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                            "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                            "user": {
                                "id": 1,
                                "full_name": "Anas Al-Zehrawi",
                                "email": "owner@liftos.gym",
                                "phone": "+201000000001",
                                "role": "OWNER",
                            },
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Request payload validation failed.",
            examples=[
                error_example(
                    name="Missing Required Fields",
                    code="VALIDATION_ERROR",
                    message="Validation failed.",
                    details={"identifier": ["This field is required."]},
                ),
            ],
        ),
        401: error_response(
            description="Invalid email/phone or password.",
            examples=[
                error_example(
                    name="Invalid Credentials",
                    code="INVALID_CREDENTIALS",
                    message="Invalid email/phone or password.",
                ),
            ],
        ),
        403: error_response(
            description="Account has been soft-deactivated (BR-01).",
            examples=[
                error_example(
                    name="Account Deactivated",
                    code="ACCOUNT_DEACTIVATED",
                    message="Account is deactivated. Contact gym administration.",
                ),
            ],
        ),
        429: throttled_response("10/min per IP"),
    },
)


token_refresh_docs = extend_schema(
    operation_id="auth_token_refresh",
    tags=[AuthDocTags.SESSIONS],
    summary="Refresh JWT access token",
    description=(
        "Exchanges a valid, non-blacklisted refresh token for a fresh 30-minute "
        "access token after verifying the account is active and token_version still matches."
    ),
    auth=[],
    request=TokenRefreshSerializer,
    responses={
        200: ok_response(
            name="TokenRefreshSuccessEnvelope",
            description="Fresh access token issued.",
            data_serializer=TokenRefreshDataDocSerializer,
            default_message="Access token refreshed successfully.",
            examples=[
                OpenApiExample(
                    name="Refreshed Access Token",
                    value={
                        "success": True,
                        "message": "Access token refreshed successfully.",
                        "data": {"access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."},
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Missing refresh token in request body.",
            examples=[
                error_example(
                    name="Missing Refresh Field",
                    code="VALIDATION_ERROR",
                    message="Validation failed.",
                    details={"refresh": ["This field is required."]},
                ),
            ],
        ),
        401: error_response(
            description="Refresh token is invalid, expired, blacklisted, or invalidated by a password change.",
            examples=[
                error_example(
                    name="Invalid or Blacklisted Refresh Token",
                    code="INVALID_REFRESH_TOKEN",
                    message="Refresh token is invalid or expired.",
                ),
                error_example(
                    name="Session Invalidated",
                    code="SESSION_INVALIDATED",
                    message="Session has been invalidated. Please sign in again.",
                ),
            ],
        ),
        403: error_response(
            description="User account was deactivated after token issuance (BR-01).",
            examples=[
                error_example(
                    name="Account Deactivated",
                    code="ACCOUNT_DEACTIVATED",
                    message="Account is deactivated. Contact gym administration.",
                ),
            ],
        ),
        429: throttled_response("20/min per IP"),
    },
)


logout_docs = extend_schema(
    operation_id="auth_logout",
    tags=[AuthDocTags.SESSIONS],
    summary="Logout and revoke active session",
    description=(
        "Atomically blacklists the submitted refresh token, writes an auth.logout audit log, "
        "and revokes the active Bearer access token JTI in cache on transaction commit."
    ),
    request=LogoutSerializer,
    responses={
        200: ok_response(
            name="LogoutSuccessEnvelope",
            description="Refresh token blacklisted and current access token revoked.",
            data_serializer=None,
            default_message="Logged out successfully.",
            examples=[
                OpenApiExample(
                    name="Logged Out",
                    value={
                        "success": True,
                        "message": "Logged out successfully.",
                        "data": None,
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Missing refresh token or refresh token was already blacklisted.",
            examples=[
                error_example(
                    name="Validation Error",
                    code="VALIDATION_ERROR",
                    message="Validation failed.",
                    details={"refresh": ["This field is required."]},
                ),
                error_example(
                    name="Already Blacklisted",
                    code="TOKEN_ALREADY_BLACKLISTED",
                    message="Refresh token is already blacklisted.",
                ),
            ],
        ),
        401: error_response(
            description="Unauthenticated request or invalid refresh token.",
            examples=[
                error_example(
                    name="Invalid Refresh Token",
                    code="INVALID_REFRESH_TOKEN",
                    message="Refresh token is invalid or expired.",
                ),
                error_example(
                    name="Access Token Revoked",
                    code="TOKEN_REVOKED",
                    message="Access token has been revoked. Please sign in again.",
                ),
            ],
        ),
        429: throttled_response("20/min per user"),
    },
)


me_get_docs = extend_schema(
    operation_id="auth_me_retrieve",
    tags=[AuthDocTags.ACCOUNT],
    summary="Retrieve current account profile",
    description="Returns the authenticated user's profile details (read-only; role and is_active included).",
    responses={
        200: ok_response(
            name="MeRetrieveSuccessEnvelope",
            description="Authenticated user profile returned.",
            data_serializer=MeSerializer,
            default_message="Account profile retrieved successfully.",
        ),
        401: UNAUTHORIZED_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


me_patch_docs = extend_schema(
    operation_id="auth_me_partial_update",
    tags=[AuthDocTags.ACCOUNT],
    summary="Update current account profile",
    description=(
        "Partially updates full_name, email, or phone for the authenticated user. "
        "Enforces BR-01 uniqueness, keeps role/is_active immutable, and logs old/new snapshots atomically."
    ),
    request=MeSerializer,
    responses={
        200: ok_response(
            name="MeUpdateSuccessEnvelope",
            description="Account profile updated successfully.",
            data_serializer=MeSerializer,
            default_message="Account profile updated successfully.",
        ),
        400: error_response(
            description="Validation failure or BR-01 duplicate email/phone conflict.",
            examples=[
                error_example(
                    name="Validation Error",
                    code="VALIDATION_ERROR",
                    message="Validation failed.",
                    details={"email": ["Enter a valid email address."]},
                ),
                error_example(
                    name="Duplicate Email (BR-01)",
                    code="DUPLICATE_EMAIL",
                    message="This email address is already in use.",
                ),
                error_example(
                    name="Duplicate Phone (BR-01)",
                    code="DUPLICATE_PHONE",
                    message="This phone number is already in use.",
                ),
                error_example(
                    name="Invalid Phone Format",
                    code="INVALID_PHONE_FORMAT",
                    message="Enter a valid phone number.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        429: throttled_response("15/min per user"),
    },
)


change_password_docs = extend_schema(
    operation_id="auth_change_password",
    tags=[AuthDocTags.ACCOUNT],
    summary="Change account password",
    description=(
        "Verifies current_password, enforces Django password strength validators (NFR-02), "
        "increments token_version, blacklists all outstanding refresh tokens atomically, "
        "and logs an auth.password_changed audit event."
    ),
    request=ChangePasswordSerializer,
    responses={
        200: ok_response(
            name="ChangePasswordSuccessEnvelope",
            description="Password updated and all other sessions invalidated.",
            data_serializer=None,
            default_message="Password changed successfully. Please sign in again on other devices.",
            examples=[
                OpenApiExample(
                    name="Password Changed",
                    value={
                        "success": True,
                        "message": "Password changed successfully. Please sign in again on other devices.",
                        "data": None,
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Current password mismatch, unchanged password, or weak password (NFR-02).",
            examples=[
                error_example(
                    name="Incorrect Current Password",
                    code="INCORRECT_CURRENT_PASSWORD",
                    message="Current password is incorrect.",
                ),
                error_example(
                    name="Password Unchanged",
                    code="PASSWORD_UNCHANGED",
                    message="New password must differ from the current password.",
                ),
                error_example(
                    name="Weak Password (NFR-02)",
                    code="WEAK_PASSWORD",
                    message="Password does not meet security requirements.",
                    details={"new_password": ["This password is too short. It must contain at least 8 characters."]},
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        429: throttled_response("5/hour per user"),
    },
)
