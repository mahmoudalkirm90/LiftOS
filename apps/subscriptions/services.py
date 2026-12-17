from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import DecimalField, ExpressionWrapper, F, OuterRef, QuerySet, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.plans.models import SubscriptionPlan
from apps.subscriptions.exceptions import (
    DiscountExceedsPriceError,
    DiscountExceedsRemainingBalanceError,
    InactiveSubscriptionPlanError,
    InactiveTraineeError,
    InvalidDiscountAmountError,
    InvalidPaymentAmountError,
    InvalidSubscriptionStatusError,
    PaymentExceedsRemainingBalanceError,
    SubscriptionNotFoundError,
    SubscriptionOverlapError,
    SubscriptionPlanNotFoundError,
    TraineeNotFoundError,
    SubscriptionAlreadyPaidError,
)
from apps.subscriptions.models import Payment, Subscription, SubscriptionStatus
from apps.trainees.models import TraineeProfile
from apps.users.models import User, UserRole
from apps.subscriptions.audit import SubscriptionAuditAction

from core.audit import record_audit_event

ZERO = Decimal("0.00")

def _subscription_audit_snapshot(subscription: Subscription) -> dict:
   """JSON-safe snapshot of Subscription fields for append-only AuditLog (BR-13)."""
   return {
       "trainee_id": subscription.trainee_id,
       "plan_id": subscription.plan_id,
       "created_by_id": subscription.created_by_id,
       "start_date": subscription.start_date.isoformat(),
       "end_date": subscription.end_date.isoformat(),
       "price_at_purchase": str(subscription.price_at_purchase),
       "discount_amount": str(subscription.discount_amount),
       "discount_by_id": subscription.discount_by_id,
       "status": subscription.status,
   }

def _with_financial_annotations(queryset: QuerySet[Subscription]) -> QuerySet[Subscription]:

    # Calculate the total payments related the subscription
    payments_total_subquery = (
        Payment.objects.filter(subscription_id=OuterRef("pk"))
        .values("subscription_id")
        .annotate(total=Sum("amount"))
        .values("total")[:1]
    )

    return (
        # Joint tables for avoid N + 1 query
        queryset.select_related(
            "trainee",
            "trainee__user",
            "plan",
            "created_by",
            "discount_by",
        )
        .annotate(
            total_paid=Coalesce(
                Subquery(
                    payments_total_subquery,
                    output_field=DecimalField(max_digits=10, decimal_places=2),
                ),

                # Convert Null expexted returned value to 0 
                Value(ZERO),
                output_field=DecimalField(max_digits=10, decimal_places=2),
            )
        )

        # Final step, calc the remaining balance in price of the plan 
        .annotate(
            remaining_balance=ExpressionWrapper(
                F("price_at_purchase") - F("discount_amount") - F("total_paid"),
                output_field=DecimalField(max_digits=10, decimal_places=2),
            )
        )
    )


class SubscriptionService:
    """Isolated business-logic & concurrency-safe orchestration layer for subscriptions."""

    @staticmethod
    def expire_overdue_subscriptions(*, trainee_id: int | None = None) -> int:
        today = timezone.localdate()
        qs = Subscription.objects.filter(
            status=SubscriptionStatus.ACTIVE,
            end_date__lt=today,
        )
        if trainee_id is not None:
            qs = qs.filter(trainee_id=trainee_id)
        return qs.update(status=SubscriptionStatus.EXPIRED)

    @staticmethod
    def list_subscriptions(
        *,
        trainee_id: int | None = None,
        status_filter: str | None = None,
        has_debt: bool | None = None,
    ) -> QuerySet[Subscription]:
        SubscriptionService.expire_overdue_subscriptions(trainee_id=trainee_id)
        qs = _with_financial_annotations(Subscription.objects.all())

        if trainee_id is not None:
            qs = qs.filter(trainee_id=trainee_id)
        if status_filter is not None:
            if status_filter not in SubscriptionStatus.values:
                raise InvalidSubscriptionStatusError()
            qs = qs.filter(status=status_filter)
        if has_debt is True:
            qs = qs.filter(remaining_balance__gt=ZERO)
        elif has_debt is False:
            qs = qs.filter(remaining_balance__lte=ZERO)

        return qs.order_by("-id")

    @staticmethod
    def get_annotated_subscription(subscription_id: int) -> Subscription:
        try:
            return _with_financial_annotations(Subscription.objects.all()).get(pk=subscription_id)
        except Subscription.DoesNotExist:
            raise SubscriptionNotFoundError()

    @staticmethod
    def create_subscription(
        *,
        actor: User,
        request,
        trainee_id: int,
        plan_id: int,
        initial_payment: Decimal | None = None,
        payment_notes: str = "",
    ) -> Subscription:

        # Transaction & Lock for safe financial operations. 
        with transaction.atomic():
            try:
                trainee = (
                    TraineeProfile.objects.select_for_update()
                    .select_related("user")
                    .get(pk=trainee_id)
                )

            # Check user info, acive & role is TRAINEE
            except TraineeProfile.DoesNotExist:
                raise TraineeNotFoundError()

            if not trainee.user.is_active or trainee.user.role != UserRole.TRAINEE:
                raise InactiveTraineeError()

            # Check the plan info, if exists & active
            try:
                plan = SubscriptionPlan.objects.get(pk=plan_id)
            except SubscriptionPlan.DoesNotExist:
                raise SubscriptionPlanNotFoundError()

            if not plan.is_active:
                raise InactiveSubscriptionPlanError()

            price_snapshot = plan.price
            if initial_payment is not None:
                if initial_payment <= ZERO:
                    raise InvalidPaymentAmountError()
                if initial_payment > price_snapshot:
                    raise PaymentExceedsRemainingBalanceError(
                        details={"remaining_balance": str(price_snapshot)}
                    )

            SubscriptionService.expire_overdue_subscriptions(trainee_id=trainee.id)

            today = timezone.localdate()
            latest_non_expired = (
                Subscription.objects.filter(
                    trainee=trainee,
                    status__in=(SubscriptionStatus.ACTIVE, SubscriptionStatus.PENDING),
                    end_date__gte=today,
                )
                .order_by("-end_date")
                .first()
            )

            start_date = (
                latest_non_expired.end_date + timedelta(days=1)
                if latest_non_expired is not None
                else today
            )
            end_date = start_date + timedelta(days=plan.duration_days - 1)

            has_overlap = Subscription.objects.filter(
                trainee=trainee,
                status__in=(SubscriptionStatus.ACTIVE, SubscriptionStatus.PENDING),
                start_date__lte=end_date,
                end_date__gte=start_date,
            ).exists()
            if has_overlap:
                raise SubscriptionOverlapError()

            initial_status = (
                SubscriptionStatus.ACTIVE
                if initial_payment is not None
                else SubscriptionStatus.PENDING
            )

            subscription = Subscription.objects.create(
                trainee=trainee,
                plan=plan,
                created_by=actor,
                start_date=start_date,
                end_date=end_date,
                price_at_purchase=price_snapshot,
                discount_amount=ZERO,
                discount_by=None,
                status=initial_status,
            )

            # Audit subscription
            record_audit_event(
                request=request,
                actor=actor,
                action=SubscriptionAuditAction.SUBSCRIPTION_CREATED,
                target_model="Subscription",
                target_id=subscription.id,
                new_values=_subscription_audit_snapshot(subscription),
                metadata={"is_early_renewal": latest_non_expired is not None},
            )

            if initial_payment is not None:
                payment = Payment.objects.create(
                    subscription=subscription,
                    received_by=actor,
                    amount=initial_payment,
                    notes=payment_notes.strip(),
                )

                # Audit payment
                record_audit_event(
                    request=request,
                    actor=actor,
                    action=SubscriptionAuditAction.PAYMENT_RECORDED,
                    target_model="Payment",
                    target_id=payment.id,
                    new_values={
                        "subscription_id": subscription.id,
                        "received_by_id": actor.id,
                        "amount": str(payment.amount),
                        "notes": payment.notes,
                    },
                    metadata={
                        "is_initial_payment": True,
                        "remaining_balance_after": str(price_snapshot - initial_payment),
                    },
                 )

            return SubscriptionService.get_annotated_subscription(subscription.id)

    @staticmethod
    def apply_discount(
        *,
        actor: User,
        request,
        subscription_id: int,
        discount_amount: Decimal,
    ) -> Subscription:
        if discount_amount < ZERO:
            raise InvalidDiscountAmountError()

        pre_values = {
            "discount_amount": str(subscription.discount_amount),
            "discount_by_id": subscription.discount_by_id,
        }

        with transaction.atomic():
            try:
                subscription = (

                    # Join tables avoiding N + 1
                    Subscription.objects.select_for_update()
                    .select_related("trainee", "trainee__user", "plan", "created_by")
                    .get(pk=subscription_id)
                )
            except Subscription.DoesNotExist:
                raise SubscriptionNotFoundError()

            if discount_amount > subscription.price_at_purchase:
                raise DiscountExceedsPriceError(
                    details={"price_at_purchase": str(subscription.price_at_purchase)}
                )

            total_paid = subscription.payments.aggregate(
                total=Coalesce(Sum("amount"), Value(ZERO))
            )["total"]
            max_allowed_discount = subscription.price_at_purchase - total_paid

            if discount_amount > max_allowed_discount:
                raise DiscountExceedsRemainingBalanceError(
                    details={
                        "max_allowed_discount": str(max_allowed_discount),
                        "total_paid": str(total_paid),
                    }
                )

            subscription.discount_amount = discount_amount
            subscription.discount_by = actor
            subscription.save(update_fields=["discount_amount", "discount_by"])            
            record_audit_event(
                request=request,
                actor=actor,
                action=SubscriptionAuditAction.DISCOUNT_APPLIED,
                target_model="Subscription",
                target_id=subscription.id,
                old_values=pre_values,
                new_values={
                    "discount_amount": str(subscription.discount_amount),
                    "discount_by_id": subscription.discount_by_id,
                },
                metadata={
                    "remaining_balance_after": str(
                        subscription.price_at_purchase - subscription.discount_amount - total_paid
                    )
                },
            )

            return SubscriptionService.get_annotated_subscription(subscription.id)


class PaymentService:
    """Isolated business-logic & concurrency-safe orchestration layer for payments."""
 
    @staticmethod
    def list_payments(*, subscription_id: int | None = None) -> QuerySet[Payment]:
        qs = Payment.objects.select_related(
            "subscription",
            "subscription__trainee",
            "subscription__trainee__user",
            "subscription__plan",
            "received_by",
        )
        if subscription_id is not None:
            qs = qs.filter(subscription_id=subscription_id)
        return qs.order_by("-paid_at", "-id")
 
    @staticmethod
    def record_payment(
        *,
        actor: User,
        request,
        subscription_id: int,
        amount: Decimal,
        notes: str = "",
    ) -> Payment:
        if amount <= ZERO:
            raise InvalidPaymentAmountError()
        old_status = subscription.status
        with transaction.atomic():
            try:
                subscription = (
                    Subscription.objects.select_for_update()
                    .select_related("trainee", "trainee__user", "plan", "created_by")
                    .get(pk=subscription_id)
                )
            except Subscription.DoesNotExist:
                raise SubscriptionNotFoundError()
 
            total_paid = subscription.payments.aggregate(
                total=Coalesce(Sum("amount"), Value(ZERO))
            )["total"]
            remaining_balance = (
                subscription.price_at_purchase - subscription.discount_amount - total_paid
            )
 
            if remaining_balance <= ZERO:
                raise SubscriptionAlreadyPaidError()
 
            if amount > remaining_balance:
                raise PaymentExceedsRemainingBalanceError(
                    details={"remaining_balance": str(remaining_balance)}
                )
 
            payment = Payment.objects.create(
                subscription=subscription,
                received_by=actor,
                amount=amount,
                notes=notes.strip(),
            )
 
            if subscription.status == SubscriptionStatus.PENDING:
                today = timezone.localdate()
                subscription.status = (
                    SubscriptionStatus.EXPIRED
                    if subscription.end_date < today
                    else SubscriptionStatus.ACTIVE
                )
                subscription.save(update_fields=["status"])

                # Audit paided total price of subscription
                if subscription.status == SubscriptionStatus.ACTIVE:
                    record_audit_event(
                        request=request,
                        actor=actor,
                        action=SubscriptionAuditAction.SUBSCRIPTION_ACTIVATED,
                        target_model="Subscription",
                        target_id=subscription.id,
                        old_values={"status": old_status},
                        new_values={"status": subscription.status},
                        metadata={"triggered_by_payment_id": payment.id},
                    )
            # Recorde all payments
            record_audit_event(
                request=request,
                actor=actor,
                action=SubscriptionAuditAction.PAYMENT_RECORDED,
                target_model="Payment",
                target_id=payment.id,
                new_values={
                    "subscription_id": subscription.id,
                    "received_by_id": actor.id,
                    "amount": str(payment.amount),
                    "notes": payment.notes,
                },
                metadata={
                    "remaining_balance_after": str(remaining_balance - amount),
                },
            )


            return Payment.objects.select_related(
                "subscription",
                "subscription__trainee",
                "subscription__trainee__user",
                "subscription__plan",
                "received_by",
            ).get(pk=payment.id)