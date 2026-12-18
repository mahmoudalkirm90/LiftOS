from decimal import Decimal
from rest_framework import serializers
from apps.plans.models import SubscriptionPlan
from conf.settings import MAX_PLAN_DURATION_DAYS
from django.conf import settings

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
        
    def validate_duration_days(self,value):
         max_days=getattr(settings, "MAX_PLAN_DURATION_DAYS", 365)
         if value < 1 or value > max_days:
             raise serializers.ValidationError(f"Duration days must be between 1 and {max_days}.")
         return value
