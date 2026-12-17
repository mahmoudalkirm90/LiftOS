from django.conf import settings
from django.db import models


class Attendance(models.Model):
    """ Daily trainee check-in record. """
    trainee = models.ForeignKey(
        "trainees.TraineeProfile",       # Depends on django engin for avoid circular import 
        on_delete=models.PROTECT,
        related_name="attendance_records",
        db_index=True,
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_attendances",
    )
    check_in_date = models.DateField(db_index=True)
    check_in_time = models.TimeField()

    class Meta:
        db_table = "attendance"
        ordering = ["-check_in_date", "-check_in_time", "-id"]
        indexes = [
            models.Index(fields=["check_in_date", "check_in_time"]),
        ]
        constraints = [
            # Enforces at most one check-in per trainee per calendar day via DB UniqueConstraint.
            models.UniqueConstraint(
                fields=["trainee", "check_in_date"],
                name="unique_trainee_daily_attendance",
            ),
        ]