from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class DayOfWeek(models.TextChoices):

    SAT = "SAT", "Saturday"
    SUN = "SUN", "Sunday"
    MON = "MON", "Monday"
    TUE = "TUE", "Tuesday"
    WED = "WED", "Wednesday"
    THU = "THU", "Thursday"
    FRI = "FRI", "Friday"


class WorkoutPlan(models.Model):
    """
    Trainee workout plan managed by their assigned trainer.
    Enforces at most 1 active workout plan per trainee via a partial UniqueConstraint.
    """

    trainee = models.ForeignKey(
        "trainees.TraineeProfile",
        on_delete=models.PROTECT,
        related_name="workout_plans",
    )
    trainer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_workout_plans",
    )
    title = models.CharField(max_length=200)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "workout_plans"
        # Tie-breaker on '-id' ensures deterministic ordering when timestamps match
        ordering = ["-created_at", "-id"]
        # Composite indexes optimize common lookups for active trainee plans and trainer history
        indexes = [
            models.Index(fields=["trainee", "is_active"]),
            models.Index(fields=["trainer", "created_at"]),
        ]
        constraints = [
            # Partial unique constraint: allows multiple archived plans, but only ONE active per trainee
            models.UniqueConstraint(
                fields=["trainee"],
                condition=Q(is_active=True),
                name="unique_active_workout_plan_per_trainee",
            ),
        ]
        
class WorkoutExercise(models.Model):
    """
    Individual exercise entry belonging to a WorkoutPlan.
    Sets and reps MUST be positive integers (> 0) at both service and DB constraint levels.
    """

    # CASCADE deletes exercises automatically if their parent workout plan is removed
    workout_plan = models.ForeignKey(
        WorkoutPlan,
        on_delete=models.CASCADE,
        related_name="exercises",
    )
    day_of_week = models.CharField(
        max_length=3,
        choices=DayOfWeek.choices,
        db_index=True,
    )
    exercise_name = models.CharField(max_length=150)

    # Application-level validation; paired with DB CheckConstraints below for strict integrity
    sets = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    reps = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        db_table = "workout_exercises"
        ordering = ["id"]

        # Speeds up fetching a trainee's exercises grouped/filtered by day
        indexes = [
            models.Index(fields=["workout_plan", "day_of_week"]),
        ]
        constraints = [
            # Enforce positive values directly at the database level (bypasses app-only checks)
            models.CheckConstraint(
                condition=Q(sets__gt=0),
                name="workout_exercise_sets_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(reps__gt=0),
                name="workout_exercise_reps_gt_zero",
            ),
        ]

class DietPlan(models.Model):
    """
    Trainee nutrition/diet plan managed by their assigned trainer.
    Enforces at most 1 active diet plan per trainee via a partial UniqueConstraint.
    """

    trainee = models.ForeignKey(
        "trainees.TraineeProfile",
        on_delete=models.PROTECT,
        related_name="diet_plans",
    )
    trainer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_diet_plans",
    )
    title = models.CharField(max_length=200)

    # Stores flexible structured meal data
    meals_details = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "diet_plans"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["trainee", "is_active"]),
            models.Index(fields=["trainer", "created_at"]),
        ]

        constraints = [
        # Allows multiple archived diet plans, but only ONE active per trainee
            models.UniqueConstraint(
                fields=["trainee"],
                condition=Q(is_active=True),
                name="unique_active_diet_plan_per_trainee",
            ),
        ]

class ProgressReport(models.Model):
    """
    Periodic progress report written by a trainer for an assigned trainee.
    Created timestamp is captured automatically; read-only to the trainee.
    """

    trainee = models.ForeignKey(
        "trainees.TraineeProfile",
        on_delete=models.PROTECT,
        related_name="progress_reports",
    )
    trainer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="written_progress_reports",
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "progress_reports"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["trainee", "created_at"]),
            models.Index(fields=["trainer", "created_at"]),
        ]

class ExerciseLog(models.Model):
    """
    Actual weight lifted per set logged by trainees (Section 9) and monitored by trainers .
    Strictly matches LiftOS ERD ExerciseLog table with positive check constraints.
    """

    trainee = models.ForeignKey(
        "trainees.TraineeProfile",
        on_delete=models.PROTECT,
        related_name="exercise_logs",
    )

    # PROTECT preserves historical workout logs even if an exercise deletion is attempted
    workout_exercise = models.ForeignKey(
        WorkoutExercise,
        on_delete=models.PROTECT,
        related_name="logs",
    )
    set_number = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    # DecimalField avoids floating-point precision errors; allows up to 9999.99 kg
    weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    logged_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "exercise_logs"
        ordering = ["-logged_at", "-id"]

        # Optimizes progressive-overload charts and exercise history queries per trainee
        indexes = [
            models.Index(fields=["trainee", "workout_exercise", "logged_at"]),
        ]
        constraints = [
            # DB-level guards ensuring valid set numbers and strictly positive lifted weights
            models.CheckConstraint(
                condition=Q(set_number__gt=0),
                name="exercise_log_set_number_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(weight_kg__gt=Decimal("0.00")),
                name="exercise_log_weight_kg_gt_zero",
            ),
        ]