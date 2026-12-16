from django.urls import path

from apps.trainees.api.views import TraineeDetailView, TraineeListCreateView

urlpatterns = [
    path("", TraineeListCreateView.as_view(), name="trainee-list-create"),
    path("<int:id>/", TraineeDetailView.as_view(), name="trainee-detail"),
]
