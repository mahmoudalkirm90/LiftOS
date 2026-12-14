from rest_framework import status

from core.exceptions import BusinessRuleError


class AccountDeactivatedError(BusinessRuleError):
    """Raised when a soft-deactivated user attempts to authenticate (BR-01)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "This account has been deactivated."
    default_code = "ACCOUNT_DEACTIVATED"


class AccessTokenRevokedError(BusinessRuleError):
    """Raised when a logged-out Access Token is presented (FR-AUTH-02)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Access token has been revoked."
    default_code = "ACCESS_TOKEN_REVOKED"


class SessionInvalidatedError(BusinessRuleError):
    """Raised when token_version lags behind user.token_version (e.g. password changed)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Session has been invalidated. Please sign in again."
    default_code = "SESSION_INVALIDATED"

class InvalidCredentialsError(BusinessRuleError):
    """Raised when login identifier or password does not match (FR-AUTH-01)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Invalid email/phone or password."
    default_code = "INVALID_CREDENTIALS"


class InvalidRefreshTokenError(BusinessRuleError):
    """Raised when a refresh token is malformed, expired, or blacklisted (FR-AUTH-02)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Refresh token is invalid or expired."
    default_code = "INVALID_REFRESH_TOKEN"


class TokenAlreadyBlacklistedError(BusinessRuleError):
    """Raised when attempting to blacklist an already revoked refresh token."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Refresh token is already blacklisted."
    default_code = "TOKEN_ALREADY_BLACKLISTED"

class DuplicateEmailError(BusinessRuleError):
    """Raised when an email address is already registered to another user (BR-01)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This email address is already in use."
    default_code = "DUPLICATE_EMAIL"


class DuplicatePhoneError(BusinessRuleError):
    """Raised when a phone number is already registered to another user (BR-01)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This phone number is already in use."
    default_code = "DUPLICATE_PHONE"


class InvalidPhoneFormatError(BusinessRuleError):
    """Raised when a submitted phone number fails minimum format validation."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Enter a valid phone number."
    default_code = "INVALID_PHONE_FORMAT"


class IncorrectCurrentPasswordError(BusinessRuleError):
    """Raised when current_password verification fails during password change (FR-AUTH-03)."""
 
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Current password is incorrect."
    default_code = "INCORRECT_CURRENT_PASSWORD"
 
 
class PasswordUnchangedError(BusinessRuleError):
    """Raised when new_password matches current_password."""
 
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "New password must differ from the current password."
    default_code = "PASSWORD_UNCHANGED"
 
 
class WeakPasswordError(BusinessRuleError):
    """Raised when new_password violates Django password validators (NFR-02)."""
 
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Password does not meet security requirements."
    default_code = "WEAK_PASSWORD"