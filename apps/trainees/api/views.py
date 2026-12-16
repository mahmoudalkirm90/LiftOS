from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.trainees.api.serializers import (
    TraineeCreateSerializer,
    TraineeListQuerySerializer,
    TraineeReadSerializer,
    TraineeUpdateSerializer,
)
from apps.trainees.api.docs import (
    create_trainee_docs,
    list_trainees_docs,
    retrieve_trainee_docs,
    update_trainee_docs,
)
from apps.trainees.services import TraineeService
from apps.trainees.throttles import TraineeWriteRateThrottle
from apps.users.permissions import IsReceptionistOrOwner
from core.pagination import StandardPagination


class TraineeListCreateView(APIView):
    """
    GET & POST /api/v1/trainees/
    Receptionist & Owner only.
    """

    permission_classes = (IsReceptionistOrOwner,)

    def get_throttles(self):
        if self.request.method == "POST":
            return [TraineeWriteRateThrottle()]
        return super().get_throttles()

    @list_trainees_docs
    def get(self, request):
        self.response_message = "Trainees list retrieved successfully."
        query_serializer = TraineeListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        queryset = TraineeService.list_trainees(
            search=params.get("search"),
            subscription_status=params.get("subscription_status"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = TraineeReadSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @create_trainee_docs
    def post(self, request):
        self.response_message = "Trainee registered successfully."
        serializer = TraineeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        # Create atomic transaction handled by services 
        profile = TraineeService.create_trainee(
            actor=request.user,
            request=request,
            full_name=validated["full_name"],
            email=validated["email"],
            phone=validated["phone"],
            password=validated["password"],
            trainer_id=validated.get("trainer_id"),
            weight_kg=validated.get("weight_kg"),
            body_mass=validated.get("body_mass"),
            daily_calories=validated.get("daily_calories"),
        )
        return Response(
            TraineeReadSerializer(profile).data,
            status=status.HTTP_201_CREATED,
        )


class TraineeDetailView(APIView):
    
    permission_classes = (IsReceptionistOrOwner,)

    """
    Pathch => Trainee write rate limiting. 
    Get => General auth user rate limiting. 
    """
    def get_throttles(self):
        if self.request.method == "PATCH":
            return [TraineeWriteRateThrottle()]
        return super().get_throttles()

    @retrieve_trainee_docs
    def get(self, request, id: int):
        self.response_message = "Trainee retrieved successfully."
        profile = TraineeService.get_trainee_by_id(id)
        return Response(TraineeReadSerializer(profile).data, status=status.HTTP_200_OK)

    @update_trainee_docs
    def patch(self, request, id: int):
        self.response_message = "Trainee updated successfully."
        serializer = TraineeUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        # Atomic tranaction of update trainee profile
        profile = TraineeService.update_trainee(
            actor=request.user,
            request=request,
            trainee_id=id,
            data=serializer.validated_data,
        )
        return Response(TraineeReadSerializer(profile).data, status=status.HTTP_200_OK)
