from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.exceptions import (
    AccountDeactivatedError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    TokenAlreadyBlacklistedError,
    InvalidPhoneFormatError,
    DuplicateEmailError, 
    DuplicatePhoneError, 
)
from apps.users.models import User


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "full_name", "email", "phone", "role", "is_active", "created_at")
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    """Authenticate any of the 4 RBAC roles via email or phone (FR-AUTH-01)."""

    identifier = serializers.CharField(required=True, trim_whitespace=True)
    password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        identifier = attrs["identifier"]
        password = attrs["password"]

        try:
            user = User.objects.get_by_identifier(identifier)
        except User.DoesNotExist:
            raise InvalidCredentialsError()

        if not user.check_password(password):
            raise InvalidCredentialsError()

        if not user.is_active:
            raise AccountDeactivatedError()

        refresh = RefreshToken.for_user(user)
        refresh["role"] = user.role
        refresh["token_version"] = user.token_version

        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSummarySerializer(user).data,
        }


class TokenRefreshSerializer(serializers.Serializer):
    """Issue a new 30m access token from a valid, non-blacklisted refresh token."""

    refresh = serializers.CharField(required=True)

    def validate(self, attrs):
        try:
            refresh = RefreshToken(attrs["refresh"])
        except TokenError:
            raise InvalidRefreshTokenError()

        return {
            "access": str(refresh.access_token),
        }


class LogoutSerializer(serializers.Serializer):
    """Invalidate a refresh token via SimpleJWT token blacklist (FR-AUTH-02)."""

    refresh = serializers.CharField(required=True)

    def validate(self, attrs):
        try:
            self.token = RefreshToken(attrs["refresh"])
        except TokenError:
            raise InvalidRefreshTokenError()
        return attrs

    def save(self, **kwargs):
        try:
            self.token.blacklist()
        except TokenError:
            raise TokenAlreadyBlacklistedError()

class MeSerializer(serializers.ModelSerializer):
    """
    Read and update authenticated user profile (FR-AUTH-03).
    Enforces BR-01 unique email/phone while keeping role and is_active immutable.
    """

    class Meta:
        model = User
        fields = ("id", "full_name", "email", "phone", "role", "is_active", "created_at")
        read_only_fields = ("id", "role", "is_active", "created_at")

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        qs = User.objects.filter(email__iexact=normalized)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise DuplicateEmailError()
        return normalized

    def validate_phone(self, value: str) -> str:
        normalized = User.objects.normalize_phone(value)
        if len(normalized) < 8:
            raise InvalidPhoneFormatError()
        qs = User.objects.filter(phone=normalized)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise DuplicatePhoneError()
        return normalized
