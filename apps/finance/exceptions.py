from rest_framework import status

from core.exceptions import BusinessRuleError

class FinancialTransactionImmutableError(BusinessRuleError):
    """Raised on any attempt to update or delete an append-only FinancialTransaction."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Financial transactions are append-only and cannot be modified or deleted."
    default_code = "FINANCIAL_TRANSACTION_IMMUTABLE"