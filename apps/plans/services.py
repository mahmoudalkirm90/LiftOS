from decimal import Decimal
from django.db import transaction
from apps.plans.models import SubscriptionPlan

@transaction.atomic
def create_plan(* , name: str, duration_days: int, price: Decimal, is_active: bool=True):
    subscription_plan = SubscriptionPlan.objects.create(
        name=name,
        duration_days=duration_days,
        price=price,
        is_active=is_active
    )
    return subscription_plan

@transaction.atomic
def update_plan(* , plan: SubscriptionPlan, validated_data: dict):
     for key , value in validated_data.items():
          setattr(plan, key, value)
     if validated_data:
          list(validated_data.keys())

     plan.save(update_fields=validated_data.keys())
     return plan

