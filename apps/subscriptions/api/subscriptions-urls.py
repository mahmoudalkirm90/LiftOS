from django.urls import path
 
from apps.subscriptions.api.views import (
    SubscriptionDiscountView,
    SubscriptionListCreateView,
)
 
urlpatterns = [
    # List & Create
    path("", SubscriptionListCreateView.as_view(), name="subscription-list-create"),
    
    # Subscirption Discount by id
    path(
        "<int:id>/discount/",
        SubscriptionDiscountView.as_view(),
        name="subscription-discount",
    ),
]