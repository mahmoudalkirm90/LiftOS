from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers

from apps.attendance.api.serializers import (
    AttendanceCheckInSerializer,
    AttendanceListQuerySerializer,
    AttendanceReadSerializer,
)
from core.docs import (
    FORBIDDEN_RESPONSE,
    UNAUTHORIZED_RESPONSE,
    created_response,
    error_example,
    error_response,
    throttled_response,
)


class AttendanceDocTags:
    """Logical Swagger UI tag for Section 6 (Daily Attendance)."""

    ATTENDANCE = "Attendance"


class AttendancePaginationMetaDocSerializer(serializers.Serializer):
    """Matches core.pagination.StandardPagination meta.pagination."""

    count = serializers.IntegerField(read_only=True)
    page = serializers.IntegerField(read_only=True)
    page_size = serializers.IntegerField(read_only=True)
    total_pages = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)


class AttendanceMetaWrapperDocSerializer(serializers.Serializer):
    pagination = AttendancePaginationMetaDocSerializer(read_only=True)


list_attendance_docs = extend_schema(
    operation_id="attendance_list",
    tags=[AttendanceDocTags.ATTENDANCE],
    summary="List daily attendance check-in records",
    description=(
        "Paginated list of trainee check-ins for RECEPTIONIST and OWNER (FR-REC-03). "
        "Supports filtering by trainee_id and date (YYYY-MM-DD) without N+1 queries."
    ),
    parameters=[AttendanceListQuerySerializer],
    responses={
        200: OpenApiResponse(
            response=inline_serializer(
                name="AttendanceListSuccessEnvelope",
                fields={
                    "success": serializers.BooleanField(default=True),
                    "message": serializers.CharField(default="Data retrieved successfully."),
                    "data": AttendanceReadSerializer(many=True, read_only=True),
                    "meta": AttendanceMetaWrapperDocSerializer(read_only=True),
                },
            ),
            description="Paginated attendance records returned.",
        ),
        400: error_response(
            description="Invalid query filter format (e.g., malformed date).",
            examples=[
                error_example(
                    name="Invalid Date Format",
                    code="VALIDATION_ERROR",
                    message="Validation failed.",
                    details={"date": ["Date has wrong format. Use one of these formats instead: YYYY-MM-DD."]},
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


check_in_attendance_docs = extend_schema(
    operation_id="attendance_check_in",
    tags=[AttendanceDocTags.ATTENDANCE],
    summary="Check-in a trainee for today",
    description=(
        "Atomically records a trainee's daily check-in for RECEPTIONIST or OWNER "
        "(FR-REC-03, BR-07, BR-11, BR-13). Locks TraineeProfile to prevent double check-ins, "
        "auto-expires overdue subscriptions, rejects expired/missing subscriptions (400), "
        "and returns 409 Conflict if the trainee already checked in today."
    ),
    request=AttendanceCheckInSerializer,
    responses={
        201: created_response(
            name="AttendanceCheckInSuccessEnvelope",
            description="Trainee checked in successfully.",
            data_serializer=AttendanceReadSerializer,
            default_message="Trainee checked in successfully.",
            examples=[
                OpenApiExample(
                    name="Successful Check-In",
                    value={
                        "success": True,
                        "message": "Trainee checked in successfully.",
                        "data": {
                            "id": 12,
                            "trainee_id": 1,
                            "trainee_name": "Mahmoud Al-Kirm",
                            "recorded_by_id": 2,
                            "recorded_by_name": "Sara Mansour",
                            "check_in_date": "2026-12-17",
                            "check_in_time": "14:20:05",
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Trainee account inactive, subscription expired, or no active subscription (BR-07).",
            examples=[
                error_example(
                    name="Subscription Expired (BR-07 / BR-11)",
                    code="SUBSCRIPTION_EXPIRED",
                    message="Trainee subscription has expired. Check-in is not allowed.",
                ),
                error_example(
                    name="No Active Subscription (BR-06 / BR-07)",
                    code="NO_ACTIVE_SUBSCRIPTION",
                    message="Trainee does not have an active subscription for today.",
                ),
                error_example(
                    name="Inactive Trainee (BR-01)",
                    code="INACTIVE_TRAINEE",
                    message="Cannot check in a deactivated trainee account.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="Trainee profile does not exist.",
            examples=[
                error_example(
                    name="Trainee Not Found",
                    code="TRAINEE_NOT_FOUND",
                    message="Trainee profile not found.",
                ),
            ],
        ),
        409: error_response(
            description="Trainee already checked in today (BR-07 duplicate prevention).",
            examples=[
                error_example(
                    name="Duplicate Daily Check-In (409)",
                    code="DUPLICATE_DAILY_ATTENDANCE",
                    message="Trainee has already checked in today.",
                    details={"trainee_id": 1, "check_in_date": "2026-12-17"},
                ),
            ],
        ),
        429: throttled_response("60/min per user"),
    },
)
