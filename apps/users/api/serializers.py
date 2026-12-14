from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.models import User


class UserSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "full_name", "email", "phone", "role", "is_active", "created_at")
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    """Authenticate any of the 4 RBAC roles via email or phone."""

    identifier = serializers.CharField(required=True, trim_whitespace=True)
    password = serializers.CharField(required=True, write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        identifier = attrs["identifier"]
        password = attrs["password"]

        try:
            user = User.objects.get_by_identifier(identifier)
        except User.DoesNotExist:
            raise AuthenticationFailed("Invalid email/phone or password.")

        if not user.check_password(password):
            raise AuthenticationFailed("Invalid email/phone or password.")

        if not user.is_active:
            raise AuthenticationFailed("This account has been deactivated.")

        refresh = RefreshToken.for_user(user)
        refresh["role"] = user.role
        refresh["token_version"] = user.token_version

        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSummarySerializer(user).data,
        }


class TokenRefreshSerializer(serializers.Serializer):

    refresh = serializers.CharField(required=True)

    def validate(self, attrs):
        try:
            refresh = RefreshToken(attrs["refresh"])
        except TokenError:
            raise AuthenticationFailed("Refresh token is invalid or expired.")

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
            raise serializers.ValidationError({"refresh": "Invalid or expired refresh token."})
        return attrs

    def save(self, **kwargs):
        try:
            self.token.blacklist()
        except TokenError:
            raise serializers.ValidationError({"refresh": "Token is already blacklisted."})

class MeSerializer(serializers.ModelSerializer):
    """
    Read and update authenticated user profile .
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
            raise serializers.ValidationError("This email address is already in use.")
        return normalized

    def validate_phone(self, value: str) -> str:
        normalized = User.objects.normalize_phone(value)
        if len(normalized) < 8:
            raise serializers.ValidationError("Enter a valid phone number.")
        qs = User.objects.filter(phone=normalized)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This phone number is already in use.")
        return normalized
