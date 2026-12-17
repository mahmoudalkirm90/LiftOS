from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers

from apps.subscriptions.api.serializers import (
    PaymentCreateSerializer,
    PaymentListQuerySerializer,
    PaymentReadSerializer,
    SubscriptionCreateSerializer,
    SubscriptionDiscountSerializer,
    SubscriptionListQuerySerializer,
    SubscriptionReadSerializer,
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


class SubscriptionDocTags:
    """Logical Swagger UI tags for Section 5 (Subscriptions & Payments)."""

    SUBSCRIPTIONS = "Subscriptions"
    PAYMENTS = "Payments"


class PaginationMetaDocSerializer(serializers.Serializer):
    """Matches core.pagination.StandardPagination meta.pagination object."""

    count = serializers.IntegerField(read_only=True)
    page = serializers.IntegerField(read_only=True)
    page_size = serializers.IntegerField(read_only=True)
    total_pages = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)


class MetaWrapperDocSerializer(serializers.Serializer):
    pagination = PaginationMetaDocSerializer(read_only=True)


def _paginated_response(name: str, description: str, item_serializer) -> OpenApiResponse:
    return OpenApiResponse(
        response=inline_serializer(
            name=name,
            fields={
                "success": serializers.BooleanField(default=True),
                "message": serializers.CharField(default="Data retrieved successfully."),
                "data": item_serializer(many=True, read_only=True),
                "meta": MetaWrapperDocSerializer(read_only=True),
            },
        ),
        description=description,
    )


list_subscriptions_docs = extend_schema(
    operation_id="subscriptions_list",
    tags=[SubscriptionDocTags.SUBSCRIPTIONS],
    summary="List subscriptions with balance & debt filtering",
    description=(
        "Paginated list of trainee subscriptions for RECEPTIONIST and OWNER "
        "(FR-REC-01..03, BR-06, BR-11). Automatically transitions overdue ACTIVE "
        "subscriptions to EXPIRED and annotates total_paid and remaining_balance in SQL."
    ),
    parameters=[SubscriptionListQuerySerializer],
    responses={
        200: _paginated_response(
            name="SubscriptionListSuccessEnvelope",
            description="Paginated list of subscriptions returned.",
            item_serializer=SubscriptionReadSerializer,
        ),
        400: error_response(
            description="Invalid status or query parameter.",
            examples=[
                error_example(
                    name="Invalid Subscription Status",
                    code="INVALID_SUBSCRIPTION_STATUS",
                    message="Invalid subscription status. Must be PENDING, ACTIVE, or EXPIRED.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_subscription_docs = extend_schema(
    operation_id="subscriptions_create",
    tags=[SubscriptionDocTags.SUBSCRIPTIONS],
    summary="Create or early-renew a trainee subscription",
    description=(
        "Creates a new subscription atomically for RECEPTIONIST or OWNER "
        "(FR-REC-01, BR-02, BR-05, BR-06). Snapshots plan price at purchase time, "
        "auto-chains start_date after the current active/pending subscription on early renewal, "
        "and activates immediately only when initial_payment is supplied."
    ),
    request=SubscriptionCreateSerializer,
    responses={
        201: created_response(
            name="SubscriptionCreateSuccessEnvelope",
            description="Subscription created successfully.",
            data_serializer=SubscriptionReadSerializer,
            default_message="Subscription created successfully.",
            examples=[
                OpenApiExample(
                    name="Created Active Subscription (With Initial Payment)",
                    value={
                        "success": True,
                        "message": "Subscription created successfully.",
                        "data": {
                            "id": 1,
                            "trainee_id": 1,
                            "trainee_name": "Mahmoud Al-Kirm",
                            "plan_id": 1,
                            "plan_name": "Monthly Standard",
                            "created_by_id": 2,
                            "start_date": "2026-12-16",
                            "end_date": "2027-01-14",
                            "price_at_purchase": "50.00",
                            "discount_amount": "0.00",
                            "discount_by_id": None,
                            "total_paid": "25.00",
                            "remaining_balance": "25.00",
                            "status": "ACTIVE",
                        },
                    },
                    response_only=True,
                ),
            ],
        ),
        400: error_response(
            description="Business rule violation (inactive trainee/plan, overlap, invalid initial payment).",
            examples=[
                error_example(
                    name="Inactive Plan",
                    code="INACTIVE_SUBSCRIPTION_PLAN",
                    message="Cannot subscribe to an inactive subscription plan.",
                ),
                error_example(
                    name="Payment Exceeds Plan Price (BR-06)",
                    code="PAYMENT_EXCEEDS_REMAINING_BALANCE",
                    message="Payment amount exceeds the remaining balance.",
                    details={"remaining_balance": "50.00"},
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="Trainee or subscription plan not found.",
            examples=[
                error_example(
                    name="Trainee Not Found",
                    code="TRAINEE_NOT_FOUND",
                    message="Trainee profile not found.",
                ),
                error_example(
                    name="Plan Not Found",
                    code="PLAN_NOT_FOUND",
                    message="Subscription plan not found.",
                ),
            ],
        ),
        429: throttled_response("30/min per user"),
    },
)


apply_discount_docs = extend_schema(
    operation_id="subscriptions_apply_discount",
    tags=[SubscriptionDocTags.SUBSCRIPTIONS],
    summary="Apply an Owner-only discount to a subscription",
    description=(
        "Restricted to OWNER only (FR-OWN-02, BR-02). Locks the subscription row, "
        "validates 0 <= discount_amount <= price_at_purchase and ensures remaining balance "
        "cannot go negative, then logs subscription.discount_applied."
    ),
    request=SubscriptionDiscountSerializer,
    responses={
        200: ok_response(
            name="SubscriptionDiscountSuccessEnvelope",
            description="Discount applied successfully.",
            data_serializer=SubscriptionReadSerializer,
            default_message="Subscription discount applied successfully.",
        ),
        400: error_response(
            description="Discount violates BR-02 or exceeds unpaid balance.",
            examples=[
                error_example(
                    name="Discount Exceeds Price (BR-02)",
                    code="DISCOUNT_EXCEEDS_PRICE",
                    message="Discount amount cannot exceed the subscription price.",
                    details={"price_at_purchase": "50.00"},
                ),
                error_example(
                    name="Discount Exceeds Unpaid Balance",
                    code="DISCOUNT_EXCEEDS_REMAINING_BALANCE",
                    message="Discount amount cannot exceed the unpaid balance after recorded payments.",
                    details={"max_allowed_discount": "25.00", "total_paid": "25.00"},
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="Subscription not found.",
            examples=[
                error_example(
                    name="Subscription Not Found",
                    code="SUBSCRIPTION_NOT_FOUND",
                    message="Subscription not found.",
                ),
            ],
        ),
        429: throttled_response("20/min per user"),
    },
)


list_payments_docs = extend_schema(
    operation_id="payments_list",
    tags=[SubscriptionDocTags.PAYMENTS],
    summary="List recorded payments",
    description="Paginated list of subscription payments for RECEPTIONIST and OWNER (filter: subscription_id).",
    parameters=[PaymentListQuerySerializer],
    responses={
        200: _paginated_response(
            name="PaymentListSuccessEnvelope",
            description="Paginated list of payments returned.",
            item_serializer=PaymentReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_payment_docs = extend_schema(
    operation_id="payments_create",
    tags=[SubscriptionDocTags.PAYMENTS],
    summary="Record a subscription payment",
    description=(
        "Atomically records an initial or installment payment (FR-REC-02, BR-06). "
        "Locks the subscription row, validates 0 < amount <= remaining_balance, "
        "activates PENDING subscriptions, and logs payment.recorded."
    ),
    request=PaymentCreateSerializer,
    responses={
        201: created_response(
            name="PaymentCreateSuccessEnvelope",
            description="Payment recorded successfully.",
            data_serializer=PaymentReadSerializer,
            default_message="Payment recorded successfully.",
        ),
        400: error_response(
            description="Zero/negative payment, already fully paid, or overpayment (BR-06).",
            examples=[
                error_example(
                    name="Invalid Payment Amount (BR-06)",
                    code="INVALID_PAYMENT_AMOUNT",
                    message="Payment amount must be greater than zero.",
                ),
                error_example(
                    name="Already Paid in Full (BR-06)",
                    code="SUBSCRIPTION_ALREADY_PAID",
                    message="Subscription has already been paid in full.",
                ),
                error_example(
                    name="Overpayment Rejected (BR-06)",
                    code="PAYMENT_EXCEEDS_REMAINING_BALANCE",
                    message="Payment amount exceeds the remaining balance.",
                    details={"remaining_balance": "25.00"},
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="Subscription not found.",
            examples=[
                error_example(
                    name="Subscription Not Found",
                    code="SUBSCRIPTION_NOT_FOUND",
                    message="Subscription not found.",
                ),
            ],
        ),
        429: throttled_response("40/min per user"),
    },
)
