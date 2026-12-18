class FinanceAuditAction:
    """Domain-scoped audit event names for apps.finance."""

    SUPPLY_REQUEST_CREATED = "supply_request.created"
    SUPPLY_REQUEST_APPROVED = "supply_request.approved"
    SUPPLY_REQUEST_REJECTED = "supply_request.rejected"
    TRANSACTION_RECORDED = "finance.transaction_recorded"
    TRANSACTION_REVERSED = "finance.transaction_reversed"
