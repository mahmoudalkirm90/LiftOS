from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.users.models import UserRole


class TraineeProfile(models.Model):
    """
    One-to-one profile extending a User account with role=TRAINEE.
    Primary key `id` serves as `trainee_id` across all downstream tables
    (Subscription, Attendance, WorkoutPlan, DietPlan, ProgressReport, ExerciseLog).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="trainee_profile",
        limit_choices_to={"role": UserRole.TRAINEE},
    )
    trainer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_trainees",
        limit_choices_to={"role": UserRole.TRAINER},
    )

    weight_kg = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )
    body_mass = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )
    daily_calories = models.PositiveIntegerField(
        null=True,
        blank=True,
    )
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        db_table = "trainee_profiles"
        ordering = ["-user__created_at", "-id"]
        indexes = [
            models.Index(fields=["trainer"], name="trainee_prof_trainer_idx"),
        ]

        # Database contraints validation layer
        constraints = [
            models.CheckConstraint(
                condition=Q(weight_kg__isnull=True) | Q(weight_kg__gt=0),
                name="trainee_profile_weight_kg_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(body_mass__isnull=True) | Q(body_mass__gt=0),
                name="trainee_profile_body_mass_gt_zero",
            ),
            models.CheckConstraint(
                condition=Q(daily_calories__isnull=True) | Q(daily_calories__gt=0),
                name="trainee_profile_daily_calories_gt_zero",
            ),
        ]

    def __str__(self) -> str:
        return f"TraineeProfile#{self.pk} ({self.user.email})"

    def delete(self, *args, **kwargs):
        """
        BR-01 soft-delete protection: hard deletion of trainee records is prohibited.
        Delegates deactivation to the linked User account instead.
        """
        self.user.delete()
