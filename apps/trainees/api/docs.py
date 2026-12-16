from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers

from apps.trainees.api.serializers import (
    TraineeCreateSerializer,
    TraineeListQuerySerializer,
    TraineeReadSerializer,
    TraineeUpdateSerializer,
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


class TraineeDocTags:
    """Logical Swagger UI tags grouping the documented /api/v1/trainees/ endpoints."""

    DIRECTORY = "Trainees — Directory"
    MANAGEMENT = "Trainees — Management"


class PaginationMetaDocSerializer(serializers.Serializer):
    """Matches core.pagination.StandardPagination meta.pagination structure."""

    count = serializers.IntegerField(read_only=True)
    page = serializers.IntegerField(read_only=True)
    page_size = serializers.IntegerField(read_only=True)
    total_pages = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)


PaginatedTraineeListEnvelopeDocSerializer = inline_serializer(
    name="TraineeListSuccessEnvelope",
    fields={
        "success": serializers.BooleanField(default=True),
        "message": serializers.CharField(default="Data retrieved successfully."),
        "data": TraineeReadSerializer(many=True, read_only=True),
        "meta": inline_serializer(
            name="TraineeListPaginationMeta",
            fields={"pagination": PaginationMetaDocSerializer(read_only=True)},
        ),
    },
)


TRAINEE_NOT_FOUND_RESPONSE = error_response(
    description="Trainee profile ID does not exist.",
    examples=[
        error_example(
            name="Trainee Not Found",
            code="TRAINEE_NOT_FOUND",
            message="Trainee not found.",
        ),
    ],
)


list_trainees_docs = extend_schema(
    operation_id="trainees_list",
    tags=[TraineeDocTags.DIRECTORY],
    summary="List trainee accounts and profiles",
    description=(
        "Paginated list of trainees accessible to RECEPTIONIST and OWNER (FR-REC-01, FR-REC-03). "
        "Supports filtering by search (full_name, email, phone) and subscription_status "
        "(TODO hook awaiting apps.subscriptions). Uses select_related to avoid N+1 queries."
    ),
    parameters=[TraineeListQuerySerializer],
    responses={
        200: OpenApiResponse(
            response=PaginatedTraineeListEnvelopeDocSerializer,
            description="Paginated trainee list returned.",
        ),
        400: error_response(
            description="Invalid query filter (e.g., unsupported subscription_status).",
            examples=[
                error_example(
                    name="Invalid Subscription Status Filter",
                    code="INVALID_SUBSCRIPTION_STATUS",
                    message="Invalid subscription_status filter. Allowed values: PENDING, ACTIVE, EXPIRED, NONE.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_trainee_docs = extend_schema(
    operation_id="trainees_create",
    tags=[TraineeDocTags.MANAGEMENT],
    summary="Register a new trainee account and profile",
    description=(
        "Atomically creates a TRAINEE User and TraineeProfile (with optional physical "
        "measurements and optional active trainer assignment) for RECEPTIONIST or OWNER "
        "(FR-REC-01, BR-01, BR-05, NFR-02). Logs trainee.created in AuditLog."
    ),
    request=TraineeCreateSerializer,
    responses={
        201: created_response(
            name="TraineeCreateSuccessEnvelope",
            description="Trainee account and profile created successfully.",
            data_serializer=TraineeReadSerializer,
            default_message="Trainee registered successfully.",
            examples=[
                OpenApiExample(
                    name="Registered Trainee",
                    value={
                        "success": True,
                        "message": "Trainee registered successfully.",
                        "data": {
                            "id": 1,
                            "user": {
                                "id": 7,
                                "full_name": "Omar Al-Hassan",
                                "email": "omar.trainee@liftos.gym",
                                "phone": "+963900000011",
                                "role": "TRAINEE",
                                "is_active": True,
                                "created_at": "2026-12-16T10:00:00Z",
                            },
                            "trainer": {
                                "id": 3,
                                "full_name": "Mahmoud",
                                "email": "trainer@liftos.gym",
                                "phone": "+963900000003",
                                "is_active": True,
                            },
                            "weight_kg": "82.50",
                            "body_mass": "24.30",
                            "daily_calories": 2600,
                            "subscription_status": None,
                            "updated_at": "2026-12-16T10:00:00Z",
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Validation error, duplicate email/phone (BR-01), weak password (NFR-02), invalid measurements, or invalid/inactive trainer (BR-05).",
            examples=[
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
                    name="Inactive Trainer (BR-05)",
                    code="INACTIVE_TRAINER",
                    message="Cannot assign a trainee to a deactivated trainer account.",
                ),
                error_example(
                    name="Invalid Measurement",
                    code="INVALID_MEASUREMENT",
                    message="Physical measurements must be positive numbers greater than zero.",
                    details={"weight_kg": ["Weight must be greater than zero."]},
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


retrieve_trainee_docs = extend_schema(
    operation_id="trainees_retrieve",
    tags=[TraineeDocTags.DIRECTORY],
    summary="Retrieve trainee details and subscription status",
    description=(
        "Retrieves a single trainee profile by TraineeProfile.id along with nested "
        "user account, assigned trainer, physical measurements, and subscription_status "
        "(TODO hook awaiting apps.subscriptions)."
    ),
    responses={
        200: ok_response(
            name="TraineeRetrieveSuccessEnvelope",
            description="Trainee details returned.",
            data_serializer=TraineeReadSerializer,
            default_message="Trainee retrieved successfully.",
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


update_trainee_docs = extend_schema(
    operation_id="trainees_partial_update",
    tags=[TraineeDocTags.MANAGEMENT],
    summary="Assign trainer, update basic details, or deactivate trainee",
    description=(
        "Partially updates trainee basic user fields (full_name, email, phone), assigns or "
        "unassigns an active trainer (trainer_id, BR-05), or soft-deactivates/reactivates "
        "the account (is_active, BR-01). Hard delete is prohibited (405). "
        "Deactivation bumps token_version and immediately blacklists all active refresh tokens."
    ),
    request=TraineeUpdateSerializer,
    responses={
        200: ok_response(
            name="TraineeUpdateSuccessEnvelope",
            description="Trainee updated successfully.",
            data_serializer=TraineeReadSerializer,
            default_message="Trainee updated successfully.",
        ),
        400: error_response(
            description="Validation error, BR-01 email/phone conflict, or BR-05 invalid/inactive trainer.",
            examples=[
                error_example(
                    name="Invalid Trainer (BR-05)",
                    code="INVALID_TRAINER",
                    message="Selected user is not a valid trainer.",
                ),
                error_example(
                    name="Inactive Trainer (BR-05)",
                    code="INACTIVE_TRAINER",
                    message="Cannot assign a trainee to a deactivated trainer account.",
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
        403: FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)
