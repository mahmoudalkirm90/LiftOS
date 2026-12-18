from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.finance.exceptions import FinancialTransactionImmutableError


class SupplyRequestStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class TransactionType(models.TextChoices):
    INCOME = "INCOME", "Income"
    EXPENSE = "EXPENSE", "Expense"


class SupplyRequest(models.Model):
    """
    Gym supply/equipment procurement request submitted by Receptionist or Owner.
    Never enters actual expenses until approved by the Gym Owner.
    """

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_supplies",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="decided_supplies",
    )
    item_name = models.CharField(max_length=200)
    estimated_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    status = models.CharField(
        max_length=20,
        choices=SupplyRequestStatus.choices,
        default=SupplyRequestStatus.PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "supply_requests"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(estimated_cost__gt=Decimal("0.00")),
                name="supply_request_estimated_cost_gt_zero",
            ),
        ]

class AppendOnlyFinancialQuerySet(models.QuerySet):
    """ Enforces Append-Only immutability on bulk ORM operations. """

    def update(self, **kwargs):
        raise FinancialTransactionImmutableError(
            message="FinancialTransaction ledger is append-only and cannot be updated."
        )

    def delete(self):
        raise FinancialTransactionImmutableError(
            message="FinancialTransaction ledger is append-only and cannot be deleted."
        )


class FinancialTransaction(models.Model):
    """
    Append-only financial ledger table.
    Corrections MUST be recorded as reversal entries via reversed_transaction_id.
    """

    type = models.CharField(
        max_length=20,
        choices=TransactionType.choices,
        db_index=True,
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    description = models.TextField()
    supply_request = models.OneToOneField(
        SupplyRequest,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_transaction",
    )
    reversed_transaction = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversal_entry",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="financial_transactions",
    )
    transaction_date = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AppendOnlyFinancialQuerySet.as_manager()

    class Meta:
        db_table = "financial_transactions"
        ordering = ["-transaction_date", "-id"]
        indexes = [
            models.Index(fields=["type", "transaction_date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="financial_transaction_amount_gt_zero",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise FinancialTransactionImmutableError(
                message="FinancialTransaction records are immutable once written; append a reversal instead."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise FinancialTransactionImmutableError(
            message="FinancialTransaction records cannot be deleted; append a reversal instead."
        )