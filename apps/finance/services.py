from datetime import date, datetime, time
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.finance.audit import FinanceAuditAction
from apps.finance.exceptions import (
    FinancialTransactionNotFoundError,
    InvalidReportDateRangeError,
    InvalidSupplyCostError,
    InvalidSupplyDecisionError,
    InvalidSupplyStatusError,
    InvalidTransactionAmountError,
    InvalidTransactionTypeError,
    SupplyRequestAlreadyDecidedError,
    SupplyRequestNotFoundError,
    TransactionAlreadyReversedError,
)
from apps.finance.models import (
    FinancialTransaction,
    SupplyRequest,
    SupplyRequestStatus,
    TransactionType,
)
from apps.subscriptions.models import Payment, Subscription, SubscriptionStatus
from apps.subscriptions.services import SubscriptionService
from apps.users.models import User
from core.audit import AuditLog, record_audit_event

ZERO = Decimal("0.00")


def _date_range_bounds(from_date: date, to_date: date) -> tuple[datetime, datetime]:
    """Convert inclusive calendar dates into timezone-aware [start, end] datetimes."""
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(from_date, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(to_date, time.max), tz)
    return start_dt, end_dt


class SupplyRequestService:
    """
    Isolated service for gym supply requests and Owner approval workflow.
    """

    @staticmethod
    def list_requests(*, status_filter: str | None = None) -> QuerySet[SupplyRequest]:
        qs = SupplyRequest.objects.select_related("requested_by", "approved_by")
        if status_filter is not None:
            if status_filter not in SupplyRequestStatus.values:
                raise InvalidSupplyStatusError()
            qs = qs.filter(status=status_filter)
        return qs.order_by("-created_at", "-id")

    @staticmethod
    def create_request(
        *,
        actor: User,
        request,
        item_name: str,
        estimated_cost: Decimal,
    ) -> SupplyRequest:
        if estimated_cost <= ZERO:
            raise InvalidSupplyCostError()
        
        # Atomic supply request operation
        with transaction.atomic():
            supply_request = SupplyRequest.objects.create(
                requested_by=actor,
                approved_by=None,
                item_name=item_name.strip(),
                estimated_cost=estimated_cost,
                status=SupplyRequestStatus.PENDING,
            )

            record_audit_event(
                request=request,
                actor=actor,
                action=FinanceAuditAction.SUPPLY_REQUEST_CREATED,
                target_model="SupplyRequest",
                target_id=supply_request.id,
                new_values={
                    "item_name": supply_request.item_name,
                    "estimated_cost": str(supply_request.estimated_cost),
                    "status": supply_request.status,
                    "requested_by_id": actor.id,
                },
            )

            return SupplyRequest.objects.select_related("requested_by", "approved_by").get(
                pk=supply_request.id
            )

    @staticmethod
    def decide_request(
        *,
        actor: User,
        request,
        supply_request_id: int,
        decision: str,
    ) -> SupplyRequest:
        """
        Owner-only approval/rejection (BR-03):
        - Locks SupplyRequest row via select_for_update() (avoids joining nullable approved_by).
        - Rejects already-decided requests with 409 Conflict.
        - On APPROVE: transitions to APPROVED and atomically appends an EXPENSE FinancialTransaction.
        """
        normalized_decision = decision.strip().upper()
        if normalized_decision not in ("APPROVE", "REJECT"):
            raise InvalidSupplyDecisionError()

        with transaction.atomic():
            try:
                supply_request = (
                    SupplyRequest.objects.select_for_update()
                    .select_related("requested_by")
                    .get(pk=supply_request_id)
                )
            except SupplyRequest.DoesNotExist:
                raise SupplyRequestNotFoundError()

            if supply_request.status != SupplyRequestStatus.PENDING:
                raise SupplyRequestAlreadyDecidedError(
                    details={"current_status": supply_request.status}
                )

            old_values = {
                "status": supply_request.status,
                "approved_by_id": supply_request.approved_by_id,
            }

            new_status = (
                SupplyRequestStatus.APPROVED
                if normalized_decision == "APPROVE"
                else SupplyRequestStatus.REJECTED
            )
            supply_request.status = new_status
            supply_request.approved_by = actor
            supply_request.save(update_fields=["status", "approved_by"])

            created_tx_id = None
            if new_status == SupplyRequestStatus.APPROVED:
                tx = FinancialTransaction.objects.create(
                    type=TransactionType.EXPENSE,
                    amount=supply_request.estimated_cost,
                    description=(
                        f"Approved supply request #{supply_request.id}: "
                        f"{supply_request.item_name}"
                    ),
                    supply_request=supply_request,
                    created_by=actor,
                )
                created_tx_id = tx.id

                record_audit_event(
                    request=request,
                    actor=actor,
                    action=FinanceAuditAction.TRANSACTION_RECORDED,
                    target_model="FinancialTransaction",
                    target_id=tx.id,
                    new_values={
                        "type": tx.type,
                        "amount": str(tx.amount),
                        "description": tx.description,
                        "supply_request_id": supply_request.id,
                        "created_by_id": actor.id,
                    },
                )

            record_audit_event(
                request=request,
                actor=actor,
                action=(
                    FinanceAuditAction.SUPPLY_REQUEST_APPROVED
                    if new_status == SupplyRequestStatus.APPROVED
                    else FinanceAuditAction.SUPPLY_REQUEST_REJECTED
                ),
                target_model="SupplyRequest",
                target_id=supply_request.id,
                old_values=old_values,
                new_values={
                    "status": supply_request.status,
                    "approved_by_id": actor.id,
                },
                metadata=(
                    {"financial_transaction_id": created_tx_id}
                    if created_tx_id is not None
                    else None
                ),
            )

            return SupplyRequest.objects.select_related(
                "requested_by",
                "approved_by",
                "financial_transaction",
            ).get(pk=supply_request.id)


class FinanceLedgerService:
    """
    Append-only financial ledger service supporting manual INCOME/EXPENSE and reversals.
    """

    @staticmethod
    def list_transactions(
        *,
        tx_type: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> QuerySet[FinancialTransaction]:
        qs = FinancialTransaction.objects.select_related(
            "created_by",
            "supply_request",
            "reversed_transaction",
        )

        if tx_type is not None:
            if tx_type not in TransactionType.values:
                raise InvalidTransactionTypeError()
            qs = qs.filter(type=tx_type)

        if from_date is not None and to_date is not None and from_date > to_date:
            raise InvalidReportDateRangeError()

        if from_date is not None:
            start_dt, _ = _date_range_bounds(from_date, from_date)
            qs = qs.filter(transaction_date__gte=start_dt)

        if to_date is not None:
            _, end_dt = _date_range_bounds(to_date, to_date)
            qs = qs.filter(transaction_date__lte=end_dt)

        return qs.order_by("-transaction_date", "-id")

    @staticmethod
    def append_transaction(
        *,
        actor: User,
        request,
        tx_type: str | None = None,
        amount: Decimal | None = None,
        description: str = "",
        reversed_transaction_id: int | None = None,
    ) -> FinancialTransaction:
        with transaction.atomic():
            if reversed_transaction_id is not None:
                # Lock target transaction row to prevent duplicate concurrent reversals
                try:
                    original = FinancialTransaction.objects.select_for_update().get(
                        pk=reversed_transaction_id
                    )
                except FinancialTransaction.DoesNotExist:
                    raise FinancialTransactionNotFoundError()

                if FinancialTransaction.objects.filter(
                    reversed_transaction=original
                ).exists():
                    raise TransactionAlreadyReversedError(
                        details={"reversed_transaction_id": original.id}
                    )

                inverse_type = (
                    TransactionType.EXPENSE
                    if original.type == TransactionType.INCOME
                    else TransactionType.INCOME
                )
                reversal_description = (
                    description.strip()
                    or f"Reversal of transaction #{original.id}: {original.description}"
                )

                try:
                    tx = FinancialTransaction.objects.create(
                        type=inverse_type,
                        amount=original.amount,
                        description=reversal_description,
                        reversed_transaction=original,
                        created_by=actor,
                    )
                except IntegrityError as exc:
                    raise TransactionAlreadyReversedError(
                        details={"reversed_transaction_id": original.id}
                    ) from exc

                record_audit_event(
                    request=request,
                    actor=actor,
                    action=FinanceAuditAction.TRANSACTION_REVERSED,
                    target_model="FinancialTransaction",
                    target_id=tx.id,
                    new_values={
                        "type": tx.type,
                        "amount": str(tx.amount),
                        "description": tx.description,
                        "reversed_transaction_id": original.id,
                        "created_by_id": actor.id,
                    },
                )
            else:
                if tx_type not in TransactionType.values:
                    raise InvalidTransactionTypeError()
                if amount is None or amount <= ZERO:
                    raise InvalidTransactionAmountError()

                tx = FinancialTransaction.objects.create(
                    type=tx_type,
                    amount=amount,
                    description=description.strip(),
                    created_by=actor,
                )

                record_audit_event(
                    request=request,
                    actor=actor,
                    action=FinanceAuditAction.TRANSACTION_RECORDED,
                    target_model="FinancialTransaction",
                    target_id=tx.id,
                    new_values={
                        "type": tx.type,
                        "amount": str(tx.amount),
                        "description": tx.description,
                        "created_by_id": actor.id,
                    },
                )

            return FinancialTransaction.objects.select_related(
                "created_by",
                "supply_request",
                "reversed_transaction",
            ).get(pk=tx.id)


class FinancialReportService:
    """
    Read-only periodic financial & subscription report generator.
    Formula: net_profit = total_income - total_expenses (computed strictly via SQL aggregates).
    """

    @staticmethod
    def generate_report(*, from_date: date, to_date: date) -> dict:
        if from_date > to_date:
            raise InvalidReportDateRangeError()

        SubscriptionService.expire_overdue_subscriptions()
        start_dt, end_dt = _date_range_bounds(from_date, to_date)

        # Single SQL aggregate query for ledger income, expenses, and approved supply spend
        ledger_agg = FinancialTransaction.objects.filter(
            transaction_date__gte=start_dt,
            transaction_date__lte=end_dt,
        ).aggregate(
            ledger_income=Coalesce(
                Sum("amount", filter=Q(type=TransactionType.INCOME)),
                Value(ZERO),
            ),
            total_expenses=Coalesce(
                Sum("amount", filter=Q(type=TransactionType.EXPENSE)),
                Value(ZERO),
            ),
            approved_supplies_expenses=Coalesce(
                Sum(
                    "amount",
                    filter=Q(type=TransactionType.EXPENSE, supply_request__isnull=False),
                ),
                Value(ZERO),
            ),
            transactions_count=Count("id"),
        )

        # Single SQL aggregate query for member subscription payment revenues
        payments_agg = Payment.objects.filter(
            paid_at__gte=start_dt,
            paid_at__lte=end_dt,
        ).aggregate(
            subscription_payments_income=Coalesce(Sum("amount"), Value(ZERO)),
            payments_count=Count("id"),
        )

        # Single SQL aggregate query for subscription breakdown (FR-OWN-04)
        subscriptions_agg = Subscription.objects.aggregate(
            active_count=Count("id", filter=Q(status=SubscriptionStatus.ACTIVE)),
            pending_count=Count("id", filter=Q(status=SubscriptionStatus.PENDING)),
            expired_count=Count("id", filter=Q(status=SubscriptionStatus.EXPIRED)),
            started_in_period=Count(
                "id",
                filter=Q(start_date__gte=from_date, start_date__lte=to_date),
            ),
        )

        ledger_income: Decimal = ledger_agg["ledger_income"]
        subscription_payments_income: Decimal = payments_agg["subscription_payments_income"]
        total_income = ledger_income + subscription_payments_income
        total_expenses: Decimal = ledger_agg["total_expenses"]
        net_profit = total_income - total_expenses

        return {
            "from_date": from_date.isoformat(),
            "to_date": to_date.isoformat(),
            "subscription_payments_income": f"{subscription_payments_income:.2f}",
            "ledger_income": f"{ledger_income:.2f}",
            "total_income": f"{total_income:.2f}",
            "approved_supplies_expenses": f"{ledger_agg['approved_supplies_expenses']:.2f}",
            "total_expenses": f"{total_expenses:.2f}",
            "net_profit": f"{net_profit:.2f}",
            "transactions_count": ledger_agg["transactions_count"],
            "payments_count": payments_agg["payments_count"],
            "subscriptions_summary": subscriptions_agg,
        }


class AuditLogService:
    """Owner-only read/filter service over core.audit.AuditLog."""

    @staticmethod
    def list_audit_logs(
        *,
        actor_id: int | None = None,
        action: str | None = None,
        target_model: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> QuerySet[AuditLog]:
        if from_date is not None and to_date is not None and from_date > to_date:
            raise InvalidReportDateRangeError()

        qs = AuditLog.objects.select_related("actor")

        if actor_id is not None:
            qs = qs.filter(actor_id=actor_id)
        if action:
            qs = qs.filter(action=action.strip())
        if target_model:
            qs = qs.filter(target_model__iexact=target_model.strip())
        if from_date is not None:
            start_dt, _ = _date_range_bounds(from_date, from_date)
            qs = qs.filter(created_at__gte=start_dt)
        if to_date is not None:
            _, end_dt = _date_range_bounds(to_date, to_date)
            qs = qs.filter(created_at__lte=end_dt)

        return qs.order_by("-created_at", "-id")