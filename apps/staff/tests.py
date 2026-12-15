from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.staff.audit import StaffAuditAction
from apps.users.models import User, UserRole
from core.audit import AuditLog


class StaffManagementEndpointTests(APITestCase):
    """End-to-end API tests for documented /api/v1/staff/* endpoints (FR-OWN-01, BR-01)."""

    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            email="owner@liftos.gym",
            phone="+201000000001",
            password="OwnerStrongPassword123!",
            full_name="Anas Al-Zehrawi",
            role=UserRole.OWNER,
        )
        self.receptionist = User.objects.create_user(
            email="reception@liftos.gym",
            phone="+201000000002",
            password="StaffStrongPassword123!",
            full_name="Sara Mansour",
            role=UserRole.RECEPTIONIST,
        )
        self.trainee = User.objects.create_user(
            email="trainee@liftos.gym",
            phone="+201000000004",
            password="TraineeStrongPassword123!",
            full_name="Mahmoud Al-Kirm",
            role=UserRole.TRAINEE,
        )
        self.login_url = reverse("auth-login")
        self.list_create_url = reverse("staff-list-create")

    def _authenticate(self, email: str, password: str) -> dict:
        res = self.client.post(
            self.login_url,
            {"identifier": email, "password": password},
            format="json",
        )
        tokens = res.json()["data"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        return tokens

    def test_only_owner_can_access_staff_endpoints(self):
        anon_res = self.client.get(self.list_create_url)
        self.assertEqual(anon_res.status_code, status.HTTP_401_UNAUTHORIZED)

        self._authenticate("reception@liftos.gym", "StaffStrongPassword123!")
        rec_res = self.client.get(self.list_create_url)
        self.assertEqual(rec_res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(rec_res.json()["error"]["code"], "PERMISSION_DENIED")

        self._authenticate("trainee@liftos.gym", "TraineeStrongPassword123!")
        trainee_res = self.client.get(self.list_create_url)
        self.assertEqual(trainee_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_creates_staff_and_rejects_invalid_roles_or_duplicates(self):
        self._authenticate("owner@liftos.gym", "OwnerStrongPassword123!")

        bad_role_res = self.client.post(
            self.list_create_url,
            {
                "full_name": "Invalid Role",
                "email": "badrole@liftos.gym",
                "phone": "+201000000055",
                "password": "StrongStaffPassword123!",
                "role": UserRole.OWNER,
            },
            format="json",
        )
        self.assertEqual(bad_role_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(bad_role_res.json()["error"]["code"], "INVALID_STAFF_ROLE")

        create_res = self.client.post(
            self.list_create_url,
            {
                "full_name": "Tariq Hassan",
                "email": "trainer@liftos.gym",
                "phone": "+201000000003",
                "password": "StrongStaffPassword123!",
                "role": UserRole.TRAINER,
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        payload = create_res.json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["data"]["role"], UserRole.TRAINER)
        self.assertEqual(payload["data"]["email"], "trainer@liftos.gym")

        log = AuditLog.objects.get(action=StaffAuditAction.CREATED)
        self.assertNotIn("password", log.new_values or {})

        dup_res = self.client.post(
            self.list_create_url,
            {
                "full_name": "Duplicate Trainer",
                "email": "trainer@liftos.gym",
                "phone": "+201000000099",
                "password": "StrongStaffPassword123!",
                "role": UserRole.TRAINER,
            },
            format="json",
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(dup_res.json()["error"]["code"], "DUPLICATE_EMAIL")

    def test_list_excludes_owner_and_trainee_and_filters_by_role_and_is_active(self):
        self._authenticate("owner@liftos.gym", "OwnerStrongPassword123!")
        res = self.client.get(f"{self.list_create_url}?role=RECEPTIONIST&is_active=true")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.json()["data"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["email"], "reception@liftos.gym")

    def test_patch_deactivates_staff_revokes_tokens_and_prohibits_hard_delete(self):
        staff_tokens = self._authenticate("reception@liftos.gym", "StaffStrongPassword123!")

        self._authenticate("owner@liftos.gym", "OwnerStrongPassword123!")
        # Hard delete is prohibited (405 Method Not Allowed)
        delete_res = self.client.delete(
            reverse("staff-detail", kwargs={"id": self.receptionist.id})
        )
        self.assertEqual(delete_res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        # Owner account cannot be modified via /staff/{id}/
        owner_protected = self.client.patch(
            reverse("staff-detail", kwargs={"id": self.owner.id}),
            {"is_active": False},
            format="json",
        )
        self.assertEqual(owner_protected.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(owner_protected.json()["error"]["code"], "OWNER_ACCOUNT_PROTECTED")

        # Soft-deactivate via PATCH {is_active: false}
        detail_url = reverse("staff-detail", kwargs={"id": self.receptionist.id})
        deact_res = self.client.patch(
            detail_url,
            {"is_active": False},
            format="json",
        )
        self.assertEqual(deact_res.status_code, status.HTTP_200_OK)
        self.assertFalse(deact_res.json()["data"]["is_active"])
        self.assertTrue(AuditLog.objects.filter(action=StaffAuditAction.DEACTIVATED).exists())

        # Previously issued staff JWT is rejected immediately
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {staff_tokens['access']}")
        stale_me = self.client.get(reverse("auth-me"))
        self.assertEqual(stale_me.status_code, status.HTTP_401_UNAUTHORIZED)

        # Reactivate via PATCH {is_active: true}
        self._authenticate("owner@liftos.gym", "OwnerStrongPassword123!")
        react_res = self.client.patch(detail_url, {"is_active": True}, format="json")
        self.assertEqual(react_res.status_code, status.HTTP_200_OK)
        self.assertTrue(react_res.json()["data"]["is_active"])
        self.assertTrue(AuditLog.objects.filter(action=StaffAuditAction.REACTIVATED).exists())