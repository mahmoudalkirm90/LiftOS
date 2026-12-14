from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.users.audit import UserAuditAction
from apps.users.models import User, UserRole
from core.audit import AuditLog, sanitize_audit_payload, snapshot_fields
from core.exceptions import BusinessRuleError


class AuthEndpointGroupTests(APITestCase):
    """End-to-end API tests for /api/v1/auth/* across all 4 JWT roles."""

    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            email="owner@liftos.gym",
            phone="+201000000001",
            password="OwnerStrongPassword123!",
            full_name="Anas Al-Zehrawi",
            role=UserRole.OWNER,
        )
        self.trainee = User.objects.create_user(
            email="trainee@liftos.gym",
            phone="+201000000004",
            password="TraineeStrongPassword123!",
            full_name="Mahmoud Al-Kirm",
            role=UserRole.TRAINEE,
        )
        self.login_url = reverse("auth-login")
        self.refresh_url = reverse("auth-token-refresh")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")
        self.change_password_url = reverse("auth-change-password")

    def test_login_by_email_and_phone_returns_liftos_envelope(self):
        # Login by email (OWNER)
        res_email = self.client.post(
            self.login_url,
            {"identifier": "owner@liftos.gym", "password": "OwnerStrongPassword123!"},
            format="json",
        )
        self.assertEqual(res_email.status_code, status.HTTP_200_OK)
        email_body = res_email.json()
        self.assertTrue(email_body["success"])
        self.assertIn("access", email_body["data"])
        self.assertEqual(email_body["data"]["user"]["role"], UserRole.OWNER)

        # Login by phone (TRAINEE)
        res_phone = self.client.post(
            self.login_url,
            {"identifier": "+201000000004", "password": "TraineeStrongPassword123!"},
            format="json",
        )
        self.assertEqual(res_phone.status_code, status.HTTP_200_OK)
        self.assertEqual(res_phone.json()["data"]["user"]["role"], UserRole.TRAINEE)

    def test_deactivated_user_cannot_login_and_soft_delete_enforced(self):
        self.trainee.delete()  # BR-01 soft deactivation
        self.trainee.refresh_from_db()
        self.assertFalse(self.trainee.is_active)

        res = self.client.post(
            self.login_url,
            {"identifier": "trainee@liftos.gym", "password": "TraineeStrongPassword123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res.json()["error"]["code"], "ACCOUNT_DEACTIVATED")

    def test_refresh_and_logout_blacklist_flow(self):
        login_res = self.client.post(
            self.login_url,
            {"identifier": "owner@liftos.gym", "password": "OwnerStrongPassword123!"},
            format="json",
        )
        login_data = login_res.json()["data"]
        access = login_data["access"]
        refresh = login_data["refresh"]

        # Refresh succeeds before logout
        refresh_res = self.client.post(self.refresh_url, {"refresh": refresh}, format="json")
        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_res.json()["data"])

        # Logout blacklists refresh token AND revokes active access token on commit
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        with self.captureOnCommitCallbacks(execute=True):
            logout_res = self.client.post(self.logout_url, {"refresh": refresh}, format="json")
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)

        # Reusing the revoked access token immediately fails with 401 ACCESS_TOKEN_REVOKED
        revoked_access_res = self.client.get(self.me_url)
        self.assertEqual(revoked_access_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(revoked_access_res.json()["error"]["code"], "ACCESS_TOKEN_REVOKED")

        # Reusing blacklisted refresh token fails with 401 INVALID_REFRESH_TOKEN
        reuse_res = self.client.post(self.refresh_url, {"refresh": refresh}, format="json")
        self.assertEqual(reuse_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(reuse_res.json()["error"]["code"], "INVALID_REFRESH_TOKEN")

    def test_me_update_enforces_uniqueness_and_immutable_role(self):
        login_res = self.client.post(
            self.login_url,
            {"identifier": "trainee@liftos.gym", "password": "TraineeStrongPassword123!"},
            format="json",
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_res.json()['data']['access']}")

        # Duplicate email rejected (BR-01) with DUPLICATE_EMAIL code
        dup_res = self.client.patch(
            self.me_url,
            {"email": "owner@liftos.gym"},
            format="json",
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(dup_res.json()["error"]["code"], "DUPLICATE_EMAIL")

        # Valid update succeeds, role cannot be escalated
        ok_res = self.client.patch(
            self.me_url,
            {"full_name": "Mahmoud Updated", "role": UserRole.OWNER},
            format="json",
        )
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        ok_data = ok_res.json()["data"]
        self.assertEqual(ok_data["full_name"], "Mahmoud Updated")
        self.assertEqual(ok_data["role"], UserRole.TRAINEE)

    def test_change_password_verifies_current_and_logs_audit(self):
        login_res = self.client.post(
            self.login_url,
            {"identifier": "owner@liftos.gym", "password": "OwnerStrongPassword123!"},
            format="json",
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_res.json()['data']['access']}")

        wrong_res = self.client.post(
            self.change_password_url,
            {"current_password": "WrongPassword!", "new_password": "NewStrongPassword456!"},
            format="json",
        )
        self.assertEqual(wrong_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(wrong_res.json()["error"]["code"], "INCORRECT_CURRENT_PASSWORD")

        ok_res = self.client.post(
            self.change_password_url,
            {
                "current_password": "OwnerStrongPassword123!",
                "new_password": "NewStrongPassword456!",
            },
            format="json",
        )
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        self.assertTrue(
            AuditLog.objects.filter(action=UserAuditAction.PASSWORD_CHANGED).exists()
        )

        # Old access token is immediately rejected via SESSION_INVALIDATED
        stale_access_res = self.client.get(self.me_url)
        self.assertEqual(stale_access_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(stale_access_res.json()["error"]["code"], "SESSION_INVALIDATED")

        # BR-13: AuditLog is strictly append-only and redacts sensitive fields
        with self.assertRaises(BusinessRuleError):
            AuditLog.objects.first().delete()

        snap = snapshot_fields(self.owner, ("email", "password", "token_version"))
        self.assertEqual(snap, {"email": "owner@liftos.gym"})
        self.assertEqual(
            sanitize_audit_payload({"password": "secret", "email": "owner@liftos.gym"}),
            {"password": "[REDACTED]", "email": "owner@liftos.gym"},
        )
