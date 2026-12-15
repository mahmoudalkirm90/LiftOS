from rest_framework import status

from core.exceptions import BusinessRuleError


class StaffNotFoundError(BusinessRuleError):
    """Raised when a staff ID does not exist or belongs to a non-staff Trainee."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Staff member not found."
    default_code = "STAFF_NOT_FOUND"


class InvalidStaffRoleError(BusinessRuleError):
    """Raised when a role outside RECEPTIONIST/TRAINER is submitted to /api/v1/staff/."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Staff role must be RECEPTIONIST or TRAINER."
    default_code = "INVALID_STAFF_ROLE"


class StaffEmailAlreadyExistsError(BusinessRuleError):
    """Raised when a staff email violates BR-01 global email uniqueness."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This email address is already in use."
    default_code = "DUPLICATE_EMAIL"


class StaffPhoneAlreadyExistsError(BusinessRuleError):
    """Raised when a staff phone violates BR-01 global phone uniqueness."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This phone number is already in use."
    default_code = "DUPLICATE_PHONE"


class InvalidStaffPhoneError(BusinessRuleError):
    """Raised when a submitted staff phone number fails minimum format validation."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Enter a valid phone number."
    default_code = "INVALID_PHONE_FORMAT"


class WeakStaffPasswordError(BusinessRuleError):
    """Raised when an initial staff password fails Django password validators (NFR-02)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Password does not meet security requirements."
    default_code = "WEAK_PASSWORD"


class OwnerAccountProtectedError(BusinessRuleError):
    """Raised when attempting to inspect or modify an OWNER account via /api/v1/staff/."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Owner accounts cannot be modified through staff management endpoints."
    default_code = "OWNER_ACCOUNT_PROTECTED"