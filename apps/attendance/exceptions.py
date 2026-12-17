from rest_framework import status

from core.exceptions import BusinessRuleError


class AttendanceTraineeNotFoundError(BusinessRuleError):
    """Raised when the submitted trainee_id does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Trainee profile not found."
    default_code = "TRAINEE_NOT_FOUND"


class InactiveTraineeCheckInError(BusinessRuleError):
    """Raised when attempting to check in a soft-deactivated trainee account (BR-01)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Cannot check in a deactivated trainee account."
    default_code = "INACTIVE_TRAINEE"


class SubscriptionExpiredForCheckInError(BusinessRuleError):
    """Raised when a trainee's subscription is expired (BR-07, BR-11)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Trainee subscription has expired. Check-in is not allowed."
    default_code = "SUBSCRIPTION_EXPIRED"


class NoActiveSubscriptionForCheckInError(BusinessRuleError):
    """Raised when a trainee has no ACTIVE subscription covering today (BR-06, BR-07)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Trainee does not have an active subscription for today."
    default_code = "NO_ACTIVE_SUBSCRIPTION"


class DuplicateDailyAttendanceError(BusinessRuleError):
    """Raised when a trainee has already checked in on the current calendar date (BR-07 -> 409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Trainee has already checked in today."
    default_code = "DUPLICATE_DAILY_ATTENDANCE"
