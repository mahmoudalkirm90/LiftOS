from decimal import Decimal
from rest_framework import serializers
from apps.plans.models import SubscriptionPlan


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model=SubscriptionPlan
        fields=["id", "name", "duration_days" , "price", "is_active"]
        read_only_fields=["id"]
        
    def validate_duration_days(self, value):
            if value < 1:
                raise serializers.ValidationError("Duration days must be greater than zero.")
            return value

    def validate_price(self, value: Decimal) -> Decimal:
            if value <= Decimal("0.00"):
                raise serializers.ValidationError("The price must be greater than 0 ")
            return value
        

