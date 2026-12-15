from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.staff.api.serializers import (
    StaffCreateSerializer,
    StaffListQuerySerializer,
    StaffReadSerializer,
    StaffUpdateSerializer,
)
from apps.staff.api.docs import (
    create_staff_docs,
    list_staff_docs,
    retrieve_staff_docs,
    update_staff_docs,
)

from apps.staff.services import StaffService
from apps.staff.throttles import StaffWriteRateThrottle
from core.pagination import StandardPagination
from apps.users.permissions import IsOwner


class StaffListCreateView(APIView):
    """GET & POST /api/v1/staff/ — Owner-only staff listing and creation (FR-OWN-01)."""

    permission_classes = (IsOwner,)

    """
        POST (write on staff) => staff_write throttle rate. 
        GET => General auth user throttle rate.
    """
    def get_throttles(self):
        if self.request.method == "POST":
            return [StaffWriteRateThrottle()]
        return super().get_throttles()

    @list_staff_docs
    def get(self, request):
        self.response_message = "Staff list retrieved successfully."
        query_serializer = StaffListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        queryset = StaffService.list_staff(
            role=params.get("role"),
            is_active=params.get("is_active"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = StaffReadSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @create_staff_docs
    def post(self, request):
        self.response_message = "Staff member created successfully."
        serializer = StaffCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        staff_user = StaffService.create_staff(
            actor=request.user,
            request=request,
            full_name=validated["full_name"],
            email=validated["email"],
            phone=validated["phone"],
            password=validated["password"],
            role=validated["role"],
        )
        return Response(StaffReadSerializer(staff_user).data, status=status.HTTP_201_CREATED)


class StaffDetailView(APIView):
    """GET & PATCH /api/v1/staff/<id>/ — Retrieve, update, or soft-deactivate staff (BR-01)."""

    permission_classes = (IsOwner,)

    def get_throttles(self):
        if self.request.method == "PATCH":
            return [StaffWriteRateThrottle()]
        return super().get_throttles()

    @retrieve_staff_docs
    def get(self, request, id: int):
        self.response_message = "Staff member retrieved successfully."
        staff_user = StaffService.get_staff_by_id(id)
        return Response(StaffReadSerializer(staff_user).data, status=status.HTTP_200_OK)

    @update_staff_docs
    def patch(self, request, id: int):
        self.response_message = "Staff member updated successfully."
        serializer = StaffUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        staff_user = StaffService.update_staff(
            actor=request.user,
            request=request,
            staff_id=id,
            data=serializer.validated_data,
        )
        return Response(StaffReadSerializer(staff_user).data, status=status.HTTP_200_OK)