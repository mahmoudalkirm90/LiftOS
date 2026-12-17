from rest_framework.throttling import UserRateThrottle


class SubscriptionWriteRateThrottle(UserRateThrottle):
    """Scoped throttle for subscription creation/renewal writes."""

    scope = "subscription_write"


class SubscriptionDiscountRateThrottle(UserRateThrottle):
    """Scoped throttle for Owner-only discount grants."""

    scope = "subscription_discount"


class PaymentWriteRateThrottle(UserRateThrottle):
    """Scoped throttle for payment recording writes."""

    scope = "payment_write"
