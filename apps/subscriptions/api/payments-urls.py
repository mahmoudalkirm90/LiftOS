from django.urls import path
from apps.subscriptions.api.views import PaymentListCreateView

urlpatterns = [
    path("", PaymentListCreateView.as_view(), name="payment-list-create"),
]