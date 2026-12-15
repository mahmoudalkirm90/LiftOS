from django.urls import path

from apps.staff.api.views import StaffDetailView, StaffListCreateView

urlpatterns = [
    path("", StaffListCreateView.as_view(), name="staff-list-create"),
    path("<int:id>/", StaffDetailView.as_view(), name="staff-detail"),
]