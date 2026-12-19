from django.test import TestCase

from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.plans.models import SubscriptionPlan
from apps.subscriptions.models import Subscription, SubscriptionStatus
from apps.trainees.models import TraineeProfile
from apps.training.audit import TrainingAuditAction
from apps.training.models import DayOfWeek, DietPlan, WorkoutPlan
from apps.users.models import User, UserRole
from core.audit import AuditLog


class TrainingFlowsEndpointTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            email="owner@liftos.gym",
            phone="+963900000001",
            password="StrongPassword123!",
            full_name="Owner User",
            role=UserRole.OWNER,
        )
        self.trainer = User.objects.create_user(
            email="trainer1@liftos.gym",
            phone="+963900000002",
            password="StrongPassword123!",
            full_name="Trainer One",
            role=UserRole.TRAINER,
        )
        self.other_trainer = User.objects.create_user(
            email="trainer2@liftos.gym",
            phone="+963900000003",
            password="StrongPassword123!",
            full_name="Trainer Two",
            role=UserRole.TRAINER,
        )
        self.trainee_user = User.objects.create_user(
            email="trainee1@liftos.gym",
            phone="+963900000004",
            password="StrongPassword123!",
            full_name="Trainee One",
            role=UserRole.TRAINEE,
        )
        self.other_trainee_user = User.objects.create_user(
            email="trainee2@liftos.gym",
            phone="+963900000005",
            password="StrongPassword123!",
            full_name="Trainee Two",
            role=UserRole.TRAINEE,
        )
        self.trainee = TraineeProfile.objects.create(
            user=self.trainee_user,
            trainer=self.trainer,
        )
        self.other_trainee = TraineeProfile.objects.create(
            user=self.other_trainee_user,
            trainer=self.other_trainer,
        )
        self.plan = SubscriptionPlan.objects.create(
            name="Monthly Gold",
            duration_days=30,
            price=Decimal("50.00"),
            is_active=True,
        )
        self.login_url = reverse("auth-login")

    def _auth(self, email: str):
        res = self.client.post(
            self.login_url,
            {"identifier": email, "password": "StrongPassword123!"},
            format="json",
        )
        token = res.json()["data"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def _activate_subscription(self, trainee: TraineeProfile):
        today = timezone.localdate()
        return Subscription.objects.create(
            trainee=trainee,
            plan=self.plan,
            created_by=self.owner,
            start_date=today,
            end_date=today + timedelta(days=29),
            price_at_purchase=Decimal("50.00"),
            status=SubscriptionStatus.ACTIVE,
        )

    def test_trainer_scope_and_measurements_update(self):
        self._auth("trainer1@liftos.gym")

        list_res = self.client.get(reverse("trainer-trainee-list"))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.json()["data"]), 1)
        self.assertEqual(list_res.json()["data"][0]["id"], self.trainee.id)

        patch_res = self.client.patch(
            reverse("trainer-trainee-measurements", kwargs={"id": self.trainee.id}),
            {"weight_kg": "80.50", "body_mass": "23.40", "daily_calories": 2500},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.json()["data"]["weight_kg"], "80.50")
        self.assertTrue(
            AuditLog.objects.filter(action=TrainingAuditAction.MEASUREMENTS_UPDATED).exists()
        )

        forbidden_res = self.client.patch(
            reverse("trainer-trainee-measurements", kwargs={"id": self.other_trainee.id}),
            {"weight_kg": "75.00"},
            format="json",
        )
        self.assertEqual(forbidden_res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(forbidden_res.json()["error"]["code"], "TRAINEE_NOT_ASSIGNED")

    def test_workout_and_diet_plan_auto_archive_and_update(self):
        self._auth("trainer1@liftos.gym")

        first_wp = self.client.post(
            reverse("workout-plan-list-create"),
            {
                "trainee_id": self.trainee.id,
                "title": "Push Pull Legs v1",
                "exercises": [
                    {
                        "day_of_week": DayOfWeek.SAT,
                        "exercise_name": "Bench Press",
                        "sets": 4,
                        "reps": 10,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(first_wp.status_code, status.HTTP_201_CREATED)
        first_wp_id = first_wp.json()["data"]["id"]

        second_wp = self.client.post(
            reverse("workout-plan-list-create"),
            {
                "trainee_id": self.trainee.id,
                "title": "Upper Lower v2",
                "exercises": [
                    {
                        "day_of_week": DayOfWeek.SUN,
                        "exercise_name": "Squat",
                        "sets": 5,
                        "reps": 5,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(second_wp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(WorkoutPlan.objects.get(pk=first_wp_id).is_active)
        self.assertTrue(WorkoutPlan.objects.get(pk=second_wp.json()["data"]["id"]).is_active)

        first_dp = self.client.post(
            reverse("diet-plan-list-create"),
            {
                "trainee_id": self.trainee.id,
                "title": "Bulking v1",
                "meals_details": {"breakfast": "Oats and eggs"},
            },
            format="json",
        )
        self.assertEqual(first_dp.status_code, status.HTTP_201_CREATED)

        second_dp = self.client.post(
            reverse("diet-plan-list-create"),
            {
                "trainee_id": self.trainee.id,
                "title": "Cutting v2",
                "meals_details": {"breakfast": "Greek yogurt"},
            },
            format="json",
        )
        self.assertEqual(second_dp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(DietPlan.objects.get(pk=first_dp.json()["data"]["id"]).is_active)

        patch_dp = self.client.patch(
            reverse("diet-plan-detail", kwargs={"id": second_dp.json()["data"]["id"]}),
            {"title": "Cutting v2 Updated"},
            format="json",
        )
        self.assertEqual(patch_dp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_dp.json()["data"]["title"], "Cutting v2 Updated")

    def test_trainee_portal_exercise_logs_and_progress_reports(self):
        self._auth("trainer1@liftos.gym")

        wp_res = self.client.post(
            reverse("workout-plan-list-create"),
            {
                "trainee_id": self.trainee.id,
                "title": "Strength Block",
                "exercises": [
                    {
                        "day_of_week": DayOfWeek.MON,
                        "exercise_name": "Deadlift",
                        "sets": 3,
                        "reps": 5,
                    },
                    {
                        "day_of_week": DayOfWeek.WED,
                        "exercise_name": "Pull Up",
                        "sets": 4,
                        "reps": 8,
                    },
                ],
            },
            format="json",
        )
        plan_id = wp_res.json()["data"]["id"]
        exercise_id = wp_res.json()["data"]["exercises"][0]["id"]

        self.client.post(
            reverse("diet-plan-list-create"),
            {
                "trainee_id": self.trainee.id,
                "title": "Maintenance Diet",
                "meals_details": {"lunch": "Chicken and rice"},
            },
            format="json",
        )

        report_res = self.client.post(
            reverse("progress-report-list-create"),
            {"trainee_id": self.trainee.id, "content": "Great form improvement this week."},
            format="json",
        )
        self.assertEqual(report_res.status_code, status.HTTP_201_CREATED)

        self._auth("trainee1@liftos.gym")

        no_sub_log = self.client.post(
            reverse("me-exercise-log-list-create"),
            {"workout_exercise_id": exercise_id, "set_number": 1, "weight_kg": "100.00"},
            format="json",
        )
        self.assertEqual(no_sub_log.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(no_sub_log.json()["error"]["code"], "NO_ACTIVE_SUBSCRIPTION")

        self._activate_subscription(self.trainee)

        profile_res = self.client.get(reverse("me-profile"))
        self.assertEqual(profile_res.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_res.json()["data"]["current_subscription_status"], "ACTIVE")

        me_wp_res = self.client.get(f"{reverse('me-workout-plan')}?day_of_week=MON")
        self.assertEqual(me_wp_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(me_wp_res.json()["data"]["exercises"]), 1)

        me_dp_res = self.client.get(reverse("me-diet-plan"))
        self.assertEqual(me_dp_res.status_code, status.HTTP_200_OK)

        ok_log = self.client.post(
            reverse("me-exercise-log-list-create"),
            {"workout_exercise_id": exercise_id, "set_number": 1, "weight_kg": "100.00"},
            format="json",
        )
        self.assertEqual(ok_log.status_code, status.HTTP_201_CREATED)

        me_logs = self.client.get(reverse("me-exercise-log-list-create"))
        self.assertEqual(me_logs.status_code, status.HTTP_200_OK)
        self.assertEqual(len(me_logs.json()["data"]), 1)

        me_reports = self.client.get(reverse("me-progress-report-list"))
        self.assertEqual(me_reports.status_code, status.HTTP_200_OK)
        self.assertEqual(len(me_reports.json()["data"]), 1)

        self._auth("trainer1@liftos.gym")

        trainer_logs = self.client.get(
            reverse("trainer-trainee-exercise-logs", kwargs={"id": self.trainee.id})
        )
        self.assertEqual(trainer_logs.status_code, status.HTTP_200_OK)
        self.assertEqual(len(trainer_logs.json()["data"]), 1)

        replace_logged_res = self.client.patch(
            reverse("workout-plan-detail", kwargs={"id": plan_id}),
            {
                "exercises": [
                    {
                        "day_of_week": DayOfWeek.FRI,
                        "exercise_name": "Row",
                        "sets": 3,
                        "reps": 12,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(replace_logged_res.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(replace_logged_res.json()["error"]["code"], "WORKOUT_EXERCISE_HAS_LOGS")

        