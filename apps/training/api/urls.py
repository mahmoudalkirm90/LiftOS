from django.urls import path

from apps.training.api.views import (
    DietPlanDetailView,
    DietPlanListCreateView,
    MeDietPlanView,
    MeExerciseLogListCreateView,
    MeProfileView,
    MeProgressReportListView,
    MeWorkoutPlanView,
    ProgressReportListCreateView,
    TrainerTraineeExerciseLogsView,
    TrainerTraineeListView,
    TrainerTraineeMeasurementsView,
    WorkoutPlanDetailView,
    WorkoutPlanListCreateView,
)

urlpatterns = [
    path("trainer/trainees/", TrainerTraineeListView.as_view(), name="trainer-trainee-list"),
    path(
        "trainer/trainees/<int:id>/measurements/",
        TrainerTraineeMeasurementsView.as_view(),
        name="trainer-trainee-measurements",
    ),
    path(
        "trainer/trainees/<int:id>/exercise-logs/",
        TrainerTraineeExerciseLogsView.as_view(),
        name="trainer-trainee-exercise-logs",
    ),
    path("workout-plans/", WorkoutPlanListCreateView.as_view(), name="workout-plan-list-create"),
    path("workout-plans/<int:id>/", WorkoutPlanDetailView.as_view(), name="workout-plan-detail"),
    path("diet-plans/", DietPlanListCreateView.as_view(), name="diet-plan-list-create"),
    path("diet-plans/<int:id>/", DietPlanDetailView.as_view(), name="diet-plan-detail"),
    path(
        "progress-reports/",
        ProgressReportListCreateView.as_view(),
        name="progress-report-list-create",
    ),
    path("me/profile/", MeProfileView.as_view(), name="me-profile"),
    path("me/workout-plan/", MeWorkoutPlanView.as_view(), name="me-workout-plan"),
    path("me/diet-plan/", MeDietPlanView.as_view(), name="me-diet-plan"),
    path(
        "me/exercise-logs/",
        MeExerciseLogListCreateView.as_view(),
        name="me-exercise-log-list-create",
    ),
    path(
        "me/progress-reports/",
        MeProgressReportListView.as_view(),
        name="me-progress-report-list",
    ),
]