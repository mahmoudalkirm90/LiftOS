from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers

from apps.training.api.serializers import (
    DietPlanCreateSerializer,
    DietPlanListQuerySerializer,
    DietPlanReadSerializer,
    DietPlanUpdateSerializer,
    ExerciseLogCreateSerializer,
    ExerciseLogListQuerySerializer,
    ExerciseLogReadSerializer,
    MeWorkoutPlanQuerySerializer,
    ProgressReportCreateSerializer,
    ProgressReportListQuerySerializer,
    ProgressReportReadSerializer,
    TraineeMeasurementsUpdateSerializer,
    TrainingTraineeProfileReadSerializer,
    WorkoutPlanCreateSerializer,
    WorkoutPlanListQuerySerializer,
    WorkoutPlanReadSerializer,
    WorkoutPlanUpdateSerializer,
)
from core.docs import (
    FORBIDDEN_RESPONSE,
    UNAUTHORIZED_RESPONSE,
    created_response,
    error_example,
    error_response,
    ok_response,
    throttled_response,
)


class TrainingDocTags:
    TRAINER = "Training (Trainer)"
    TRAINEE = "Trainee Portal (Me)"


class TrainingPaginationMetaDocSerializer(serializers.Serializer):
    count = serializers.IntegerField(read_only=True)
    page = serializers.IntegerField(read_only=True)
    page_size = serializers.IntegerField(read_only=True)
    total_pages = serializers.IntegerField(read_only=True)
    next = serializers.URLField(allow_null=True, read_only=True)
    previous = serializers.URLField(allow_null=True, read_only=True)


class TrainingMetaWrapperDocSerializer(serializers.Serializer):
    pagination = TrainingPaginationMetaDocSerializer(read_only=True)


def _paginated_response(name: str, description: str, item_serializer) -> OpenApiResponse:
    return OpenApiResponse(
        response=inline_serializer(
            name=name,
            fields={
                "success": serializers.BooleanField(default=True),
                "message": serializers.CharField(default="Data retrieved successfully."),
                "data": item_serializer(many=True, read_only=True),
                "meta": TrainingMetaWrapperDocSerializer(read_only=True),
            },
        ),
        description=description,
    )


TRAINEE_NOT_FOUND_RESPONSE = error_response(
    description="Trainee profile not found.",
    examples=[
        error_example(
            name="Trainee Not Found",
            code="TRAINEE_NOT_FOUND",
            message="Trainee profile not found.",
        ),
    ],
)

TRAINER_SCOPE_FORBIDDEN_RESPONSE = error_response(
    description="Only TRAINER accounts may access this endpoint, and only for their assigned trainees (BR-08).",
    examples=[
        error_example(
            name="Permission Denied",
            code="PERMISSION_DENIED",
            message="You do not have permission to perform this action.",
        ),
        error_example(
            name="Trainee Not Assigned",
            code="TRAINEE_NOT_ASSIGNED",
            message="You can only access trainees assigned to you.",
        ),
    ],
)


list_trainer_trainees_docs = extend_schema(
    operation_id="trainer_trainees_list",
    tags=[TrainingDocTags.TRAINER],
    summary="List trainees assigned to current trainer",
    description="Paginated list of trainees assigned to the authenticated TRAINER (FR-TRN-01, BR-08).",
    responses={
        200: _paginated_response(
            name="TrainerTraineesListSuccessEnvelope",
            description="Assigned trainees returned.",
            item_serializer=TrainingTraineeProfileReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


update_trainee_measurements_docs = extend_schema(
    operation_id="trainer_trainee_measurements_update",
    tags=[TrainingDocTags.TRAINER],
    summary="Update assigned trainee physical measurements",
    description="Updates weight_kg, body_mass, or daily_calories for an assigned trainee (FR-TRN-01, BR-08).",
    request=TraineeMeasurementsUpdateSerializer,
    responses={
        200: ok_response(
            name="TrainerMeasurementsUpdateSuccessEnvelope",
            description="Measurements updated successfully.",
            data_serializer=TrainingTraineeProfileReadSerializer,
            default_message="Trainee measurements updated successfully.",
        ),
        400: error_response(
            description="Invalid or non-positive measurements.",
            examples=[
                error_example(
                    name="Invalid Measurement",
                    code="INVALID_MEASUREMENT",
                    message="Physical measurements must be positive numbers greater than zero.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)


list_workout_plans_docs = extend_schema(
    operation_id="workout_plans_list",
    tags=[TrainingDocTags.TRAINER],
    summary="List workout plans for trainer's assigned trainees",
    description="Paginated list of workout plans for trainees assigned to the current trainer (FR-TRN-02, BR-08).",
    parameters=[WorkoutPlanListQuerySerializer],
    responses={
        200: _paginated_response(
            name="WorkoutPlanListSuccessEnvelope",
            description="Workout plans returned.",
            item_serializer=WorkoutPlanReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_workout_plan_docs = extend_schema(
    operation_id="workout_plans_create",
    tags=[TrainingDocTags.TRAINER],
    summary="Create active workout plan with exercises",
    description="Creates a new active workout plan and automatically archives any previous active plan for the same trainee (FR-TRN-02, BR-09).",
    request=WorkoutPlanCreateSerializer,
    responses={
        201: created_response(
            name="WorkoutPlanCreateSuccessEnvelope",
            description="Workout plan created successfully.",
            data_serializer=WorkoutPlanReadSerializer,
            default_message="Workout plan created successfully.",
        ),
        400: error_response(
            description="Empty exercises list or invalid exercise values.",
            examples=[
                error_example(
                    name="Empty Exercises",
                    code="EMPTY_WORKOUT_EXERCISES",
                    message="Workout plan must include at least one exercise.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)


update_workout_plan_docs = extend_schema(
    operation_id="workout_plans_partial_update",
    tags=[TrainingDocTags.TRAINER],
    summary="Update workout plan or exercises",
    description="Partially updates title, active status, or exercises for an assigned trainee's workout plan (FR-TRN-02, BR-08, BR-09).",
    request=WorkoutPlanUpdateSerializer,
    responses={
        200: ok_response(
            name="WorkoutPlanUpdateSuccessEnvelope",
            description="Workout plan updated successfully.",
            data_serializer=WorkoutPlanReadSerializer,
            default_message="Workout plan updated successfully.",
        ),
        400: error_response(
            description="Validation error or invalid exercise data.",
            examples=[
                error_example(
                    name="Invalid Exercise",
                    code="INVALID_WORKOUT_EXERCISE",
                    message="Invalid workout exercise data.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: error_response(
            description="Workout plan not found.",
            examples=[
                error_example(
                    name="Workout Plan Not Found",
                    code="WORKOUT_PLAN_NOT_FOUND",
                    message="Workout plan not found.",
                ),
            ],
        ),
        409: error_response(
            description="Exercises cannot be replaced because logs already reference them.",
            examples=[
                error_example(
                    name="Exercises Have Logs",
                    code="WORKOUT_EXERCISE_HAS_LOGS",
                    message="Cannot replace exercises because this workout plan already has exercise logs. Create a new workout plan instead to archive this one.",
                ),
            ],
        ),
        429: throttled_response("30/min per user"),
    },
)


list_diet_plans_docs = extend_schema(
    operation_id="diet_plans_list",
    tags=[TrainingDocTags.TRAINER],
    summary="List diet plans for trainer's assigned trainees",
    description="Paginated list of diet plans for trainees assigned to the current trainer (FR-TRN-03, BR-08).",
    parameters=[DietPlanListQuerySerializer],
    responses={
        200: _paginated_response(
            name="DietPlanListSuccessEnvelope",
            description="Diet plans returned.",
            item_serializer=DietPlanReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_diet_plan_docs = extend_schema(
    operation_id="diet_plans_create",
    tags=[TrainingDocTags.TRAINER],
    summary="Create active diet plan",
    description="Creates a new active diet plan and automatically archives any previous active diet plan for the same trainee (FR-TRN-03, BR-09).",
    request=DietPlanCreateSerializer,
    responses={
        201: created_response(
            name="DietPlanCreateSuccessEnvelope",
            description="Diet plan created successfully.",
            data_serializer=DietPlanReadSerializer,
            default_message="Diet plan created successfully.",
        ),
        400: error_response(
            description="Invalid meals_details or empty title.",
            examples=[
                error_example(
                    name="Invalid Meals Details",
                    code="INVALID_MEALS_DETAILS",
                    message="meals_details must be a valid non-empty JSON object.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)


update_diet_plan_docs = extend_schema(
    operation_id="diet_plans_partial_update",
    tags=[TrainingDocTags.TRAINER],
    summary="Update diet plan",
    description="Partially updates title, meals_details, or active status for an assigned trainee's diet plan (FR-TRN-03, BR-08).",
    request=DietPlanUpdateSerializer,
    responses={
        200: ok_response(
            name="DietPlanUpdateSuccessEnvelope",
            description="Diet plan updated successfully.",
            data_serializer=DietPlanReadSerializer,
            default_message="Diet plan updated successfully.",
        ),
        400: error_response(
            description="Invalid meals_details or title.",
            examples=[
                error_example(
                    name="Invalid Meals Details",
                    code="INVALID_MEALS_DETAILS",
                    message="meals_details must be a valid non-empty JSON object.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: error_response(
            description="Diet plan not found.",
            examples=[
                error_example(
                    name="Diet Plan Not Found",
                    code="DIET_PLAN_NOT_FOUND",
                    message="Diet plan not found.",
                ),
            ],
        ),
        429: throttled_response("30/min per user"),
    },
)


list_trainer_trainee_logs_docs = extend_schema(
    operation_id="trainer_trainee_exercise_logs_list",
    tags=[TrainingDocTags.TRAINER],
    summary="Monitor assigned trainee weight progression logs",
    description="Paginated exercise logs for an assigned trainee, optionally filtered by workout_exercise_id (FR-TRN-04, BR-08).",
    parameters=[ExerciseLogListQuerySerializer],
    responses={
        200: _paginated_response(
            name="TrainerExerciseLogListSuccessEnvelope",
            description="Trainee exercise logs returned.",
            item_serializer=ExerciseLogReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


list_progress_reports_docs = extend_schema(
    operation_id="progress_reports_list",
    tags=[TrainingDocTags.TRAINER],
    summary="List progress reports written by trainer",
    description="Paginated list of progress reports authored by the current trainer for assigned trainees (FR-TRN-04, BR-08).",
    parameters=[ProgressReportListQuerySerializer],
    responses={
        200: _paginated_response(
            name="ProgressReportListSuccessEnvelope",
            description="Progress reports returned.",
            item_serializer=ProgressReportReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


create_progress_report_docs = extend_schema(
    operation_id="progress_reports_create",
    tags=[TrainingDocTags.TRAINER],
    summary="Write periodic progress report for assigned trainee",
    description="Creates a read-only progress report for an assigned trainee (FR-TRN-04, BR-10).",
    request=ProgressReportCreateSerializer,
    responses={
        201: created_response(
            name="ProgressReportCreateSuccessEnvelope",
            description="Progress report created successfully.",
            data_serializer=ProgressReportReadSerializer,
            default_message="Progress report created successfully.",
        ),
        400: error_response(
            description="Empty report content or deactivated trainee.",
            examples=[
                error_example(
                    name="Empty Content",
                    code="EMPTY_PROGRESS_REPORT",
                    message="Progress report content cannot be empty.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: TRAINER_SCOPE_FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("30/min per user"),
    },
)


me_profile_docs = extend_schema(
    operation_id="me_profile_retrieve",
    tags=[TrainingDocTags.TRAINEE],
    summary="Get own profile, measurements & subscription status",
    description="Returns the authenticated trainee's profile, measurements, assigned trainer, and current subscription status (FR-MEM-01, BR-11).",
    responses={
        200: ok_response(
            name="MeProfileSuccessEnvelope",
            description="Trainee profile returned.",
            data_serializer=TrainingTraineeProfileReadSerializer,
            default_message="Trainee profile retrieved successfully.",
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


me_workout_plan_docs = extend_schema(
    operation_id="me_workout_plan_retrieve",
    tags=[TrainingDocTags.TRAINEE],
    summary="Get active workout plan (filterable by day)",
    description="Returns the authenticated trainee's active workout plan, optionally filtered by day_of_week (FR-MEM-02, BR-11).",
    parameters=[MeWorkoutPlanQuerySerializer],
    responses={
        200: ok_response(
            name="MeWorkoutPlanSuccessEnvelope",
            description="Active workout plan returned.",
            data_serializer=WorkoutPlanReadSerializer,
            default_message="Active workout plan retrieved successfully.",
        ),
        400: error_response(
            description="Invalid day_of_week query parameter.",
            examples=[
                error_example(
                    name="Invalid Day",
                    code="INVALID_DAY_OF_WEEK",
                    message="Invalid day_of_week. Allowed values: SAT, SUN, MON, TUE, WED, THU, FRI.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="No active workout plan found.",
            examples=[
                error_example(
                    name="No Active Workout Plan",
                    code="ACTIVE_WORKOUT_PLAN_NOT_FOUND",
                    message="No active workout plan found.",
                ),
            ],
        ),
        429: throttled_response("120/min per user"),
    },
)


me_diet_plan_docs = extend_schema(
    operation_id="me_diet_plan_retrieve",
    tags=[TrainingDocTags.TRAINEE],
    summary="Get active diet plan",
    description="Returns the authenticated trainee's active diet plan (FR-MEM-02, BR-11).",
    responses={
        200: ok_response(
            name="MeDietPlanSuccessEnvelope",
            description="Active diet plan returned.",
            data_serializer=DietPlanReadSerializer,
            default_message="Active diet plan retrieved successfully.",
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: error_response(
            description="No active diet plan found.",
            examples=[
                error_example(
                    name="No Active Diet Plan",
                    code="ACTIVE_DIET_PLAN_NOT_FOUND",
                    message="No active diet plan found.",
                ),
            ],
        ),
        429: throttled_response("120/min per user"),
    },
)


me_list_exercise_logs_docs = extend_schema(
    operation_id="me_exercise_logs_list",
    tags=[TrainingDocTags.TRAINEE],
    summary="Get own exercise weight logs / progression curve",
    description="Paginated list of the trainee's own exercise logs, optionally filtered by workout_exercise_id (FR-MEM-04).",
    parameters=[ExerciseLogListQuerySerializer],
    responses={
        200: _paginated_response(
            name="MeExerciseLogListSuccessEnvelope",
            description="Exercise logs returned.",
            item_serializer=ExerciseLogReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)


me_create_exercise_log_docs = extend_schema(
    operation_id="me_exercise_logs_create",
    tags=[TrainingDocTags.TRAINEE],
    summary="Log actual weight lifted in a set",
    description="Requires an active subscription, an exercise belonging to the trainee's active workout plan, set_number >= 1, and weight_kg > 0 (FR-MEM-03, BR-12).",
    request=ExerciseLogCreateSerializer,
    responses={
        201: created_response(
            name="MeExerciseLogCreateSuccessEnvelope",
            description="Exercise weight logged successfully.",
            data_serializer=ExerciseLogReadSerializer,
            default_message="Exercise weight logged successfully.",
        ),
        400: error_response(
            description="Exercise not in active workout plan or invalid set_number/weight_kg.",
            examples=[
                error_example(
                    name="Exercise Outside Active Plan",
                    code="EXERCISE_NOT_IN_ACTIVE_PLAN",
                    message="Selected exercise does not belong to your active workout plan.",
                ),
                error_example(
                    name="Invalid Exercise Log",
                    code="INVALID_EXERCISE_LOG",
                    message="set_number must be at least 1 and weight_kg must be greater than zero.",
                ),
            ],
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: error_response(
            description="Trainee lacks an active subscription or role permission (BR-12).",
            examples=[
                error_example(
                    name="No Active Subscription",
                    code="NO_ACTIVE_SUBSCRIPTION",
                    message="An active subscription is required to log exercise weights.",
                ),
            ],
        ),
        404: error_response(
            description="Workout exercise not found.",
            examples=[
                error_example(
                    name="Exercise Not Found",
                    code="WORKOUT_EXERCISE_NOT_FOUND",
                    message="Workout exercise not found.",
                ),
            ],
        ),
        429: throttled_response("60/min per user"),
    },
)


me_progress_reports_docs = extend_schema(
    operation_id="me_progress_reports_list",
    tags=[TrainingDocTags.TRAINEE],
    summary="Get trainer progress reports (Read-Only)",
    description="Paginated read-only list of progress reports written for the authenticated trainee (FR-MEM-04, BR-10).",
    responses={
        200: _paginated_response(
            name="MeProgressReportListSuccessEnvelope",
            description="Progress reports returned.",
            item_serializer=ProgressReportReadSerializer,
        ),
        401: UNAUTHORIZED_RESPONSE,
        403: FORBIDDEN_RESPONSE,
        404: TRAINEE_NOT_FOUND_RESPONSE,
        429: throttled_response("120/min per user"),
    },
)