from rest_framework import serializers

from apps.finance.models import FinancialTransaction, SupplyRequest
from core.audit import AuditLog


class SupplyRequestReadSerializer(serializers.ModelSerializer):
    """Output serializer strictly matching the LiftOS ERD SupplyRequest table."""

    requested_by_id = serializers.IntegerField(read_only=True)
    requested_by_name = serializers.CharField(source="requested_by.full_name", read_only=True)
    approved_by_id = serializers.IntegerField(read_only=True, allow_null=True)
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = SupplyRequest
        fields = (
            "id",
            "requested_by_id",
            "requested_by_name",
            "approved_by_id",
            "approved_by_name",
            "item_name",
            "estimated_cost",
            "status",
            "created_at",
        )
        read_only_fields = fields

    def get_approved_by_name(self, obj: SupplyRequest) -> str | None:
        return obj.approved_by.full_name if obj.approved_by else None


class SupplyRequestCreateSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/supply-requests/."""

    item_name = serializers.CharField(max_length=200, required=True)
    estimated_cost = serializers.DecimalField(max_digits=10, decimal_places=2, required=True)


class SupplyRequestDecisionSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/supply-requests/{id}/decision/ (OWNER only)."""

    decision = serializers.CharField(
        required=True,
        help_text="APPROVE (auto-appends EXPENSE transaction) or REJECT.",
    )


class SupplyRequestListQuerySerializer(serializers.Serializer):
    """Query filters for GET /api/v1/supply-requests/."""

    status = serializers.CharField(
        required=False,
        help_text="Filter by PENDING, APPROVED, or REJECTED.",
    )


class FinancialTransactionReadSerializer(serializers.ModelSerializer):
    """Output serializer strictly matching the LiftOS ERD FinancialTransaction table."""

    supply_request_id = serializers.IntegerField(read_only=True, allow_null=True)
    reversed_transaction_id = serializers.IntegerField(read_only=True, allow_null=True)
    created_by_id = serializers.IntegerField(read_only=True)
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True)

    class Meta:
        model = FinancialTransaction
        fields = (
            "id",
            "type",
            "amount",
            "description",
            "supply_request_id",
            "reversed_transaction_id",
            "created_by_id",
            "created_by_name",
            "transaction_date",
        )
        read_only_fields = fields


class FinancialTransactionCreateSerializer(serializers.Serializer):
    """
    Input serializer for POST /api/v1/finance/transactions/.
    Either supply (type, amount, description) for a standard entry OR reversed_transaction_id for a reversal.
    """

    type = serializers.CharField(required=False, allow_null=True, default=None)
    amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        default=None,
    )
    description = serializers.CharField(required=False, allow_blank=True, default="", max_length=1000)
    reversed_transaction_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
        default=None,
    )

    def validate(self, attrs):
        if attrs.get("reversed_transaction_id") is None:
            if not attrs.get("type"):
                raise serializers.ValidationError({"type": "This field is required when not reversing a transaction."})
            if attrs.get("amount") is None:
                raise serializers.ValidationError({"amount": "This field is required when not reversing a transaction."})
            if not attrs.get("description", "").strip():
                raise serializers.ValidationError({"description": "Description is required."})
        return attrs


class FinancialTransactionListQuerySerializer(serializers.Serializer):
    """Query filters for GET /api/v1/finance/transactions/."""

    type = serializers.CharField(required=False, help_text="Filter by INCOME or EXPENSE.")
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)


class FinancialReportQuerySerializer(serializers.Serializer):
    """Query parameters for GET /api/v1/reports/financial/."""

    from_date = serializers.DateField(required=True)
    to_date = serializers.DateField(required=True)


class SubscriptionsReportSummarySerializer(serializers.Serializer):
    active_count = serializers.IntegerField(read_only=True)
    pending_count = serializers.IntegerField(read_only=True)
    expired_count = serializers.IntegerField(read_only=True)
    started_in_period = serializers.IntegerField(read_only=True)


class FinancialReportReadSerializer(serializers.Serializer):
    """Read-only periodic financial report payload (FR-OWN-04, BR-04)."""

    from_date = serializers.DateField(read_only=True)
    to_date = serializers.DateField(read_only=True)
    subscription_payments_income = serializers.CharField(read_only=True)
    ledger_income = serializers.CharField(read_only=True)
    total_income = serializers.CharField(read_only=True)
    approved_supplies_expenses = serializers.CharField(read_only=True)
    total_expenses = serializers.CharField(read_only=True)
    net_profit = serializers.CharField(read_only=True)
    transactions_count = serializers.IntegerField(read_only=True)
    payments_count = serializers.IntegerField(read_only=True)
    subscriptions_summary = SubscriptionsReportSummarySerializer(read_only=True)


class AuditLogReadSerializer(serializers.ModelSerializer):
    """Read-only serializer for append-only core.audit.AuditLog (FR-OWN-05, BR-13)."""

    actor_id = serializers.IntegerField(read_only=True, allow_null=True)
    actor_name = serializers.SerializerMethodField()
    actor_role = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor_id",
            "actor_name",
            "actor_role",
            "action",
            "target_model",
            "target_id",
            "old_values",
            "new_values",
            "metadata",
            "ip_address",
            "created_at",
        )
        read_only_fields = fields

    def get_actor_name(self, obj: AuditLog) -> str | None:
        return obj.actor.full_name if obj.actor else None

    def get_actor_role(self, obj: AuditLog) -> str | None:
        return obj.actor.role if obj.actor else None


class AuditLogListQuerySerializer(serializers.Serializer):
    """Query filters for GET /api/v1/audit-logs/ (actor, action, target_model, date range)."""

    actor_id = serializers.IntegerField(min_value=1, required=False)
    action = serializers.CharField(required=False)
    target_model = serializers.CharField(required=False)
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)
