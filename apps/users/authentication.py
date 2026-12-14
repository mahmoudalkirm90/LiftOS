import time

from django.core.cache import cache
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

ACCESS_TOKEN_DENYLIST_PREFIX = "liftos:revoked_access_jti:"


def revoke_access_token(validated_token) -> None:
    """
    Block an active Access Token immediately in Django Cache until its natural expiry.
    Called on POST /api/v1/auth/logout/ so the current session dies instantly.
    """
    if not validated_token:
        return

    jti = validated_token.get("jti")
    exp = validated_token.get("exp")
    if not jti or not exp:
        return

    remaining_seconds = max(1, int(exp) - int(time.time()))
    cache.set(f"{ACCESS_TOKEN_DENYLIST_PREFIX}{jti}", True, timeout=remaining_seconds)


class LiftOSJWTAuthentication(JWTAuthentication):
    """
    Custom JWT authentication enforcing immediate Access Token revocation:
    1. Rejects any Access Token whose jti was revoked on logout (cache denylist).
    2. Rejects any Access Token whose token_version lags behind user.token_version
       (e.g., after password change across all devices).
    """

    def get_validated_token(self, raw_token):
        validated_token = super().get_validated_token(raw_token)
        jti = validated_token.get("jti")
        if jti and cache.get(f"{ACCESS_TOKEN_DENYLIST_PREFIX}{jti}"):
            raise AuthenticationFailed(
                "Access token has been revoked.",
                code="token_revoked",
            )
        return validated_token

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not user.is_active:
            raise AuthenticationFailed("This account has been deactivated.")

        token_version = validated_token.get("token_version")
        if token_version != user.token_version:
            raise AuthenticationFailed(
                "Session has been invalidated. Please sign in again.",
                code="token_version_mismatch",
            )
        return user
