from rest_framework.throttling import UserRateThrottle


class AttendanceCheckInRateThrottle(UserRateThrottle):
    """Scoped throttle for receptionist/owner check-in writes."""

    scope = "attendance_checkin"
