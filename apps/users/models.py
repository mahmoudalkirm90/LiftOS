from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models

from apps.users.managers import UserManager

from core.audit import AuditLog # Allow djnago mikemigrations core discover model. 

class UserRole(models.TextChoices):
    OWNER = "OWNER", "Gym Owner"
    RECEPTIONIST = "RECEPTIONIST", "Receptionist"
    TRAINER = "TRAINER", "Trainer"
    TRAINEE = "TRAINEE", "Trainee"


class User(AbstractBaseUser):
    """
    Stateless API-only User model (FR-AUTH-01, BR-01).
    No Django Admin dependency; soft deactivation via is_active=False.
    """

    full_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True, db_index=True)
    phone = models.CharField(max_length=20, unique=True, db_index=True)
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.TRAINEE,
        db_index=True,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    token_version = models.PositiveIntegerField(default=1)
    
    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["phone", "full_name", "role"]

    class Meta:
        db_table = "users"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.email} ({self.role})"

    def delete(self, *args, **kwargs):
        """Soft delete the user by setting is_active to False instead of removing the record from the database."""
        self.is_active = False
        self.save(update_fields=["is_active", "updated_at"])
