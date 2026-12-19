from decimal import Decimal

from django.db import transaction
from django.db.models import (
    Case,
    CharField,
    DateField,
    IntegerField,
    OuterRef,
    Prefetch,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.subscriptions.models import Subscription, SubscriptionStatus
from apps.subscriptions.services import SubscriptionService
from apps.trainees.models import TraineeProfile
from apps.training.audit import TrainingAuditAction
from apps.training.exceptions import (
    ActiveDietPlanNotFoundError,
    ActiveWorkoutPlanNotFoundError,
    DietPlanAccessDeniedError,
    DietPlanNotFoundError,
    EmptyProgressReportError,
    EmptyWorkoutExercisesError,
    ExerciseNotInActivePlanError,
    InactiveTraineeTrainingError,
    InvalidDayOfWeekError,
    InvalidExerciseLogError,
    InvalidMealsDetailsError,
    InvalidMeasurementError,
    InvalidWorkoutExerciseError,
    NoActiveSubscriptionForTrainingError,
    TraineeNotAssignedError,
    TraineeProfileMissingError,
    TrainingTraineeNotFoundError,
    WorkoutExerciseHasLogsError,
    WorkoutExerciseNotFoundError,
    WorkoutPlanAccessDeniedError,
    WorkoutPlanNotFoundError,
)
from apps.training.models import (
    DayOfWeek,
    DietPlan,
    ExerciseLog,
    ProgressReport,
    WorkoutExercise,
    WorkoutPlan,
)
from apps.users.models import User, UserRole
from core.audit import record_audit_event

ZERO = Decimal("0.00")


def _annotate_trainee_subscription(
    queryset: QuerySet[TraineeProfile],
) -> QuerySet[TraineeProfile]:
    """
    Annotate TraineeProfile with current_subscription_status and subscription_end_date
    in SQL (prioritizing ACTIVE -> PENDING -> EXPIRED -> NONE) with zero N+1 queries.
    """
    prioritized_sub = (
        Subscription.objects.filter(trainee_id=OuterRef("pk"))
        .annotate(
            status_priority=Case(
                When(status=SubscriptionStatus.ACTIVE, then=Value(1)),
                When(status=SubscriptionStatus.PENDING, then=Value(2)),
                default=Value(3),
                output_field=IntegerField(),
            )
        )
        .order_by("status_priority", "-end_date", "-id")
    )

    return queryset.annotate(
        current_subscription_status=Coalesce(
            Subquery(
                prioritized_sub.values("status")[:1],
                output_field=CharField(),
            ),
            Value("NONE"),
            output_field=CharField(),
        ),
        subscription_end_date=Subquery(
            prioritized_sub.values("end_date")[:1],
            output_field=DateField(),
        ),
    )


def _snapshot_measurements(profile: TraineeProfile) -> dict:
    return {
        "weight_kg": str(profile.weight_kg) if profile.weight_kg is not None else None,
        "body_mass": str(profile.body_mass) if profile.body_mass is not None else None,
        "daily_calories": profile.daily_calories,
    }


def _snapshot_workout_plan(plan: WorkoutPlan, exercises_count: int | None = None) -> dict:
    return {
        "trainee_id": plan.trainee_id,
        "trainer_id": plan.trainer_id,
        "title": plan.title,
        "is_active": plan.is_active,
        "exercises_count": (
            exercises_count if exercises_count is not None else plan.exercises.count()
        ),
    }


def _snapshot_diet_plan(plan: DietPlan) -> dict:
    return {
        "trainee_id": plan.trainee_id,
        "trainer_id": plan.trainer_id,
        "title": plan.title,
        "meals_details": plan.meals_details,
        "is_active": plan.is_active,
    }


def _validate_exercises_payload(exercises: list[dict]) -> list[dict]:
    if not isinstance(exercises, list) or len(exercises) == 0:
        raise EmptyWorkoutExercisesError()

    cleaned: list[dict] = []
    for idx, item in enumerate(exercises):
        if not isinstance(item, dict):
            raise InvalidWorkoutExerciseError(
                details={"exercises": [f"Exercise at index {idx} must be an object."]}
            )

        day_raw = str(item.get("day_of_week", "")).strip().upper()
        name = str(item.get("exercise_name", "")).strip()
        sets = item.get("sets")
        reps = item.get("reps")

        errors: dict[str, list[str]] = {}
        if day_raw not in DayOfWeek.values:
            errors["day_of_week"] = [
                f"Invalid day_of_week at index {idx}. Allowed: {', '.join(DayOfWeek.values)}."
            ]
        if not name:
            errors["exercise_name"] = [f"exercise_name at index {idx} cannot be empty."]
        if not isinstance(sets, int) or isinstance(sets, bool) or sets < 1:
            errors["sets"] = [f"sets at index {idx} must be an integer >= 1."]
        if not isinstance(reps, int) or isinstance(reps, bool) or reps < 1:
            errors["reps"] = [f"reps at index {idx} must be an integer >= 1."]

        if errors:
            raise InvalidWorkoutExerciseError(details=errors)

        cleaned.append(
            {
                "day_of_week": day_raw,
                "exercise_name": name,
                "sets": sets,
                "reps": reps,
            }
        )
    return cleaned


def _validate_meals_details(meals_details) -> dict:
    if not isinstance(meals_details, dict) or len(meals_details) == 0:
        raise InvalidMealsDetailsError()
    return meals_details


class TrainerTrainingService:
    """
    Isolated business-logic & concurrency-safe layer for Trainer endpoints
    (FR-TRN-01..04, BR-08..10).
    """

    @staticmethod
    def _get_assigned_trainee(
        *,
        trainer: User,
        trainee_id: int,
        for_update: bool = False,
        require_active: bool = False,
    ) -> TraineeProfile:
        qs = TraineeProfile.objects.select_related("user", "trainer")
        if for_update:
           
            qs = qs.select_for_update(of=("self", "user"))

        try:
            profile = qs.get(pk=trainee_id, user__role=UserRole.TRAINEE)
        except TraineeProfile.DoesNotExist:
            raise TrainingTraineeNotFoundError()

        if profile.trainer_id != trainer.id:
            raise TraineeNotAssignedError()

        if require_active and not profile.user.is_active:
            raise InactiveTraineeTrainingError()

        return profile

    @staticmethod
    def list_assigned_trainees(*, trainer: User) -> QuerySet[TraineeProfile]:
        SubscriptionService.expire_overdue_subscriptions()
        qs = TraineeProfile.objects.select_related("user", "trainer").filter(
            trainer=trainer,
            user__role=UserRole.TRAINEE,
        )
        return _annotate_trainee_subscription(qs).order_by("-user__created_at", "-id")

    @staticmethod
    def update_trainee_measurements(
        *,
        actor: User,
        request,
        trainee_id: int,
        data: dict,
    ) -> TraineeProfile:
        allowed_fields = ("weight_kg", "body_mass", "daily_calories")
        provided = {k: data[k] for k in allowed_fields if k in data}
        if not provided:
            raise InvalidMeasurementError(
                message="At least one measurement field (weight_kg, body_mass, daily_calories) is required."
            )

        errors: dict[str, list[str]] = {}
        if "weight_kg" in provided and (
            provided["weight_kg"] is None or provided["weight_kg"] <= ZERO
        ):
            errors["weight_kg"] = ["Weight must be greater than zero."]
        if "body_mass" in provided and (
            provided["body_mass"] is None or provided["body_mass"] <= ZERO
        ):
            errors["body_mass"] = ["Body mass must be greater than zero."]
        if "daily_calories" in provided and (
            provided["daily_calories"] is None or provided["daily_calories"] < 1
        ):
            errors["daily_calories"] = ["Daily calories must be at least 1."]
        if errors:
            raise InvalidMeasurementError(details=errors)

        with transaction.atomic():
            profile = TrainerTrainingService._get_assigned_trainee(
                trainer=actor,
                trainee_id=trainee_id,
                for_update=True,
                require_active=True,
            )
            old_values = _snapshot_measurements(profile)

            update_fields: list[str] = []
            for field, value in provided.items():
                setattr(profile, field, value)
                update_fields.append(field)

            update_fields.append("updated_at")
            profile.save(update_fields=update_fields)

            record_audit_event(
                request=request,
                actor=actor,
                action=TrainingAuditAction.MEASUREMENTS_UPDATED,
                target_model="TraineeProfile",
                target_id=profile.id,
                old_values=old_values,
                new_values=_snapshot_measurements(profile),
            )

        SubscriptionService.expire_overdue_subscriptions(trainee_id=profile.id)
        return _annotate_trainee_subscription(
            TraineeProfile.objects.select_related("user", "trainer")
        ).get(pk=profile.id)



    @staticmethod
    def list_workout_plans(
        *,
        trainer: User,
        trainee_id: int | None = None,
        is_active: bool | None = None,
    ) -> QuerySet[WorkoutPlan]:
        if trainee_id is not None:
            TrainerTrainingService._get_assigned_trainee(
                trainer=trainer,
                trainee_id=trainee_id,
            )

        qs = (
            WorkoutPlan.objects.select_related("trainee", "trainee__user", "trainer")
            .prefetch_related("exercises")
            .filter(trainee__trainer=trainer)
        )
        if trainee_id is not None:
            qs = qs.filter(trainee_id=trainee_id)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return qs.order_by("-created_at", "-id")

    @staticmethod
    def create_workout_plan(
        *,
        actor: User,
        request,
        trainee_id: int,
        title: str,
        exercises: list[dict],
    ) -> WorkoutPlan:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise InvalidWorkoutExerciseError(
                details={"title": ["Workout plan title cannot be empty."]}
            )
        cleaned_exercises = _validate_exercises_payload(exercises)

        with transaction.atomic():
            profile = TrainerTrainingService._get_assigned_trainee(
                trainer=actor,
                trainee_id=trainee_id,
                for_update=True,
                require_active=True,
            )


            existing_active = (
                WorkoutPlan.objects.select_for_update()
                .filter(trainee=profile, is_active=True)
                .first()
            )
            if existing_active is not None:
                old_active_snapshot = _snapshot_workout_plan(existing_active)
                existing_active.is_active = False
                existing_active.save(update_fields=["is_active"])
                record_audit_event(
                    request=request,
                    actor=actor,
                    action=TrainingAuditAction.WORKOUT_PLAN_ARCHIVED,
                    target_model="WorkoutPlan",
                    target_id=existing_active.id,
                    old_values=old_active_snapshot,
                    new_values=_snapshot_workout_plan(existing_active),
                    metadata={"reason": "replaced_by_new_active_plan"},
                )

            plan = WorkoutPlan.objects.create(
                trainee=profile,
                trainer=actor,
                title=cleaned_title,
                is_active=True,
            )

            WorkoutExercise.objects.bulk_create(
                [
                    WorkoutExercise(workout_plan=plan, **exercise_data)
                    for exercise_data in cleaned_exercises
                ]
            )

            record_audit_event(
                request=request,
                actor=actor,
                action=TrainingAuditAction.WORKOUT_PLAN_CREATED,
                target_model="WorkoutPlan",
                target_id=plan.id,
                new_values=_snapshot_workout_plan(plan, exercises_count=len(cleaned_exercises)),
            )

        return (
            WorkoutPlan.objects.select_related("trainee", "trainee__user", "trainer")
            .prefetch_related("exercises")
            .get(pk=plan.id)
        )

    @staticmethod
    def update_workout_plan(
        *,
        actor: User,
        request,
        plan_id: int,
        data: dict,
    ) -> WorkoutPlan:
        cleaned_exercises = None
        if "exercises" in data:
            cleaned_exercises = _validate_exercises_payload(data["exercises"])

        cleaned_title = None
        if "title" in data:
            cleaned_title = data["title"].strip()
            if not cleaned_title:
                raise InvalidWorkoutExerciseError(
                    details={"title": ["Workout plan title cannot be empty."]}
                )

        with transaction.atomic():
            try:
                plan = (
                    WorkoutPlan.objects.select_for_update(of=("self", "trainee"))
                    .select_related("trainee", "trainee__user", "trainer")
                    .get(pk=plan_id)
                )
            except WorkoutPlan.DoesNotExist:
                raise WorkoutPlanNotFoundError()

            if plan.trainee.trainer_id != actor.id:
                raise WorkoutPlanAccessDeniedError()

            if not plan.trainee.user.is_active:
                raise InactiveTraineeTrainingError()

            old_values = _snapshot_workout_plan(plan)
            was_active = plan.is_active
            update_fields: list[str] = []

            if cleaned_title is not None:
                plan.title = cleaned_title
                update_fields.append("title")

            if "is_active" in data and data["is_active"] != was_active:
                if data["is_active"] is True:
      
                    other_active = (
                        WorkoutPlan.objects.select_for_update()
                        .filter(trainee=plan.trainee, is_active=True)
                        .exclude(pk=plan.pk)
                        .first()
                    )
                    if other_active is not None:
                        other_old = _snapshot_workout_plan(other_active)
                        other_active.is_active = False
                        other_active.save(update_fields=["is_active"])
                        record_audit_event(
                            request=request,
                            actor=actor,
                            action=TrainingAuditAction.WORKOUT_PLAN_ARCHIVED,
                            target_model="WorkoutPlan",
                            target_id=other_active.id,
                            old_values=other_old,
                            new_values=_snapshot_workout_plan(other_active),
                            metadata={"replaced_by_plan_id": plan.id},
                        )

                plan.is_active = data["is_active"]
                update_fields.append("is_active")

            if update_fields:
                plan.save(update_fields=update_fields)

            if cleaned_exercises is not None:
                if ExerciseLog.objects.filter(workout_exercise__workout_plan=plan).exists():
                    raise WorkoutExerciseHasLogsError()
                plan.exercises.all().delete()
                WorkoutExercise.objects.bulk_create(
                    [
                        WorkoutExercise(workout_plan=plan, **exercise_data)
                        for exercise_data in cleaned_exercises
                    ]
                )

            if update_fields or cleaned_exercises is not None:
                audit_action = (
                    TrainingAuditAction.WORKOUT_PLAN_ARCHIVED
                    if was_active and not plan.is_active
                    else TrainingAuditAction.WORKOUT_PLAN_UPDATED
                )
                record_audit_event(
                    request=request,
                    actor=actor,
                    action=audit_action,
                    target_model="WorkoutPlan",
                    target_id=plan.id,
                    old_values=old_values,
                    new_values=_snapshot_workout_plan(
                        plan,
                        exercises_count=(
                            len(cleaned_exercises) if cleaned_exercises is not None else None
                        ),
                    ),
                )

        return (
            WorkoutPlan.objects.select_related("trainee", "trainee__user", "trainer")
            .prefetch_related("exercises")
            .get(pk=plan.id)
        )


    @staticmethod
    def list_diet_plans(
        *,
        trainer: User,
        trainee_id: int | None = None,
        is_active: bool | None = None,
    ) -> QuerySet[DietPlan]:
        if trainee_id is not None:
            TrainerTrainingService._get_assigned_trainee(
                trainer=trainer,
                trainee_id=trainee_id,
            )

        qs = DietPlan.objects.select_related(
            "trainee",
            "trainee__user",
            "trainer",
        ).filter(trainee__trainer=trainer)

        if trainee_id is not None:
            qs = qs.filter(trainee_id=trainee_id)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return qs.order_by("-created_at", "-id")

    @staticmethod
    def create_diet_plan(
        *,
        actor: User,
        request,
        trainee_id: int,
        title: str,
        meals_details: dict,
    ) -> DietPlan:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise InvalidMealsDetailsError(
                message="Diet plan title cannot be empty.",
                details={"title": ["Diet plan title cannot be empty."]},
            )
        validated_meals = _validate_meals_details(meals_details)

        with transaction.atomic():
            profile = TrainerTrainingService._get_assigned_trainee(
                trainer=actor,
                trainee_id=trainee_id,
                for_update=True,
                require_active=True,
            )

            existing_active = (
                DietPlan.objects.select_for_update()
                .filter(trainee=profile, is_active=True)
                .first()
            )
            if existing_active is not None:
                old_active_snapshot = _snapshot_diet_plan(existing_active)
                existing_active.is_active = False
                existing_active.save(update_fields=["is_active"])
                record_audit_event(
                    request=request,
                    actor=actor,
                    action=TrainingAuditAction.DIET_PLAN_ARCHIVED,
                    target_model="DietPlan",
                    target_id=existing_active.id,
                    old_values=old_active_snapshot,
                    new_values=_snapshot_diet_plan(existing_active),
                    metadata={"reason": "replaced_by_new_active_plan"},
                )

            plan = DietPlan.objects.create(
                trainee=profile,
                trainer=actor,
                title=cleaned_title,
                meals_details=validated_meals,
                is_active=True,
            )

            record_audit_event(
                request=request,
                actor=actor,
                action=TrainingAuditAction.DIET_PLAN_CREATED,
                target_model="DietPlan",
                target_id=plan.id,
                new_values=_snapshot_diet_plan(plan),
            )

        return DietPlan.objects.select_related(
            "trainee",
            "trainee__user",
            "trainer",
        ).get(pk=plan.id)

    @staticmethod
    def update_diet_plan(
        *,
        actor: User,
        request,
        plan_id: int,
        data: dict,
    ) -> DietPlan:
        cleaned_title = None
        if "title" in data:
            cleaned_title = data["title"].strip()
            if not cleaned_title:
                raise InvalidMealsDetailsError(
                    message="Diet plan title cannot be empty.",
                    details={"title": ["Diet plan title cannot be empty."]},
                )

        validated_meals = None
        if "meals_details" in data:
            validated_meals = _validate_meals_details(data["meals_details"])

        with transaction.atomic():
            try:
                plan = (
                    DietPlan.objects.select_for_update(of=("self", "trainee"))
                    .select_related("trainee", "trainee__user", "trainer")
                    .get(pk=plan_id)
                )
            except DietPlan.DoesNotExist:
                raise DietPlanNotFoundError()

            if plan.trainee.trainer_id != actor.id:
                raise DietPlanAccessDeniedError()

            if not plan.trainee.user.is_active:
                raise InactiveTraineeTrainingError()

            old_values = _snapshot_diet_plan(plan)
            was_active = plan.is_active
            update_fields: list[str] = []

            if cleaned_title is not None:
                plan.title = cleaned_title
                update_fields.append("title")

            if validated_meals is not None:
                plan.meals_details = validated_meals
                update_fields.append("meals_details")

            if "is_active" in data and data["is_active"] != was_active:
                if data["is_active"] is True:
                    other_active = (
                        DietPlan.objects.select_for_update()
                        .filter(trainee=plan.trainee, is_active=True)
                        .exclude(pk=plan.pk)
                        .first()
                    )
                    if other_active is not None:
                        other_old = _snapshot_diet_plan(other_active)
                        other_active.is_active = False
                        other_active.save(update_fields=["is_active"])
                        record_audit_event(
                            request=request,
                            actor=actor,
                            action=TrainingAuditAction.DIET_PLAN_ARCHIVED,
                            target_model="DietPlan",
                            target_id=other_active.id,
                            old_values=other_old,
                            new_values=_snapshot_diet_plan(other_active),
                            metadata={"replaced_by_plan_id": plan.id},
                        )

                plan.is_active = data["is_active"]
                update_fields.append("is_active")

            if update_fields:
                plan.save(update_fields=update_fields)
                audit_action = (
                    TrainingAuditAction.DIET_PLAN_ARCHIVED
                    if was_active and not plan.is_active
                    else TrainingAuditAction.DIET_PLAN_UPDATED
                )
                record_audit_event(
                    request=request,
                    actor=actor,
                    action=audit_action,
                    target_model="DietPlan",
                    target_id=plan.id,
                    old_values=old_values,
                    new_values=_snapshot_diet_plan(plan),
                )

        return DietPlan.objects.select_related(
            "trainee",
            "trainee__user",
            "trainer",
        ).get(pk=plan.id)


    @staticmethod
    def list_trainee_exercise_logs(
        *,
        trainer: User,
        trainee_id: int,
        workout_exercise_id: int | None = None,
    ) -> QuerySet[ExerciseLog]:
        profile = TrainerTrainingService._get_assigned_trainee(
            trainer=trainer,
            trainee_id=trainee_id,
        )
        qs = ExerciseLog.objects.select_related(
            "workout_exercise",
            "workout_exercise__workout_plan",
        ).filter(trainee=profile)

        if workout_exercise_id is not None:
            qs = qs.filter(workout_exercise_id=workout_exercise_id)

        return qs.order_by("-logged_at", "-id")

    @staticmethod
    def list_progress_reports(
        *,
        trainer: User,
        trainee_id: int | None = None,
    ) -> QuerySet[ProgressReport]:
        if trainee_id is not None:
            TrainerTrainingService._get_assigned_trainee(
                trainer=trainer,
                trainee_id=trainee_id,
            )

        qs = ProgressReport.objects.select_related(
            "trainee",
            "trainee__user",
            "trainer",
        ).filter(trainer=trainer, trainee__trainer=trainer)

        if trainee_id is not None:
            qs = qs.filter(trainee_id=trainee_id)

        return qs.order_by("-created_at", "-id")

    @staticmethod
    def create_progress_report(
        *,
        actor: User,
        request,
        trainee_id: int,
        content: str,
    ) -> ProgressReport:
        cleaned_content = content.strip()
        if not cleaned_content:
            raise EmptyProgressReportError()

        with transaction.atomic():
            profile = TrainerTrainingService._get_assigned_trainee(
                trainer=actor,
                trainee_id=trainee_id,
                for_update=True,
                require_active=True,
            )

            report = ProgressReport.objects.create(
                trainee=profile,
                trainer=actor,
                content=cleaned_content,
            )

            record_audit_event(
                request=request,
                actor=actor,
                action=TrainingAuditAction.PROGRESS_REPORT_CREATED,
                target_model="ProgressReport",
                target_id=report.id,
                new_values={
                    "trainee_id": profile.id,
                    "trainer_id": actor.id,
                    "content": report.content,
                },
            )

        return ProgressReport.objects.select_related(
            "trainee",
            "trainee__user",
            "trainer",
        ).get(pk=report.id)


class TraineePortalService:
    """
    Isolated business-logic layer for Trainee self-service Portal (/api/v1/me/*)
    (FR-MEM-01..04, BR-10..12).
    """

    @staticmethod
    def _get_own_profile(
        *,
        user: User,
        for_update: bool = False,
    ) -> TraineeProfile:
        qs = TraineeProfile.objects.select_related("user", "trainer")
        if for_update:
            qs = qs.select_for_update(of=("self", "user"))

        try:
            return qs.get(user=user)
        except TraineeProfile.DoesNotExist:
            raise TraineeProfileMissingError()

    @staticmethod
    def get_own_profile(*, user: User) -> TraineeProfile:
        profile = TraineePortalService._get_own_profile(user=user)
        SubscriptionService.expire_overdue_subscriptions(trainee_id=profile.id)
        return _annotate_trainee_subscription(
            TraineeProfile.objects.select_related("user", "trainer")
        ).get(pk=profile.id)

    @staticmethod
    def get_active_workout_plan(
        *,
        user: User,
        day_of_week: str | None = None,
    ) -> WorkoutPlan:
        profile = TraineePortalService._get_own_profile(user=user)

        exercises_qs = WorkoutExercise.objects.order_by("id")
        if day_of_week is not None and day_of_week.strip():
            normalized_day = day_of_week.strip().upper()
            if normalized_day not in DayOfWeek.values:
                raise InvalidDayOfWeekError()
            exercises_qs = exercises_qs.filter(day_of_week=normalized_day)

        plan = (
            WorkoutPlan.objects.select_related("trainee", "trainee__user", "trainer")
            .prefetch_related(Prefetch("exercises", queryset=exercises_qs))
            .filter(trainee=profile, is_active=True)
            .first()
        )
        if plan is None:
            raise ActiveWorkoutPlanNotFoundError()
        return plan

    @staticmethod
    def get_active_diet_plan(*, user: User) -> DietPlan:
        profile = TraineePortalService._get_own_profile(user=user)
        plan = (
            DietPlan.objects.select_related("trainee", "trainee__user", "trainer")
            .filter(trainee=profile, is_active=True)
            .first()
        )
        if plan is None:
            raise ActiveDietPlanNotFoundError()
        return plan

    @staticmethod
    def list_own_exercise_logs(
        *,
        user: User,
        workout_exercise_id: int | None = None,
    ) -> QuerySet[ExerciseLog]:
        profile = TraineePortalService._get_own_profile(user=user)
        qs = ExerciseLog.objects.select_related(
            "workout_exercise",
            "workout_exercise__workout_plan",
        ).filter(trainee=profile)

        if workout_exercise_id is not None:
            qs = qs.filter(workout_exercise_id=workout_exercise_id)

        return qs.order_by("-logged_at", "-id")

    @staticmethod
    def log_exercise_weight(
        *,
        actor: User,
        request,
        workout_exercise_id: int,
        set_number: int,
        weight_kg: Decimal,
    ) -> ExerciseLog:
        if set_number < 1 or weight_kg <= ZERO:
            raise InvalidExerciseLogError()

        with transaction.atomic():
            profile = TraineePortalService._get_own_profile(
                user=actor,
                for_update=True,
            )

           
            SubscriptionService.expire_overdue_subscriptions(trainee_id=profile.id)
            today = timezone.localdate()
            has_active_subscription = Subscription.objects.filter(
                trainee=profile,
                status=SubscriptionStatus.ACTIVE,
                start_date__lte=today,
                end_date__gte=today,
            ).exists()
            if not has_active_subscription:
                raise NoActiveSubscriptionForTrainingError()

            try:
                workout_exercise = WorkoutExercise.objects.select_related(
                    "workout_plan"
                ).get(pk=workout_exercise_id)
            except WorkoutExercise.DoesNotExist:
                raise WorkoutExerciseNotFoundError()

           
            if (
                workout_exercise.workout_plan.trainee_id != profile.id
                or not workout_exercise.workout_plan.is_active
            ):
                raise ExerciseNotInActivePlanError()

            exercise_log = ExerciseLog.objects.create(
                trainee=profile,
                workout_exercise=workout_exercise,
                set_number=set_number,
                weight_kg=weight_kg,
            )

            record_audit_event(
                request=request,
                actor=actor,
                action=TrainingAuditAction.EXERCISE_LOG_CREATED,
                target_model="ExerciseLog",
                target_id=exercise_log.id,
                new_values={
                    "trainee_id": profile.id,
                    "workout_exercise_id": workout_exercise.id,
                    "set_number": exercise_log.set_number,
                    "weight_kg": str(exercise_log.weight_kg),
                },
            )

        return ExerciseLog.objects.select_related(
            "workout_exercise",
            "workout_exercise__workout_plan",
        ).get(pk=exercise_log.id)

    @staticmethod
    def list_own_progress_reports(*, user: User) -> QuerySet[ProgressReport]:
        profile = TraineePortalService._get_own_profile(user=user)
        return (
            ProgressReport.objects.select_related("trainee", "trainee__user", "trainer")
            .filter(trainee=profile)
            .order_by("-created_at", "-id")
        )