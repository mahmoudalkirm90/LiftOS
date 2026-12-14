from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.api.serializers import (
    LoginSerializer,
    LogoutSerializer,
    TokenRefreshSerializer,
)


class LoginView(APIView):
    """POST /api/v1/auth/login/ — Public JWT login for all 4 roles."""

    permission_classes = (AllowAny,)
    authentication_classes = ()
    response_message = "Logged in successfully."

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class TokenRefreshView(APIView):
    """POST /api/v1/auth/token/refresh/ — Refresh stateless JWT access token."""

    permission_classes = (AllowAny,)
    authentication_classes = ()
    response_message = "Access token refreshed successfully."

    def post(self, request):
        serializer = TokenRefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """POST /api/v1/auth/logout/ — Blacklist refresh token on logout."""

    permission_classes = (IsAuthenticated,)
    response_message = "Logged out successfully."

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(None, status=status.HTTP_200_OK)
