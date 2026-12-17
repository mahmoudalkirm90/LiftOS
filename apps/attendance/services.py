from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.attendance.exceptions import (
    AttendanceTraineeNotFoundError,
    DuplicateDailyAttendanceError,
    InactiveTraineeCheckInError,
    NoActiveSubscriptionForCheckInError,
    SubscriptionExpiredForCheckInError,
)
from apps.attendance.models import Attendance
from apps.subscriptions.models import Subscription, SubscriptionStatus
from apps.subscriptions.services import SubscriptionService
from apps.trainees.models import TraineeProfile
from apps.users.models import User, UserRole

from apps.attendance.audit import AttendanceAuditAction

from core.audit import record_audit_event

class AttendanceService:
    """
    Isolated business-logic & concurrency-safe orchestration layer for /api/v1/attendance/.
    """

    @staticmethod
    def list_attendance(
        *,
        trainee_id: int | None = None,
        check_in_date: date | None = None,
    ) -> QuerySet[Attendance]:
        # Nvoiding N + 1 by join tables  
        qs = Attendance.objects.select_related(
            "trainee",
            "trainee__user",
            "recorded_by",
        )

        if trainee_id is not None:
            qs = qs.filter(trainee_id=trainee_id)

        if check_in_date is not None:
            qs = qs.filter(check_in_date=check_in_date)

        return qs.order_by("-check_in_date", "-check_in_time", "-id")

    @staticmethod
    def check_in(
        *,
        actor: User,
        request,
        trainee_id: int,
    ) -> Attendance:
        with transaction.atomic():
            try:
                trainee = (
                    TraineeProfile.objects.select_for_update()
                    .select_related("user")
                    .get(pk=trainee_id)
                )
            except TraineeProfile.DoesNotExist:
                raise AttendanceTraineeNotFoundError()

            if not trainee.user.is_active or trainee.user.role != UserRole.TRAINEE:
                raise InactiveTraineeCheckInError()

            SubscriptionService.expire_overdue_subscriptions(trainee_id=trainee.id)

            now = timezone.localtime()
            today = now.date()
            current_time = now.time().replace(microsecond=0)

            active_subscription = (
                Subscription.objects.filter(
                    trainee=trainee,
                    status=SubscriptionStatus.ACTIVE,
                    start_date__lte=today,
                    end_date__gte=today,
                )
                .order_by("-end_date")
                .first()
            )

            if active_subscription is None:
                has_expired = Subscription.objects.filter(
                    trainee=trainee,
                    status=SubscriptionStatus.EXPIRED,
                ).exists()
                if has_expired:
                    raise SubscriptionExpiredForCheckInError()
                raise NoActiveSubscriptionForCheckInError()

            if Attendance.objects.filter(
                trainee=trainee,
                check_in_date=today,
            ).exists():
                raise DuplicateDailyAttendanceError(
                    details={
                        "trainee_id": trainee.id,
                        "check_in_date": today.isoformat(),
                    }
                )

            try:
                attendance = Attendance.objects.create(
                    trainee=trainee,
                    recorded_by=actor,
                    check_in_date=today,
                    check_in_time=current_time,
                )
            except IntegrityError as exc:
                raise DuplicateDailyAttendanceError(
                    details={
                        "trainee_id": trainee.id,
                        "check_in_date": today.isoformat(),
                    }
                ) from exc

            # Finally daily attendance check in operation record in audit log 
            record_audit_event(
                request=request,
                actor=actor,
                action=AttendanceAuditAction.CHECKED_IN,
                target_model="Attendance",
                target_id=attendance.id,
                new_values={
                    "trainee_id": trainee.id,
                    "recorded_by_id": actor.id,
                    "check_in_date": attendance.check_in_date.isoformat(),
                    "check_in_time": attendance.check_in_time.isoformat(),
                },
                metadata={
                    "subscription_id": active_subscription.id,
                    "subscription_end_date": active_subscription.end_date.isoformat(),
                },
            )


            return Attendance.objects.select_related(
                "trainee",
                "trainee__user",
                "recorded_by",
            ).get(pk=attendance.id)
