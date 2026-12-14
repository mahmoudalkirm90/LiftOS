from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    """Rate limit login attempts by client IP to mitigate brute-force."""

    scope = "auth_login"


class TokenRefreshRateThrottle(AnonRateThrottle):
    """Rate limit token refresh calls by client IP to prevent token-mint flooding."""

    scope = "auth_refresh"


class LogoutRateThrottle(UserRateThrottle):
    """Rate limit logout calls per user to protect blacklist and cache writes."""

    scope = "auth_logout"


class ProfileUpdateRateThrottle(UserRateThrottle):
    """Rate limit PATCH /auth/me/ to mitigate email/phone enumeration."""

    scope = "auth_profile_update"

    def allow_request(self, request, view):
        if request.method == "GET":
            return True
        return super().allow_request(request, view)


class ChangePasswordRateThrottle(UserRateThrottle):
    """Strictly limit password changes per user to prevent current_password guessing."""

    scope = "auth_change_password"
