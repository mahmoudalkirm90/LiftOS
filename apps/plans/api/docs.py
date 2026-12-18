from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework import serializers

from apps.plans.api.serializers import SubscriptionPlanSerializer
from core.docs import (
    FORBIDDEN_RESPONSE,
    UNAUTHORIZED_RESPONSE,
    created_response,
    error_example,
    error_response,
    ok_response,
    throttled_response,
)


class PlansDocTags:
    """Logical Swagger UI tags grouping the documented /api/v1/plans/ endpoints."""

    DIRECTORY = "Plans — Directory"
    MANAGEMENT = "Plans — Management"


class PaginatedPlanDataDocSerializer(serializers.Serializer):
    """Matches core.pagination.StandardPagination payload inside LiftOS envelope."""

    count = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)
    results = SubscriptionPlanSerializer(many=True, read_only=True)


PLAN_NOT_FOUND_RESPONSE = error_response(
    description="Subscription plan with the given ID was not found.",
    examples=[
        error_example(
            name="Plan Not Found",
            code="NOT_FOUND",
            message="No SubscriptionPlan matches the given query.",
        ),
    ],
)


list_plans_docs = extend_schema(
    operation_id="plans_list",
    tags=[PlansDocTags.DIRECTORY],
    summary="List subscription plans",
    description=(
        "Paginated list of subscription plans accessible by Receptionists and Owners. "
        "Supports optional filtering by active status using the is_active query parameter."
    ),
    parameters=[
        OpenApiParameter(
            name="is_active",
            type=OpenApiTypes.BOOL,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Filter plans by active status (true or false).",
        ),
    ],
    responses={
        200: ok_response(
            name="PlanListSuccessEnvelope",
            description="Paginated subscription plans list returned.",
            data_serializer=PaginatedPlanDataDocSerializer,
            default_message="Subscription plans retrieved successfully.",
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_plan_docs = extend_schema(
    operation_id="plans_create",
    tags=[PlansDocTags.MANAGEMENT],
    summary="Create a new subscription plan",
    description=(
        "Owner-only endpoint creating a new subscription plan atomically. "
        "Validates that duration_days is between 1 and MAX_PLAN_DURATION_DAYS."
    ),
    request=SubscriptionPlanSerializer,
    responses={
        201: created_response(
            name="PlanCreateSuccessEnvelope",
            description="Subscription plan created successfully.",
            data_serializer=SubscriptionPlanSerializer,
            default_message="Subscription plan created successfully.",
            examples=[
                OpenApiExample(
                    name="Created Plan",
                    value={
                        "success": True,
                        "message": "Subscription plan created successfully.",
                        "data": {
                            "id": 1,
                            "name": "Monthly Gold",
                            "duration_days": 30,
                            "price": "50.00",
                            "is_active": True,
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Validation error (e.g., duration_days out of allowed range, invalid price, or missing fields).",
            examples=[
                error_example(
                    name="Invalid Duration Days",
                    code="VALIDATION_ERROR",
                    message="Validation failed.",
                    details={
                        "duration_days": [
                            "Duration days must be between 1 and 365."
                        ]
                    },
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


update_plan_docs = extend_schema(
    operation_id="plans_partial_update",
    tags=[PlansDocTags.MANAGEMENT],
    summary="Update or deactivate a subscription plan",
    description=(
        "Owner-only partial update of an existing subscription plan "
        "(name, duration_days, price) or soft-deactivation via is_active=false."
    ),
    request=SubscriptionPlanSerializer,
    responses={
        200: ok_response(
            name="PlanUpdateSuccessEnvelope",
            description="Subscription plan updated or deactivated successfully.",
            data_serializer=SubscriptionPlanSerializer,
            default_message="Subscription plan updated successfully.",
            examples=[
                OpenApiExample(
                    name="Deactivated Plan",
                    value={
                        "success": True,
                        "message": "Subscription plan updated successfully.",
                        "data": {
                            "id": 1,
                            "name": "Monthly Gold",
                            "duration_days": 30,
                            "price": "50.00",
                            "is_active": False,
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Validation error (e.g., duration_days out of allowed range or invalid price).",
            examples=[
                error_example(
                    name="Invalid Duration Days",
                    code="VALIDATION_ERROR",
                    message="Validation failed.",
                    details={
                        "duration_days": [
                            "Duration days must be between 1 and 365."
                        ]
                    },
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: PLAN_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)