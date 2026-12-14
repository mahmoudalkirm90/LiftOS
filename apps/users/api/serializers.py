from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.users.exceptions import (
    AccountDeactivatedError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    TokenAlreadyBlacklistedError,
    InvalidPhoneFormatError,
    DuplicateEmailError, 
    DuplicatePhoneError,
    IncorrectCurrentPasswordError, 
    PasswordUnchangedError,  
    TokenAlreadyBlacklistedError, 
    WeakPasswordError, 
)
from apps.users.models import User
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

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

        extra_kwargs = {
            # Disable DRF's auto-generated UniqueValidator so validate_email() and
            # validate_phone() normalize inputs and raise DuplicateEmailError / DuplicatePhoneError.
            "email": {"validators": []},
            "phone": {"validators": []},
        }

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


 
class ChangePasswordSerializer(serializers.Serializer):
    """Verify current password, enforce Django password validators, revoke old tokens."""
 
    current_password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)
 
    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise IncorrectCurrentPasswordError()
        return value
 
    def validate(self, attrs):
        user = self.context["request"].user
        if attrs["current_password"] == attrs["new_password"]:
            raise PasswordUnchangedError()
        try:
            validate_password(attrs["new_password"], user=user)
        except DjangoValidationError as exc:
            raise WeakPasswordError(details={"new_password": list(exc.messages)}) from exc
        return attrs
 
    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.token_version += 1
        user.save(update_fields=["password", "token_version", "updated_at"])
 
        # Revoke all outstanding refresh tokens (and token_version invalidates all active access tokens)
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)
        return user