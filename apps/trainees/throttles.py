from rest_framework.throttling import UserRateThrottle


class TraineeWriteRateThrottle(UserRateThrottle):
    """Scoped throttle for Receptionist/Owner trainee creation and PATCH updates (30/min)."""

    scope = "trainee_write"
