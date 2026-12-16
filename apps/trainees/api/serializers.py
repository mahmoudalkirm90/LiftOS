from rest_framework import serializers

from apps.trainees.models import TraineeProfile
from django.contrib.auth import get_user_model

# Getting auth users model for aviod cicl
User = get_user_model()

class TraineeUserSummarySerializer(serializers.ModelSerializer):
    """Nested user account summary for a TraineeProfile."""

    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "email",
            "phone",
            "role",
            "is_active",
            "created_at",
        )
        read_only_fields = fields


class AssignedTrainerSummarySerializer(serializers.ModelSerializer):
    """Compact summary of the assigned Trainer (loaded via select_related, zero N+1)."""

    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "email",
            "phone",
            "is_active",
        )
        read_only_fields = fields


class TraineeReadSerializer(serializers.ModelSerializer):
    """
    Output serializer for GET / POST / PATCH /api/v1/trainees/.
    Primary identifier `id` maps directly to TraineeProfile.id (SRS ERD trainee_id).
    """

    user = TraineeUserSummarySerializer(read_only=True)
    trainer = AssignedTrainerSummarySerializer(read_only=True, allow_null=True)
    subscription_status = serializers.SerializerMethodField()

    class Meta:
        model = TraineeProfile
        fields = (
            "id",
            "user",
            "trainer",
            "weight_kg",
            "body_mass",
            "daily_calories",
            "subscription_status",
            "updated_at",
        )
        read_only_fields = fields

    def get_subscription_status(self, obj: TraineeProfile) -> str | None:
        # TODO(subscriptions): Return the trainee's current subscription status
        # ("ACTIVE" | "PENDING" | "EXPIRED" | "NONE") from annotated queryset field
        # once apps.subscriptions is implemented.
        return None


class TraineeCreateSerializer(serializers.Serializer):
    """
    Input serializer for POST /api/v1/trainees/.
    Delegates uniqueness, password strength, trainer validation, and measurement rules
    to TraineeService.
    """

    full_name = serializers.CharField(max_length=150, required=True)
    email = serializers.EmailField(required=True)
    phone = serializers.CharField(max_length=20, required=True)
    password = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
    )
    trainer_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional active TRAINER user ID.",
    )
    weight_kg = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional initial body weight in kg > 0.",
    )
    body_mass = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional initial body mass / BMI value > 0.",
    )
    daily_calories = serializers.IntegerField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional initial daily calorie target > 0.",
    )


class TraineeUpdateSerializer(serializers.Serializer):
    """
    Input serializer for PATCH /api/v1/trainees/{id}/.
    """

    full_name = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField(required=False)
    phone = serializers.CharField(max_length=20, required=False)
    trainer_id = serializers.IntegerField(
        required=False,
        allow_null=True,
    )
    is_active = serializers.BooleanField(
        required=False,
    )


class TraineeListQuerySerializer(serializers.Serializer):
    """Documented query filters for GET /api/v1/trainees/ (search, subscription_status)."""

    search = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Case-insensitive search across full_name, email, and phone.",
    )
    subscription_status = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text=(
            "Filter by subscription status (PENDING, ACTIVE, EXPIRED, NONE). "
            "TODO: activates once apps.subscriptions is implemented."
        ),
    )
