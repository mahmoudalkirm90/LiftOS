from rest_framework import status

from core.exceptions import BusinessRuleError


class TrainingTraineeNotFoundError(BusinessRuleError):
    """Raised when a target TraineeProfile ID does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Trainee profile not found."
    default_code = "TRAINEE_NOT_FOUND"


class TraineeNotAssignedError(BusinessRuleError):
    """Raised when a trainer tries to access or modify an unassigned trainee (BR-08)."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You can only access trainees assigned to you."
    default_code = "TRAINEE_NOT_ASSIGNED"


class InactiveTraineeTrainingError(BusinessRuleError):
    """Raised when attempting to manage plans/reports for a deactivated trainee (BR-01)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Cannot perform this action for a deactivated trainee account."
    default_code = "INACTIVE_TRAINEE"


class InvalidMeasurementError(BusinessRuleError):
    """Raised when physical measurements are missing or non-positive."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Physical measurements must be positive numbers greater than zero."
    default_code = "INVALID_MEASUREMENT"


class WorkoutPlanNotFoundError(BusinessRuleError):
    """Raised when a workout plan ID does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Workout plan not found."
    default_code = "WORKOUT_PLAN_NOT_FOUND"


class ActiveWorkoutPlanNotFoundError(BusinessRuleError):
    """Raised when a trainee has no active workout plan."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "No active workout plan found."
    default_code = "ACTIVE_WORKOUT_PLAN_NOT_FOUND"


class WorkoutPlanAccessDeniedError(BusinessRuleError):
    """Raised when a trainer tries to modify a workout plan outside their assigned trainees (BR-08)."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You do not have permission to access this workout plan."
    default_code = "WORKOUT_PLAN_ACCESS_DENIED"


class EmptyWorkoutExercisesError(BusinessRuleError):
    """Raised when creating or replacing a workout plan with zero exercises (BR-09)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Workout plan must include at least one exercise."
    default_code = "EMPTY_WORKOUT_EXERCISES"


class InvalidWorkoutExerciseError(BusinessRuleError):
    """Raised when exercise day, sets, reps, or name fail validation (BR-09)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid workout exercise data."
    default_code = "INVALID_WORKOUT_EXERCISE"


class WorkoutExerciseHasLogsError(BusinessRuleError):
    """Raised when attempting to remove exercises that already have logged sets."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = (
        "Cannot replace exercises because this workout plan already has exercise logs. "
        "Create a new workout plan instead to archive this one."
    )
    default_code = "WORKOUT_EXERCISE_HAS_LOGS"


class DietPlanNotFoundError(BusinessRuleError):
    """Raised when a diet plan ID does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Diet plan not found."
    default_code = "DIET_PLAN_NOT_FOUND"


class ActiveDietPlanNotFoundError(BusinessRuleError):
    """Raised when a trainee has no active diet plan."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "No active diet plan found."
    default_code = "ACTIVE_DIET_PLAN_NOT_FOUND"


class DietPlanAccessDeniedError(BusinessRuleError):
    """Raised when a trainer tries to modify a diet plan outside their assigned trainees (BR-08)."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You do not have permission to access this diet plan."
    default_code = "DIET_PLAN_ACCESS_DENIED"


class InvalidMealsDetailsError(BusinessRuleError):
    """Raised when meals_details is not a valid non-empty JSON object."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "meals_details must be a valid non-empty JSON object."
    default_code = "INVALID_MEALS_DETAILS"


class EmptyProgressReportError(BusinessRuleError):
    """Raised when progress report content is empty or whitespace."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Progress report content cannot be empty."
    default_code = "EMPTY_PROGRESS_REPORT"


class TraineeProfileMissingError(BusinessRuleError):
    """Raised if an authenticated TRAINEE user has no linked TraineeProfile."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Trainee profile not found for this account."
    default_code = "TRAINEE_PROFILE_NOT_FOUND"


class NoActiveSubscriptionForTrainingError(BusinessRuleError):
    """Raised when a trainee without an ACTIVE subscription tries to log weights (BR-12)."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "An active subscription is required to log exercise weights."
    default_code = "NO_ACTIVE_SUBSCRIPTION"


class WorkoutExerciseNotFoundError(BusinessRuleError):
    """Raised when workout_exercise_id does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Workout exercise not found."
    default_code = "WORKOUT_EXERCISE_NOT_FOUND"


class ExerciseNotInActivePlanError(BusinessRuleError):
    """Raised when a trainee logs weight for an exercise outside their active workout plan (BR-12)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Selected exercise does not belong to your active workout plan."
    default_code = "EXERCISE_NOT_IN_ACTIVE_PLAN"


class InvalidExerciseLogError(BusinessRuleError):
    """Raised when set_number < 1 or weight_kg <= 0."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "set_number must be at least 1 and weight_kg must be greater than zero."
    default_code = "INVALID_EXERCISE_LOG"


class InvalidDayOfWeekError(BusinessRuleError):
    """Raised when day_of_week query filter is invalid."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid day_of_week. Allowed values: SAT, SUN, MON, TUE, WED, THU, FRI."
    default_code = "INVALID_DAY_OF_WEEK"