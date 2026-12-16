from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


class SubscriptionStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    ACTIVE = "ACTIVE", "Active"
    EXPIRED = "EXPIRED", "Expired"


class Subscription(models.Model):
    """
    Snapshots plan price at purchase time.
    Tracks owner-only discounts and lifecycle status (PENDING | ACTIVE | EXPIRED).
    """

    trainee = models.ForeignKey(
        "trainees.TraineeProfile",
        on_delete=models.PROTECT,
        related_name="subscriptions",
        db_index=True,
    )
    plan = models.ForeignKey(
        "plans.SubscriptionPlan",
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_subscriptions",
    )
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    price_at_purchase = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    discount_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="discounted_subscriptions",
    )
    status = models.CharField(
        max_length=20,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.PENDING,
        db_index=True,
    )

    class Meta:
        db_table = "subscriptions"
        ordering = ["-id"]

        """
        Composit indexes 
            - On trainee, status, end_date for optimize Recurring Query (Retrieves user subscriptions by status)
            - On status , end_date  for optimaze Recurring Query (Retrives expired user subscriptions)
        """
        indexes = [
            models.Index(fields=["trainee", "status", "end_date"]),
            models.Index(fields=["status", "end_date"]),
        ]

        # Dabase contraints validation Layer. 
        constraints = [
            # end_data > start_date
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="subscription_end_date_gte_start_date",
            ),

            # Double check of plan price
            models.CheckConstraint(
                condition=Q(price_at_purchase__gt=Decimal("0.00")),
                name="subscription_price_gt_zero",
            ),

            # Owner discount validation
            models.CheckConstraint(
                condition=Q(discount_amount__gte=Decimal("0.00")),
                name="subscription_discount_gte_zero",
            ),

            # Discount less or equal the the plan price (Bussinis roles)
            models.CheckConstraint(
                condition=Q(discount_amount__lte=F("price_at_purchase")),
                name="subscription_discount_lte_price",
            ),
        ]

class Payment(models.Model):
    """
    Installment or initial payment linked to a Subscription.
    """

    # one 2 many relation (Subscription can have multible payments)
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.PROTECT,
        related_name="payments",
        db_index=True,
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="received_payments",
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    paid_at = models.DateTimeField(auto_now_add=True, db_index=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "payments"
        ordering = ["-paid_at", "-id"]
        """
        Composit index
        On subscription, paid_at for optimize Recurring Query (Retrieves related payments for a subscription and paid date)
        """
        indexes = [
            models.Index(fields=["subscription", "paid_at"]),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="payment_amount_gt_zero",
            ),
        ]