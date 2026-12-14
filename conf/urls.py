from django.urls import path, include

urlpatterns_api_v1 = [
    path("v1/auth/", include("apps.users.api.urls")),
]
from django.contrib import admin
from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

# OpenAPI Schema & Swagger UI (Admin Session Only)
openAPISchema_urls = [
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

urlpatterns = [
    path("api/", include(urlpatterns_api_v1)),
]

urlpatterns += openAPISchema_urls
