from django.urls import path

from apps.users.api.views import (
    LoginView,
    LogoutView,
    TokenRefreshView,
    MeView, 
    ChangePasswordView
    )

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("password/change", ChangePasswordView.as_view(), name = "auth-change-password")
]
