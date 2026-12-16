from rest_framework import status

from core.exceptions import BusinessRuleError


class TraineeNotFoundError(BusinessRuleError):
    """Raised when a TraineeProfile ID does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Trainee not found."
    default_code = "TRAINEE_NOT_FOUND"


class InvalidTrainerError(BusinessRuleError):
    """Raised when trainer_id does not reference a valid TRAINER user (BR-05)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Selected user is not a valid trainer."
    default_code = "INVALID_TRAINER"


class InactiveTrainerError(BusinessRuleError):
    """Raised when attempting to assign a deactivated trainer account (BR-05)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Cannot assign a trainee to a deactivated trainer account."
    default_code = "INACTIVE_TRAINER"


class TraineeEmailAlreadyExistsError(BusinessRuleError):
    """Raised when a trainee email violates BR-01 global email uniqueness."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This email address is already in use."
    default_code = "DUPLICATE_EMAIL"


class TraineePhoneAlreadyExistsError(BusinessRuleError):
    """Raised when a trainee phone violates BR-01 global phone uniqueness."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This phone number is already in use."
    default_code = "DUPLICATE_PHONE"


class InvalidTraineePhoneError(BusinessRuleError):
    """Raised when a submitted trainee phone fails minimum format validation."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Enter a valid phone number."
    default_code = "INVALID_PHONE_FORMAT"


class WeakTraineePasswordError(BusinessRuleError):
    """Raised when an initial trainee password fails Django password validators (NFR-02)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Password does not meet security requirements."
    default_code = "WEAK_PASSWORD"


class InvalidMeasurementError(BusinessRuleError):
    """Raised when an optional physical measurement is zero or negative."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Physical measurements must be positive numbers greater than zero."
    default_code = "INVALID_MEASUREMENT"


class InvalidSubscriptionStatusError(BusinessRuleError):
    """Raised when subscription_status query filter contains an unsupported value."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid subscription_status filter. Allowed values: PENDING, ACTIVE, EXPIRED, NONE."
    default_code = "INVALID_SUBSCRIPTION_STATUS"
