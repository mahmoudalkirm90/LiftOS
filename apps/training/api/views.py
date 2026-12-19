from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.training.api.docs import (
    create_diet_plan_docs,
    create_progress_report_docs,
    create_workout_plan_docs,
    list_diet_plans_docs,
    list_progress_reports_docs,
    list_trainer_trainee_logs_docs,
    list_trainer_trainees_docs,
    list_workout_plans_docs,
    me_create_exercise_log_docs,
    me_diet_plan_docs,
    me_list_exercise_logs_docs,
    me_profile_docs,
    me_progress_reports_docs,
    me_workout_plan_docs,
    update_diet_plan_docs,
    update_trainee_measurements_docs,
    update_workout_plan_docs,
)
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
from apps.training.services import TraineePortalService, TrainerTrainingService
from apps.training.throttles import (
    TraineeExerciseLogRateThrottle,
    TrainerWriteRateThrottle,
)
from apps.users.permissions import IsTrainee, IsTrainer
from core.pagination import StandardPagination


class TrainerTraineeListView(APIView):
    permission_classes = (IsTrainer,)

    @list_trainer_trainees_docs
    def get(self, request):
        self.response_message = "Assigned trainees retrieved successfully."
        queryset = TrainerTrainingService.list_assigned_trainees(trainer=request.user)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            TrainingTraineeProfileReadSerializer(page, many=True).data
        )


class TrainerTraineeMeasurementsView(APIView):
    permission_classes = (IsTrainer,)
    throttle_classes = (TrainerWriteRateThrottle,)

    @update_trainee_measurements_docs
    def patch(self, request, id: int):
        self.response_message = "Trainee measurements updated successfully."
        serializer = TraineeMeasurementsUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        profile = TrainerTrainingService.update_trainee_measurements(
            actor=request.user,
            request=request,
            trainee_id=id,
            data=serializer.validated_data,
        )
        return Response(
            TrainingTraineeProfileReadSerializer(profile).data,
            status=status.HTTP_200_OK,
        )


class WorkoutPlanListCreateView(APIView):
    permission_classes = (IsTrainer,)

    def get_throttles(self):
        if self.request.method == "POST":
            return [TrainerWriteRateThrottle()]
        return super().get_throttles()

    @list_workout_plans_docs
    def get(self, request):
        self.response_message = "Workout plans retrieved successfully."
        query_serializer = WorkoutPlanListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        queryset = TrainerTrainingService.list_workout_plans(
            trainer=request.user,
            trainee_id=params.get("trainee_id"),
            is_active=params.get("is_active"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            WorkoutPlanReadSerializer(page, many=True).data
        )

    @create_workout_plan_docs
    def post(self, request):
        self.response_message = "Workout plan created successfully."
        serializer = WorkoutPlanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        plan = TrainerTrainingService.create_workout_plan(
            actor=request.user,
            request=request,
            trainee_id=validated["trainee_id"],
            title=validated["title"],
            exercises=validated["exercises"],
        )
        return Response(
            WorkoutPlanReadSerializer(plan).data,
            status=status.HTTP_201_CREATED,
        )


class WorkoutPlanDetailView(APIView):
    permission_classes = (IsTrainer,)
    throttle_classes = (TrainerWriteRateThrottle,)

    @update_workout_plan_docs
    def patch(self, request, id: int):
        self.response_message = "Workout plan updated successfully."
        serializer = WorkoutPlanUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        plan = TrainerTrainingService.update_workout_plan(
            actor=request.user,
            request=request,
            plan_id=id,
            data=serializer.validated_data,
        )
        return Response(
            WorkoutPlanReadSerializer(plan).data,
            status=status.HTTP_200_OK,
        )


class DietPlanListCreateView(APIView):
    permission_classes = (IsTrainer,)

    def get_throttles(self):
        if self.request.method == "POST":
            return [TrainerWriteRateThrottle()]
        return super().get_throttles()

    @list_diet_plans_docs
    def get(self, request):
        self.response_message = "Diet plans retrieved successfully."
        query_serializer = DietPlanListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        queryset = TrainerTrainingService.list_diet_plans(
            trainer=request.user,
            trainee_id=params.get("trainee_id"),
            is_active=params.get("is_active"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            DietPlanReadSerializer(page, many=True).data
        )

    @create_diet_plan_docs
    def post(self, request):
        self.response_message = "Diet plan created successfully."
        serializer = DietPlanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        plan = TrainerTrainingService.create_diet_plan(
            actor=request.user,
            request=request,
            trainee_id=validated["trainee_id"],
            title=validated["title"],
            meals_details=validated["meals_details"],
        )
        return Response(
            DietPlanReadSerializer(plan).data,
            status=status.HTTP_201_CREATED,
        )


class DietPlanDetailView(APIView):
    permission_classes = (IsTrainer,)
    throttle_classes = (TrainerWriteRateThrottle,)

    @update_diet_plan_docs
    def patch(self, request, id: int):
        self.response_message = "Diet plan updated successfully."
        serializer = DietPlanUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        plan = TrainerTrainingService.update_diet_plan(
            actor=request.user,
            request=request,
            plan_id=id,
            data=serializer.validated_data,
        )
        return Response(
            DietPlanReadSerializer(plan).data,
            status=status.HTTP_200_OK,
        )


class TrainerTraineeExerciseLogsView(APIView):
    permission_classes = (IsTrainer,)

    @list_trainer_trainee_logs_docs
    def get(self, request, id: int):
        self.response_message = "Trainee exercise logs retrieved successfully."
        query_serializer = ExerciseLogListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        queryset = TrainerTrainingService.list_trainee_exercise_logs(
            trainer=request.user,
            trainee_id=id,
            workout_exercise_id=query_serializer.validated_data.get("workout_exercise_id"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            ExerciseLogReadSerializer(page, many=True).data
        )


class ProgressReportListCreateView(APIView):
    permission_classes = (IsTrainer,)

    def get_throttles(self):
        if self.request.method == "POST":
            return [TrainerWriteRateThrottle()]
        return super().get_throttles()

    @list_progress_reports_docs
    def get(self, request):
        self.response_message = "Progress reports retrieved successfully."
        query_serializer = ProgressReportListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        queryset = TrainerTrainingService.list_progress_reports(
            trainer=request.user,
            trainee_id=query_serializer.validated_data.get("trainee_id"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            ProgressReportReadSerializer(page, many=True).data
        )

    @create_progress_report_docs
    def post(self, request):
        self.response_message = "Progress report created successfully."
        serializer = ProgressReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        report = TrainerTrainingService.create_progress_report(
            actor=request.user,
            request=request,
            trainee_id=validated["trainee_id"],
            content=validated["content"],
        )
        return Response(
            ProgressReportReadSerializer(report).data,
            status=status.HTTP_201_CREATED,
        )


class MeProfileView(APIView):
    permission_classes = (IsTrainee,)

    @me_profile_docs
    def get(self, request):
        self.response_message = "Trainee profile retrieved successfully."
        profile = TraineePortalService.get_own_profile(user=request.user)
        return Response(
            TrainingTraineeProfileReadSerializer(profile).data,
            status=status.HTTP_200_OK,
        )


class MeWorkoutPlanView(APIView):
    permission_classes = (IsTrainee,)

    @me_workout_plan_docs
    def get(self, request):
        self.response_message = "Active workout plan retrieved successfully."
        query_serializer = MeWorkoutPlanQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        plan = TraineePortalService.get_active_workout_plan(
            user=request.user,
            day_of_week=query_serializer.validated_data.get("day_of_week"),
        )
        return Response(
            WorkoutPlanReadSerializer(plan).data,
            status=status.HTTP_200_OK,
        )


class MeDietPlanView(APIView):
    permission_classes = (IsTrainee,)

    @me_diet_plan_docs
    def get(self, request):
        self.response_message = "Active diet plan retrieved successfully."
        plan = TraineePortalService.get_active_diet_plan(user=request.user)
        return Response(
            DietPlanReadSerializer(plan).data,
            status=status.HTTP_200_OK,
        )


class MeExerciseLogListCreateView(APIView):
    permission_classes = (IsTrainee,)

    def get_throttles(self):
        if self.request.method == "POST":
            return [TraineeExerciseLogRateThrottle()]
        return super().get_throttles()

    @me_list_exercise_logs_docs
    def get(self, request):
        self.response_message = "Exercise logs retrieved successfully."
        query_serializer = ExerciseLogListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        queryset = TraineePortalService.list_own_exercise_logs(
            user=request.user,
            workout_exercise_id=query_serializer.validated_data.get("workout_exercise_id"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            ExerciseLogReadSerializer(page, many=True).data
        )

    @me_create_exercise_log_docs
    def post(self, request):
        self.response_message = "Exercise weight logged successfully."
        serializer = ExerciseLogCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        log = TraineePortalService.log_exercise_weight(
            actor=request.user,
            request=request,
            workout_exercise_id=validated["workout_exercise_id"],
            set_number=validated["set_number"],
            weight_kg=validated["weight_kg"],
        )
        return Response(
            ExerciseLogReadSerializer(log).data,
            status=status.HTTP_201_CREATED,
        )


class MeProgressReportListView(APIView):
    permission_classes = (IsTrainee,)

    @me_progress_reports_docs
    def get(self, request):
        self.response_message = "Progress reports retrieved successfully."
        queryset = TraineePortalService.list_own_progress_reports(user=request.user)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(
            ProgressReportReadSerializer(page, many=True).data
        )