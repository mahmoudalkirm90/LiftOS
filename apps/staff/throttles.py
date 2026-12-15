from rest_framework.throttling import UserRateThrottle


class StaffWriteRateThrottle(UserRateThrottle):
    """Scoped throttle for Owner staff creation and PATCH updates (30/min)."""

    scope = "staff_write"