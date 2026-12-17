from decimal import Decimal
 
from rest_framework import serializers
 
from apps.subscriptions.models import Payment, Subscription
 
 
class SubscriptionReadSerializer(serializers.ModelSerializer):
    """
    In services, SQL-annotated total_paid and remaining_balance to prevent N+1 queries.
    """
 
    trainee_id = serializers.IntegerField(read_only=True)
    trainee_name = serializers.CharField(source="trainee.user.full_name", read_only=True)
    plan_id = serializers.IntegerField(read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    created_by_id = serializers.IntegerField(read_only=True)
    discount_by_id = serializers.IntegerField(read_only=True, allow_null=True)
    total_paid = serializers.SerializerMethodField()
    remaining_balance = serializers.SerializerMethodField()
 
    class Meta:
        model = Subscription
        fields = (
            "id",
            "trainee_id",
            "trainee_name",
            "plan_id",
            "plan_name",
            "created_by_id",
            "start_date",
            "end_date",
            "price_at_purchase",
            "discount_amount",
            "discount_by_id",
            "total_paid",
            "remaining_balance",
            "status",
        )
        read_only_fields = fields
 
    def get_total_paid(self, obj: Subscription) -> str:
        value = getattr(obj, "total_paid", None)
        if value is None:
            value = Decimal("0.00")
        return f"{Decimal(value):.2f}"
 
    def get_remaining_balance(self, obj: Subscription) -> str:
        value = getattr(obj, "remaining_balance", None)
        if value is None:
            paid = getattr(obj, "total_paid", Decimal("0.00")) or Decimal("0.00")
            value = obj.price_at_purchase - obj.discount_amount - paid
        return f"{Decimal(value):.2f}"
 
 
class SubscriptionCreateSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/subscriptions/ (delegates BR validation to service)."""
 
    trainee_id = serializers.IntegerField(min_value=1, required=True)
    plan_id = serializers.IntegerField(min_value=1, required=True)
    initial_payment = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional initial payment to immediately activate the subscription (BR-06).",
    )
    payment_notes = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=500,
    )
 
 
class SubscriptionDiscountSerializer(serializers.Serializer):
 
    discount_amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=True,
        help_text="Discount amount in currency units (cannot exceed plan price or unpaid balance).",
    )
 
 
class SubscriptionListQuerySerializer(serializers.Serializer):
    """Documented query filters for GET /api/v1/subscriptions/."""
 
    trainee_id = serializers.IntegerField(min_value=1, required=False)
    status = serializers.CharField(
        required=False,
        help_text="Filter by PENDING, ACTIVE, or EXPIRED.",
    )
    has_debt = serializers.BooleanField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Filter subscriptions with remaining_balance > 0 when true.",
    )


class PaymentReadSerializer(serializers.ModelSerializer):
 
    subscription_id = serializers.IntegerField(read_only=True)
    trainee_id = serializers.IntegerField(source="subscription.trainee_id", read_only=True)
    trainee_name = serializers.CharField(
        source="subscription.trainee.user.full_name",
        read_only=True,
    )
    received_by_id = serializers.IntegerField(read_only=True)
    received_by_name = serializers.CharField(source="received_by.full_name", read_only=True)
    subscription_status = serializers.CharField(source="subscription.status", read_only=True)
 
    class Meta:
        model = Payment
        fields = (
            "id",
            "subscription_id",
            "trainee_id",
            "trainee_name",
            "received_by_id",
            "received_by_name",
            "amount",
            "paid_at",
            "notes",
            "subscription_status",
        )
        read_only_fields = fields
 
 
class PaymentCreateSerializer(serializers.Serializer):
 
    subscription_id = serializers.IntegerField(min_value=1, required=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
 
 
class PaymentListQuerySerializer(serializers.Serializer): 
    subscription_id = serializers.IntegerField(min_value=1, required=False)