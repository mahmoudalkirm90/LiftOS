from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.contrib.auth import get_user_model
from django.db import transaction
from apps.users.audit import UserAuditAction
from apps.users.authentication import revoke_access_token
from apps.users.api.serializers import (
    LoginSerializer,
    LogoutSerializer,
    TokenRefreshSerializer,
    MeSerializer, 
    ChangePasswordSerializer
)
from apps.users.throttles import (
    ChangePasswordRateThrottle,
    LoginRateThrottle,
    LogoutRateThrottle,
    ProfileUpdateRateThrottle,
    TokenRefreshRateThrottle,
)
from apps.users.api.docs import (
    me_get_docs, 
    me_patch_docs, 
    login_docs, 
    logout_docs, 
    change_password_docs, 
    token_refresh_docs,

)

from core.audit import record_audit_event, snapshot_fields

User = get_user_model()
class LoginView(APIView):
    """POST /api/v1/auth/login/ — Public JWT login for all 4 roles."""

    permission_classes = (AllowAny,)
    authentication_classes = ()
    response_message = "Logged in successfully."
    throttle_classes = (LoginRateThrottle,)
    
    @login_docs
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        with transaction.atomic():

            # is valid generate tokens, so shold be included in the entire transaction.
            #  TODO separate Logic of generating auth tokens out of valudate method. 

            serializer.is_valid(raise_exception=True)
            # Audit action login
            user_id = serializer.validated_data["user"]["id"]
            actor = User.objects.get(pk=user_id)
            record_audit_event(
                request=request,
                actor=actor,
                action=UserAuditAction.LOGIN,
                target_model="User",
                target_id=actor.id,
            )
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class TokenRefreshView(APIView):
    """POST /api/v1/auth/token/refresh/ — Refresh stateless JWT access token."""

    permission_classes = (AllowAny,)
    authentication_classes = ()
    response_message = "Access token refreshed successfully."
    throttle_classes = (TokenRefreshRateThrottle,)

    @token_refresh_docs
    def post(self, request):
        serializer = TokenRefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """POST /api/v1/auth/logout/ — Blacklist refresh token AND revoke access token immediately."""

    permission_classes = (IsAuthenticated,)
    response_message = "Logged out successfully."
    throttle_classes = (LogoutRateThrottle,)

    @logout_docs
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            serializer.save()
            record_audit_event(
                request=request,
                actor=request.user,
                action=UserAuditAction.LOGOUT,
                target_model="User",
                target_id=request.user.id,
            )
            revoke_access_token(request.auth)
        return Response(None, status=status.HTTP_200_OK)

class MeView(APIView):
    """GET & PATCH /api/v1/auth/me/ — Authenticated account settings."""

    permission_classes = (IsAuthenticated,)

    @me_get_docs
    def get(self, request):
        self.response_message = "Account profile retrieved successfully."
        serializer = MeSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @me_patch_docs
    def patch(self, request):
        self.response_message = "Account profile updated successfully."
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        tracked = ("full_name", "email", "phone")
        old_values = snapshot_fields(request.user, tracked)
                
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            serializer.save()

            record_audit_event(
                request=request,
                actor=request.user,
                action=UserAuditAction.PROFILE_UPDATED,
                target_model="User",
                target_id=request.user.id,
                old_values=old_values,
                new_values=snapshot_fields(request.user, tracked),
            )
        
        return Response(serializer.data, status=status.HTTP_200_OK)

    """
    PATCH => Update Profile rate limiting.
    Get => default authenticated user rate limitng. 
    """
    def get_throttles(self):
        if self.request.method == "PATCH":
            return [ProfileUpdateRateThrottle()]
        return super().get_throttles()

class ChangePasswordView(APIView):
    """POST /api/v1/auth/change-password/ — Change password with verification."""
 
    permission_classes = (IsAuthenticated,)
    response_message = "Password changed successfully. Please sign in again on other devices."
    throttle_classes = (ChangePasswordRateThrottle,)

    @change_password_docs
    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        with transaction.atomic(): 
            serializer.save()
            record_audit_event(
                request=request,
                actor=request.user,
                action=UserAuditAction.PASSWORD_CHANGED,
                target_model="User",
                target_id=request.user.id,
            )
        return Response(None, status=status.HTTP_200_OK)
 