from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.api.serializers import (
    LoginSerializer,
    LogoutSerializer,
    TokenRefreshSerializer,
    MeSerializer, 
)
from apps.users.authentication import revoke_access_token

class LoginView(APIView):
    """POST /api/v1/auth/login/ — Public JWT login for all 4 roles."""

    permission_classes = (AllowAny,)
    authentication_classes = ()
    response_message = "Logged in successfully."
    serializer_class = LoginSerializer

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class TokenRefreshView(APIView):
    """POST /api/v1/auth/token/refresh/ — Refresh stateless JWT access token."""

    permission_classes = (AllowAny,)
    authentication_classes = ()
    response_message = "Access token refreshed successfully."
    serializer_class = TokenRefreshSerializer
    def post(self, request):
        serializer = TokenRefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)

class LogoutView(APIView):
    """POST /api/v1/auth/logout/ — Blacklist refresh token AND revoke access token immediately."""
 
    permission_classes = (IsAuthenticated,)
    response_message = "Logged out successfully."
    serializer_class = LogoutSerializer
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        revoke_access_token(request.auth)
        return Response(None, status=status.HTTP_200_OK)

class MeView(APIView):
    """GET & PATCH /api/v1/auth/me/ — Authenticated account settings."""
 
    permission_classes = (IsAuthenticated,)
    def get(self, request):
        self.response_message = "Account profile retrieved successfully."
        serializer = MeSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)
 
    def patch(self, request):
        self.response_message = "Account profile updated successfully."
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)