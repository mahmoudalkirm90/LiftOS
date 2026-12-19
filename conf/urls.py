from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns_api_v1 = [
    path("auth/", include("apps.users.api.urls")),
    path("staff/", include("apps.staff.api.urls")),
    path("plans/", include("apps.plans.api.urls")),
    path("trainees/", include("apps.trainees.api.urls")),
    path("subscriptions/", include("apps.subscriptions.api.subscriptions-urls")),
    path("payments/", include("apps.subscriptions.api.payments-urls")),
    path("attendance/", include("apps.attendance.api.urls")),
    path("audit-logs/", include("apps.finance.api.audit-urls")),
    path("", include("apps.finance.api.finance-urls")),
    path("", include("apps.training.api.urls")),
]

openAPISchema_urls = [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

urlpatterns = [
    path("api/v1/", include(urlpatterns_api_v1)),
]

urlpatterns += openAPISchema_urls