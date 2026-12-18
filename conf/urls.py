from django.urls import path, include
from django.contrib import admin
from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

urlpatterns_api_v1 = [
    path("auth/", include("apps.users.api.urls")),
    path("staff/", include("apps.staff.api.urls")),
    path("plans/", include("apps.plans.api.urls")),
    path('trainees/', include("apps.trainees.api.urls")), 
    path("subscriptions/", include("apps.subscriptions.api.subscriptions-urls")),
    path("payments/", include("apps.subscriptions.api.payments-urls")), 
    path("attendance/", include("apps.attendance.api.urls")),
    path("audit-logs/", include("apps.finance.api.audit-urls")), 

    # Finance API Endpoints
    path("/", include("apps.finance.api.finance-urls"))
]

# OpenAPI Schema & Swagger UI (Admin Session Only)
openAPISchema_urls = [
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

urlpatterns = [
    path("api/v1/", include(urlpatterns_api_v1)),
]

urlpatterns += openAPISchema_urls
