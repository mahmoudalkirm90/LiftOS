from django.urls import path
from apps.plans.api.views import PlanListCreateView, PlanDetailView

urlpatterns = [
    path("plans/", PlanListCreateView.as_view(), name="plan-list-create"),
    path("plans/<int:id>/", PlanDetailView.as_view(), name="plan-detail"),
]