from django.urls import path

from apps.attendance.api.views import AttendanceListCreateView

urlpatterns = [
    path("", AttendanceListCreateView.as_view(), name="attendance-list-create"),
]
