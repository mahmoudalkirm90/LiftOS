from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers

from apps.finance.api.serializers import (
    AuditLogListQuerySerializer,
    AuditLogReadSerializer,
    FinancialReportQuerySerializer,
    FinancialReportReadSerializer,
    FinancialTransactionCreateSerializer,
    FinancialTransactionListQuerySerializer,
    FinancialTransactionReadSerializer,
    SupplyRequestCreateSerializer,
    SupplyRequestDecisionSerializer,
    SupplyRequestListQuerySerializer,
    SupplyRequestReadSerializer,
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


class FinanceDocTags:
    """Logical Swagger UI tags for Section 7."""

    SUPPLIES = "Supplies"
    FINANCE = "Finance — Ledger"
    REPORTS = "Reports"
    AUDIT = "Audit Logs"


class FinancePaginationMetaDocSerializer(serializers.Serializer):
    count = serializers.IntegerField(read_only=True)
    page = serializers.IntegerField(read_only=True)
    page_size = serializers.IntegerField(read_only=True)
    total_pages = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)


class FinanceMetaWrapperDocSerializer(serializers.Serializer):
    pagination = FinancePaginationMetaDocSerializer(read_only=True)


def _paginated_response(name: str, description: str, item_serializer) -> OpenApiResponse:
    return OpenApiResponse(
        response=inline_serializer(
            name=name,
            fields={
                "success": serializers.BooleanField(default=True),
                "message": serializers.CharField(default="Data retrieved successfully."),
                "data": item_serializer(many=True, read_only=True),
                "meta": FinanceMetaWrapperDocSerializer(read_only=True),
            },
        ),
        description=description,
    )


list_supply_requests_docs = extend_schema(
    operation_id="supply_requests_list",
    tags=[FinanceDocTags.SUPPLIES],
    summary="List gym supply requests",
    description="Paginated list of supply requests for RECEPTIONIST and OWNER (filter: status).",
    parameters=[SupplyRequestListQuerySerializer],
    responses={
        200: _paginated_response(
            name="SupplyRequestListSuccessEnvelope",
            description="Supply requests retrieved.",
            item_serializer=SupplyRequestReadSerializer,
        ),
        400: error_response(
            description="Invalid status filter.",
            examples=[
                error_example(
                    name="Invalid Status",
                    code="INVALID_SUPPLY_STATUS",
                    message="Invalid supply request status. Must be PENDING, APPROVED, or REJECTED.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
    },
)


create_supply_request_docs = extend_schema(
    operation_id="supply_requests_create",
    tags=[FinanceDocTags.SUPPLIES],
    summary="Submit a new gym supply request",
    description=(
        "Creates a supply request in PENDING state (FR-REC-04, BR-03). "
        "Does not enter actual expenses until approved by the Owner."
    ),
    request=SupplyRequestCreateSerializer,
    responses={
        201: created_response(
            name="SupplyRequestCreateSuccessEnvelope",
            description="Supply request created in PENDING state.",
            data_serializer=SupplyRequestReadSerializer,
            default_message="Supply request submitted successfully.",
        ),
        400: error_response(
            description="Invalid estimated_cost (<= 0).",
            examples=[
                error_example(
                    name="Invalid Cost (BR-03)",
                    code="INVALID_SUPPLY_COST",
                    message="Estimated cost must be greater than zero.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)


decide_supply_request_docs = extend_schema(
    operation_id="supply_requests_decision",
    tags=[FinanceDocTags.SUPPLIES],
    summary="Approve or reject a pending supply request",
    description=(
        "Owner-only decision endpoint (FR-OWN-03, BR-03). Approving atomically appends "
        "an EXPENSE entry to FinancialTransaction and logs both actions to AuditLog."
    ),
    request=SupplyRequestDecisionSerializer,
    responses={
        200: ok_response(
            name="SupplyRequestDecisionSuccessEnvelope",
            description="Supply request decision recorded.",
            data_serializer=SupplyRequestReadSerializer,
            default_message="Supply request decision recorded successfully.",
        ),
        400: error_response(
            description="Invalid decision value.",
            examples=[
                error_example(
                    name="Invalid Decision",
                    code="INVALID_SUPPLY_DECISION",
                    message="Decision must be APPROVE or REJECT.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="Supply request not found.",
            examples=[
                error_example(
                    name="Not Found",
                    code="SUPPLY_REQUEST_NOT_FOUND",
                    message="Supply request not found.",
                ),
            ],
        ),
        409: error_response(
            description="Supply request was already approved or rejected.",
            examples=[
                error_example(
                    name="Already Decided",
                    code="SUPPLY_REQUEST_ALREADY_DECIDED",
                    message="This supply request has already been decided.",
                ),
            ],
        ),
        429: throttled_response("20/min per user"),
    },
)


list_transactions_docs = extend_schema(
    operation_id="finance_transactions_list",
    tags=[FinanceDocTags.FINANCE],
    summary="List append-only financial ledger transactions",
    description="Owner-only paginated view of the append-only financial ledger (FR-OWN-03).",
    parameters=[FinancialTransactionListQuerySerializer],
    responses={
        200: _paginated_response(
            name="FinancialTransactionListSuccessEnvelope",
            description="Financial transactions retrieved.",
            item_serializer=FinancialTransactionReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
    },
)


create_transaction_docs = extend_schema(
    operation_id="finance_transactions_create",
    tags=[FinanceDocTags.FINANCE],
    summary="Append an income, expense, or reversal entry",
    description=(
        "Owner-only append-only ledger endpoint (FR-OWN-03, BR-03). "
        "Supply type/amount/description for a new entry, or reversed_transaction_id to append an exact reversal."
    ),
    request=FinancialTransactionCreateSerializer,
    responses={
        201: created_response(
            name="FinancialTransactionCreateSuccessEnvelope",
            description="Financial transaction appended.",
            data_serializer=FinancialTransactionReadSerializer,
            default_message="Financial transaction appended successfully.",
        ),
        400: error_response(
            description="Invalid transaction type or amount <= 0 (BR-03).",
            examples=[
                error_example(
                    name="Invalid Amount (BR-03)",
                    code="INVALID_TRANSACTION_AMOUNT",
                    message="Transaction amount must be greater than zero.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="Target reversal transaction not found.",
            examples=[
                error_example(
                    name="Transaction Not Found",
                    code="TRANSACTION_NOT_FOUND",
                    message="Target financial transaction not found.",
                ),
            ],
        ),
        409: error_response(
            description="Target transaction has already been reversed.",
            examples=[
                error_example(
                    name="Already Reversed",
                    code="TRANSACTION_ALREADY_REVERSED",
                    message="This financial transaction has already been reversed.",
                ),
            ],
        ),
        429: throttled_response("30/min per user"),
    },
)


financial_report_docs = extend_schema(
    operation_id="reports_financial_retrieve",
    tags=[FinanceDocTags.REPORTS],
    summary="Retrieve periodic financial report and net profit",
    description=(
        "Owner-only read-only financial report (FR-OWN-04, BR-04) computing total_income, "
        "total_expenses, net_profit = total_income - total_expenses, and subscriptions summary."
    ),
    parameters=[FinancialReportQuerySerializer],
    responses={
        200: ok_response(
            name="FinancialReportSuccessEnvelope",
            description="Periodic financial report generated.",
            data_serializer=FinancialReportReadSerializer,
            default_message="Financial report generated successfully.",
        ),
        400: error_response(
            description="Missing dates or from_date > to_date.",
            examples=[
                error_example(
                    name="Invalid Date Range",
                    code="INVALID_DATE_RANGE",
                    message="from_date must be less than or equal to to_date.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
    },
)


list_audit_logs_docs = extend_schema(
    operation_id="audit_logs_list",
    tags=[FinanceDocTags.AUDIT],
    summary="List and filter append-only system audit logs",
    description=(
        "Owner-only read-only endpoint over core.audit.AuditLog (FR-OWN-05, BR-13). "
        "Filter by actor_id, action, target_model, from_date, and to_date."
    ),
    parameters=[AuditLogListQuerySerializer],
    responses={
        200: _paginated_response(
            name="AuditLogListSuccessEnvelope",
            description="Audit logs retrieved.",
            item_serializer=AuditLogReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
    },
)
