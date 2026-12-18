from rest_framework.throttling import UserRateThrottle


class SupplyRequestWriteRateThrottle(UserRateThrottle):
    """Scoped throttle for submitting supply requests. """

    scope = "supply_write"


class SupplyDecisionRateThrottle(UserRateThrottle):
    """Scoped throttle for Owner supply approvals/rejections."""

    scope = "supply_decision"


class FinanceTransactionWriteRateThrottle(UserRateThrottle):
    """Scoped throttle for Owner append-only ledger writes & reversals. """

    scope = "finance_write"
