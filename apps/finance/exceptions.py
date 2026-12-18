from rest_framework import status

from core.exceptions import BusinessRuleError

from rest_framework import status

class SupplyRequestNotFoundError(BusinessRuleError):
    """Raised when a supply request ID does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Supply request not found."
    default_code = "SUPPLY_REQUEST_NOT_FOUND"


class InvalidSupplyCostError(BusinessRuleError):
    """Raised when estimated_cost is zero or negative."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Estimated cost must be greater than zero."
    default_code = "INVALID_SUPPLY_COST"


class InvalidSupplyStatusError(BusinessRuleError):
    """Raised when an invalid supply status filter is passed."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid supply request status. Must be PENDING, APPROVED, or REJECTED."
    default_code = "INVALID_SUPPLY_STATUS"


class InvalidSupplyDecisionError(BusinessRuleError):
    """Raised when decision is not APPROVE or REJECT."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Decision must be APPROVE or REJECT."
    default_code = "INVALID_SUPPLY_DECISION"


class SupplyRequestAlreadyDecidedError(BusinessRuleError):
    """Raised when attempting to decide a supply request that is no longer PENDING (409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "This supply request has already been decided."
    default_code = "SUPPLY_REQUEST_ALREADY_DECIDED"


class FinancialTransactionImmutableError(BusinessRuleError):
    """Raised on any attempt to update or delete an append-only FinancialTransaction."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Financial transactions are append-only and cannot be modified or deleted."
    default_code = "FINANCIAL_TRANSACTION_IMMUTABLE"


class InvalidTransactionTypeError(BusinessRuleError):
    """Raised when transaction type is not INCOME or EXPENSE."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Transaction type must be INCOME or EXPENSE."
    default_code = "INVALID_TRANSACTION_TYPE"


class InvalidTransactionAmountError(BusinessRuleError):
    """Raised when a financial transaction amount is zero or negative."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Transaction amount must be greater than zero."
    default_code = "INVALID_TRANSACTION_AMOUNT"


class FinancialTransactionNotFoundError(BusinessRuleError):
    """Raised when reversed_transaction_id does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Target financial transaction not found."
    default_code = "TRANSACTION_NOT_FOUND"


class TransactionAlreadyReversedError(BusinessRuleError):
    """Raised when attempting to reverse a transaction that already has a reversal entry (409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "This financial transaction has already been reversed."
    default_code = "TRANSACTION_ALREADY_REVERSED"


class InvalidReportDateRangeError(BusinessRuleError):
    """Raised when from_date is after to_date in GET /api/v1/reports/financial/."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "from_date must be less than or equal to to_date."
    default_code = "INVALID_DATE_RANGE"



class FinancialTransactionImmutableError(BusinessRuleError):
    """Raised on any attempt to update or delete an append-only FinancialTransaction."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Financial transactions are append-only and cannot be modified or deleted."
    default_code = "FINANCIAL_TRANSACTION_IMMUTABLE"