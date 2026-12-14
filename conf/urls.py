from django.urls import path, include

urlpatterns_api_v1 = [
    path("v1/auth/", include("apps.users.api.urls")),
]


urlpatterns = [

    # API v1
    path("api/", include(urlpatterns_api_v1)),

]
