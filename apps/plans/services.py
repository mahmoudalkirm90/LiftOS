from decimal import Decimal
from django.db import transaction
from apps.plans.models import SubscriptionPlan
from django.conf import settings
from django.core.exceptions import ValidationError
from apps.plans.audit import PlanAuditAction
from core.audit import snapshot_fields , record_audit_event
from apps.users.models import User

TRACKED_PLAN_FIELDS = ("name" , "duration_days"  ,"price" , "is_active")

def _validate_duration_days(duration_days: int) -> None :
    max_days = getattr(settings, "MAX_PLAN_DURATION_DAYS", 365)
    if duration_days < 1 or duration_days > max_days:
        raise ValidationError({"duration_days": f"Duration days must be between 1 and {max_days}."})

@transaction.atomic
def create_plan(* , request , actor : User , name: str, duration_days: int, price: Decimal, is_active: bool=True ):
     _validate_duration_days(duration_days)
     subscription_plan = SubscriptionPlan.objects.create(
        name=name,
        duration_days=duration_days,
        price=price,
        is_active=is_active
    )
     record_audit_event(request=request , actor=actor , action=PlanAuditAction.CREATED , target_id=subscription_plan.id , new_values=snapshot_fields(subscription_plan , TRACKED_PLAN_FIELDS) , target_model="SubscriptionPlan")
     return subscription_plan

@transaction.atomic
def update_plan(* , request , actor : User ,plan: SubscriptionPlan, validated_data: dict):
     
     if 'duration_days' in validated_data:
         _validate_duration_days(validated_data['duration_days'])
     old_values=snapshot_fields(plan , TRACKED_PLAN_FIELDS)
     was_active= plan.is_active
     for key , value in validated_data.items():
          setattr(plan, key, value)
     if validated_data:
          updated_fields = list(validated_data.keys())
          updated_fields.append('updated_at')
          plan.save(update_fields=updated_fields)
          if was_active and plan.is_active==False:
               audit_action=PlanAuditAction.DEACTIVATED
          elif was_active==False and plan.is_active==True:
               audit_action=PlanAuditAction.REACTIVATED
          else:
               audit_action=PlanAuditAction.UPDATED

          record_audit_event(
          request=request,
          actor=actor,
          action=audit_action,
          target_model="SubscriptionPlan",
          target_id=plan.id,
          old_values=old_values,
          new_values=snapshot_fields(plan, TRACKED_PLAN_FIELDS),
          )
     return plan


     