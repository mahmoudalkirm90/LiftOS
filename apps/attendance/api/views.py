from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.attendance.api.serializers import (
    AttendanceCheckInSerializer,
    AttendanceListQuerySerializer,
    AttendanceReadSerializer,
)
from apps.attendance.api.docs import (
    list_attendance_docs, 
    check_in_attendance_docs
)
from apps.attendance.services import AttendanceService
from apps.attendance.throttles import AttendanceCheckInRateThrottle
from apps.users.permissions import IsReceptionistOrOwner
from core.pagination import StandardPagination


class AttendanceListCreateView(APIView):

    permission_classes = (IsReceptionistOrOwner,)

    # Enforce check in rate limiting on write operation only     
    def get_throttles(self):
        if self.request.method == "POST":
            return [AttendanceCheckInRateThrottle()]
        return super().get_throttles()

    @list_attendance_docs
    def get(self, request):
        self.response_message = "Attendance records retrieved successfully."
        query_serializer = AttendanceListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        queryset = AttendanceService.list_attendance(
            trainee_id=params.get("trainee_id"),
            check_in_date=params.get("date"),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AttendanceReadSerializer(page, many=True)  #Output serializer
        return paginator.get_paginated_response(serializer.data)

    @check_in_attendance_docs
    def post(self, request):
        self.response_message = "Trainee checked in successfully."
        serializer = AttendanceCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        attendance = AttendanceService.check_in(
            actor=request.user,
            request=request,
            trainee_id=serializer.validated_data["trainee_id"],
        )
        return Response(
            AttendanceReadSerializer(attendance).data,
            status=status.HTTP_201_CREATED,
        )
