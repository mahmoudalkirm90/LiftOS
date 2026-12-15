from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import serializers

# Output serializers 
from apps.staff.api.serializers import (
    StaffCreateSerializer,
    StaffListQuerySerializer,
    StaffReadSerializer,
    StaffUpdateSerializer,
)
from core.docs import (
    FORBIDDEN_RESPONSE,
    UNAUTHORIZED_RESPONSE,
    created_response,
    error_example,
    error_response,
    ok_response,
    throttled_response,
)


class StaffDocTags:
    """Logical Swagger UI tags grouping the documented /api/v1/staff/ endpoints."""

    DIRECTORY = "Staff — Directory"
    MANAGEMENT = "Staff — Management"


class PaginatedStaffDataDocSerializer(serializers.Serializer):
    """Matches core.pagination.StandardPagination payload inside LiftOS envelope."""

    count = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)
    results = StaffReadSerializer(many=True, read_only=True)


STAFF_NOT_FOUND_RESPONSE = error_response(
    description="Staff member not found (or ID belongs to a non-staff Trainee).",
    examples=[
        error_example(
            name="Staff Not Found",
            code="STAFF_NOT_FOUND",
            message="Staff member not found.",
        ),
    ],
)

STAFF_FORBIDDEN_RESPONSE = error_response(
    description="Only OWNER accounts may manage staff, and OWNER accounts cannot be modified here.",
    examples=[
        error_example(
            name="Owner Role Required",
            code="PERMISSION_DENIED",
            message="You do not have permission to perform this action.",
        ),
        error_example(
            name="Owner Account Protected",
            code="OWNER_ACCOUNT_PROTECTED",
            message="Owner accounts cannot be modified through staff management endpoints.",
        ),
    ],
)


list_staff_docs = extend_schema(
    operation_id="staff_list",
    tags=[StaffDocTags.DIRECTORY],
    summary="List staff accounts",
    description=(
        "Owner-only paginated list of RECEPTIONIST and TRAINER accounts (FR-OWN-01). "
        "Supports filtering by role and is_active."
    ),
    parameters=[StaffListQuerySerializer],
    responses={
        200: ok_response(
            name="StaffListSuccessEnvelope",
            description="Paginated staff list returned.",
            data_serializer=PaginatedStaffDataDocSerializer,
            default_message="Staff list retrieved successfully.",
        ),
        400: error_response(
            description="Invalid query filter (e.g., non-staff role filter).",
            examples=[
                error_example(
                    name="Invalid Staff Role Filter",
                    code="INVALID_STAFF_ROLE",
                    message="Staff role must be RECEPTIONIST or TRAINER.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_staff_docs = extend_schema(
    operation_id="staff_create",
    tags=[StaffDocTags.MANAGEMENT],
    summary="Create a new Trainer or Receptionist account",
    description=(
        "Owner-only endpoint creating a new RECEPTIONIST or TRAINER User record atomically "
        "(FR-OWN-01, BR-01), validating password strength (NFR-02) and logging staff.created."
    ),
    request=StaffCreateSerializer,
    responses={
        201: created_response(
            name="StaffCreateSuccessEnvelope",
            description="Staff account created successfully.",
            data_serializer=StaffReadSerializer,
            default_message="Staff member created successfully.",
            examples=[
                OpenApiExample(
                    name="Created Trainer",
                    value={
                        "success": True,
                        "message": "Staff member created successfully.",
                        "data": {
                            "id": 6,
                            "full_name": "Kareem Nabil",
                            "email": "kareem.trainer@liftos.gym",
                            "phone": "+201000000010",
                            "role": "TRAINER",
                            "is_active": True,
                            "created_at": "2026-12-15T10:00:00Z",
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Validation error, non-staff role, duplicate email/phone (BR-01), or weak password (NFR-02).",
            examples=[
                error_example(
                    name="Invalid Staff Role",
                    code="INVALID_STAFF_ROLE",
                    message="Staff role must be RECEPTIONIST or TRAINER.",
                ),
                error_example(
                    name="Duplicate Email (BR-01)",
                    code="DUPLICATE_EMAIL",
                    message="This email address is already in use.",
                ),
                error_example(
                    name="Duplicate Phone (BR-01)",
                    code="DUPLICATE_PHONE",
                    message="This phone number is already in use.",
                ),
                error_example(
                    name="Weak Password (NFR-02)",
                    code="WEAK_PASSWORD",
                    message="Password does not meet security requirements.",
                    details={"password": ["This password is too short. It must contain at least 8 characters."]},
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)


retrieve_staff_docs = extend_schema(
    operation_id="staff_retrieve",
    tags=[StaffDocTags.DIRECTORY],
    summary="Retrieve details of a specific staff member",
    description="Owner-only retrieval of a single RECEPTIONIST or TRAINER account (FR-OWN-01).",
    responses={
        200: ok_response(
            name="StaffRetrieveSuccessEnvelope",
            description="Staff member details returned.",
            data_serializer=StaffReadSerializer,
            default_message="Staff member retrieved successfully.",
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: STAFF_FORBIDDEN_RESPONSE,
        404: STAFF_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


update_staff_docs = extend_schema(
    operation_id="staff_partial_update",
    tags=[StaffDocTags.MANAGEMENT],
    summary="Update staff details or deactivate account",
    description=(
        "Owner-only partial update of staff details (full_name, email, phone, role) or "
        "soft-deactivation (is_active: false). Hard delete is prohibited (BR-01). "
        "Deactivating immediately bumps token_version, blacklists active refresh tokens, "
        "and logs staff.deactivated."
    ),
    request=StaffUpdateSerializer,
    responses={
        200: ok_response(
            name="StaffUpdateSuccessEnvelope",
            description="Staff member updated or deactivated successfully.",
            data_serializer=StaffReadSerializer,
            default_message="Staff member updated successfully.",
            examples=[
                OpenApiExample(
                    name="Soft-Deactivated Staff (BR-01)",
                    value={
                        "success": True,
                        "message": "Staff member updated successfully.",
                        "data": {
                            "id": 2,
                            "full_name": "Sara Mansour",
                            "email": "reception@liftos.gym",
                            "phone": "+201000000002",
                            "role": "RECEPTIONIST",
                            "is_active": False,
                            "created_at": "2026-12-10T09:15:00Z",
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Validation error, non-staff role, or BR-01 email/phone conflict.",
            examples=[
                error_example(
                    name="Invalid Staff Role",
                    code="INVALID_STAFF_ROLE",
                    message="Staff role must be RECEPTIONIST or TRAINER.",
                ),
                error_example(
                    name="Duplicate Email (BR-01)",
                    code="DUPLICATE_EMAIL",
                    message="This email address is already in use.",
                ),
                error_example(
                    name="Duplicate Phone (BR-01)",
                    code="DUPLICATE_PHONE",
                    message="This phone number is already in use.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: STAFF_FORBIDDEN_RESPONSE,
        404: STAFF_NOT_FOUND_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)