from rest_framework import serializers

from apps.trainees.api.serializers import (
    AssignedTrainerSummarySerializer,
    TraineeUserSummarySerializer,
)
from apps.trainees.models import TraineeProfile
from apps.training.models import (
    DayOfWeek,
    DietPlan,
    ExerciseLog,
    ProgressReport,
    WorkoutExercise,
    WorkoutPlan,
)


class TrainingTraineeProfileReadSerializer(serializers.ModelSerializer):
    user = TraineeUserSummarySerializer(read_only=True)
    trainer_id = serializers.IntegerField(read_only=True, allow_null=True)
    trainer = AssignedTrainerSummarySerializer(read_only=True, allow_null=True)
    current_subscription_status = serializers.SerializerMethodField()
    subscription_end_date = serializers.SerializerMethodField()

    class Meta:
        model = TraineeProfile
        fields = (
            "id",
            "user",
            "trainer_id",
            "trainer",
            "weight_kg",
            "body_mass",
            "daily_calories",
            "current_subscription_status",
            "subscription_end_date",
            "updated_at",
        )
        read_only_fields = fields

    def get_current_subscription_status(self, obj: TraineeProfile) -> str:
        return getattr(obj, "current_subscription_status", None) or "NONE"

    def get_subscription_end_date(self, obj: TraineeProfile) -> str | None:
        end_date = getattr(obj, "subscription_end_date", None)
        return end_date.isoformat() if end_date else None


class TraineeMeasurementsUpdateSerializer(serializers.Serializer):
    weight_kg = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
    )
    body_mass = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
    )
    daily_calories = serializers.IntegerField(required=False)


class WorkoutExerciseReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkoutExercise
        fields = (
            "id",
            "day_of_week",
            "exercise_name",
            "sets",
            "reps",
        )
        read_only_fields = fields


class WorkoutExerciseWriteSerializer(serializers.Serializer):
    day_of_week = serializers.ChoiceField(choices=DayOfWeek.choices, required=True)
    exercise_name = serializers.CharField(max_length=150, required=True)
    sets = serializers.IntegerField(min_value=1, required=True)
    reps = serializers.IntegerField(min_value=1, required=True)


class WorkoutPlanReadSerializer(serializers.ModelSerializer):
    trainee_id = serializers.IntegerField(read_only=True)
    trainee_name = serializers.CharField(source="trainee.user.full_name", read_only=True)
    trainer_id = serializers.IntegerField(read_only=True)
    trainer_name = serializers.CharField(source="trainer.full_name", read_only=True)
    exercises = WorkoutExerciseReadSerializer(many=True, read_only=True)

    class Meta:
        model = WorkoutPlan
        fields = (
            "id",
            "trainee_id",
            "trainee_name",
            "trainer_id",
            "trainer_name",
            "title",
            "is_active",
            "exercises",
            "created_at",
        )
        read_only_fields = fields


class WorkoutPlanCreateSerializer(serializers.Serializer):
    trainee_id = serializers.IntegerField(min_value=1, required=True)
    title = serializers.CharField(max_length=200, required=True)
    exercises = WorkoutExerciseWriteSerializer(many=True, required=True)


class WorkoutPlanUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    is_active = serializers.BooleanField(required=False)
    exercises = WorkoutExerciseWriteSerializer(many=True, required=False)


class WorkoutPlanListQuerySerializer(serializers.Serializer):
    trainee_id = serializers.IntegerField(min_value=1, required=False)
    is_active = serializers.BooleanField(required=False, allow_null=True, default=None)


class MeWorkoutPlanQuerySerializer(serializers.Serializer):
    day_of_week = serializers.CharField(required=False, allow_blank=True)


class DietPlanReadSerializer(serializers.ModelSerializer):
    trainee_id = serializers.IntegerField(read_only=True)
    trainee_name = serializers.CharField(source="trainee.user.full_name", read_only=True)
    trainer_id = serializers.IntegerField(read_only=True)
    trainer_name = serializers.CharField(source="trainer.full_name", read_only=True)

    class Meta:
        model = DietPlan
        fields = (
            "id",
            "trainee_id",
            "trainee_name",
            "trainer_id",
            "trainer_name",
            "title",
            "meals_details",
            "is_active",
            "created_at",
        )
        read_only_fields = fields


class DietPlanCreateSerializer(serializers.Serializer):
    trainee_id = serializers.IntegerField(min_value=1, required=True)
    title = serializers.CharField(max_length=200, required=True)
    meals_details = serializers.DictField(required=True)


class DietPlanUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    meals_details = serializers.DictField(required=False)
    is_active = serializers.BooleanField(required=False)


class DietPlanListQuerySerializer(serializers.Serializer):
    trainee_id = serializers.IntegerField(min_value=1, required=False)
    is_active = serializers.BooleanField(required=False, allow_null=True, default=None)


class ExerciseLogReadSerializer(serializers.ModelSerializer):
    trainee_id = serializers.IntegerField(read_only=True)
    workout_exercise_id = serializers.IntegerField(read_only=True)
    exercise_name = serializers.CharField(
        source="workout_exercise.exercise_name",
        read_only=True,
    )
    day_of_week = serializers.CharField(
        source="workout_exercise.day_of_week",
        read_only=True,
    )

    class Meta:
        model = ExerciseLog
        fields = (
            "id",
            "trainee_id",
            "workout_exercise_id",
            "exercise_name",
            "day_of_week",
            "set_number",
            "weight_kg",
            "logged_at",
        )
        read_only_fields = fields


class ExerciseLogCreateSerializer(serializers.Serializer):
    workout_exercise_id = serializers.IntegerField(min_value=1, required=True)
    set_number = serializers.IntegerField(min_value=1, required=True)
    weight_kg = serializers.DecimalField(max_digits=6, decimal_places=2, required=True)


class ExerciseLogListQuerySerializer(serializers.Serializer):
    workout_exercise_id = serializers.IntegerField(min_value=1, required=False)


class ProgressReportReadSerializer(serializers.ModelSerializer):
    trainee_id = serializers.IntegerField(read_only=True)
    trainee_name = serializers.CharField(source="trainee.user.full_name", read_only=True)
    trainer_id = serializers.IntegerField(read_only=True)
    trainer_name = serializers.CharField(source="trainer.full_name", read_only=True)

    class Meta:
        model = ProgressReport
        fields = (
            "id",
            "trainee_id",
            "trainee_name",
            "trainer_id",
            "trainer_name",
            "content",
            "created_at",
        )
        read_only_fields = fields


class ProgressReportCreateSerializer(serializers.Serializer):
    trainee_id = serializers.IntegerField(min_value=1, required=True)
    content = serializers.CharField(required=True)


class ProgressReportListQuerySerializer(serializers.Serializer):
    trainee_id = serializers.IntegerField(min_value=1, required=False)