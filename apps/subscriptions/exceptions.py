from rest_framework import status

from core.exceptions import BusinessRuleError


class TraineeNotFoundError(BusinessRuleError):
    """Raised when the target trainee_id does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Trainee profile not found."
    default_code = "TRAINEE_NOT_FOUND"


class InactiveTraineeError(BusinessRuleError):
    """Raised when attempting to subscribe a deactivated trainee account."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Cannot create a subscription for a deactivated trainee account."
    default_code = "INACTIVE_TRAINEE"


class SubscriptionPlanNotFoundError(BusinessRuleError):
    """Raised when the requested subscription plan_id does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Subscription plan not found."
    default_code = "PLAN_NOT_FOUND"


class InactiveSubscriptionPlanError(BusinessRuleError):
    """Raised when attempting to subscribe to an inactive plan."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Cannot subscribe to an inactive subscription plan."
    default_code = "INACTIVE_SUBSCRIPTION_PLAN"


class SubscriptionNotFoundError(BusinessRuleError):
    """Raised when a subscription ID does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Subscription not found."
    default_code = "SUBSCRIPTION_NOT_FOUND"


class InvalidSubscriptionStatusError(BusinessRuleError):
    """Raised when an unknown status filter is provided."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid subscription status. Must be PENDING, ACTIVE, or EXPIRED."
    default_code = "INVALID_SUBSCRIPTION_STATUS"


class SubscriptionOverlapError(BusinessRuleError):
    """Raised when a subscription date range overlaps an existing active/pending one."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Subscription period overlaps an existing subscription for this trainee."
    default_code = "SUBSCRIPTION_OVERLAP"


class InvalidDiscountAmountError(BusinessRuleError):
    """Raised when a negative discount amount is submitted."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Discount amount cannot be negative."
    default_code = "INVALID_DISCOUNT_AMOUNT"


class DiscountExceedsPriceError(BusinessRuleError):
    """Raised when discount_amount exceeds price_at_purchase."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Discount amount cannot exceed the subscription price."
    default_code = "DISCOUNT_EXCEEDS_PRICE"


class DiscountExceedsRemainingBalanceError(BusinessRuleError):
    """Raised when discount_amount would make remaining_balance negative after existing payments."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Discount amount cannot exceed the unpaid balance after recorded payments."
    default_code = "DISCOUNT_EXCEEDS_REMAINING_BALANCE"


class InvalidPaymentAmountError(BusinessRuleError):
    """Raised when a payment amount is zero or negative."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Payment amount must be greater than zero."
    default_code = "INVALID_PAYMENT_AMOUNT"


class SubscriptionAlreadyPaidError(BusinessRuleError):
    """Raised when attempting to pay a subscription with zero remaining balance."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Subscription has already been paid in full."
    default_code = "SUBSCRIPTION_ALREADY_PAID"


class PaymentExceedsRemainingBalanceError(BusinessRuleError):
    """Raised when a payment exceeds the subscription's remaining balance."""
 
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Payment amount exceeds the remaining balance."
    default_code = "PAYMENT_EXCEEDS_REMAINING_BALANCE"

class SubscriptionAlreadyPaidError(BusinessRuleError): 
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Subscription already paid the total price"
    default_code = "SUBSCRIPTIONS_ALREADY_PAID"
    