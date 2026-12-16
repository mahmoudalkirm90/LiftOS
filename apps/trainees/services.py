from decimal import Decimal

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from apps.trainees.audit import TraineeAuditAction
from apps.trainees.exceptions import (
    InactiveTrainerError,
    InvalidMeasurementError,
    InvalidSubscriptionStatusError,
    InvalidTraineePhoneError,
    InvalidTrainerError,
    TraineeEmailAlreadyExistsError,
    TraineeNotFoundError,
    TraineePhoneAlreadyExistsError,
    WeakTraineePasswordError,
)
from apps.trainees.models import TraineeProfile
from apps.users.models import User, UserRole
from core.audit import record_audit_event

VALID_SUBSCRIPTION_STATUSES = ("PENDING", "ACTIVE", "EXPIRED", "NONE")


class TraineeService:
    """
    Isolated business-logic & transaction orchestration layer for /api/v1/trainees/.
    """

    @staticmethod
    def _snapshot_trainee(profile: TraineeProfile) -> dict:
        """Build a JSON-serializable audit snapshot (Decimal -> str, no sensitive fields)."""
        return {
            "trainee_profile_id": profile.id,
            "user_id": profile.user_id,
            "full_name": profile.user.full_name,
            "email": profile.user.email,
            "phone": profile.user.phone,
            "is_active": profile.user.is_active,
            "trainer_id": profile.trainer_id,
            "weight_kg": str(profile.weight_kg) if profile.weight_kg is not None else None,
            "body_mass": str(profile.body_mass) if profile.body_mass is not None else None,
            "daily_calories": profile.daily_calories,
        }

    @staticmethod
    def _normalize_and_validate_email(email: str, *, exclude_pk: int | None = None) -> str:
        normalized = email.strip().lower()
        qs = User.objects.filter(email__iexact=normalized)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise TraineeEmailAlreadyExistsError()
        return normalized

    @staticmethod
    def _normalize_and_validate_phone(phone: str, *, exclude_pk: int | None = None) -> str:
        normalized = User.objects.normalize_phone(phone)
        if len(normalized) < 8:
            raise InvalidTraineePhoneError()
        qs = User.objects.filter(phone=normalized)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise TraineePhoneAlreadyExistsError()
        return normalized

    @staticmethod
    def _validate_measurements(
        *,
        weight_kg: Decimal | None = None,
        body_mass: Decimal | None = None,
        daily_calories: int | None = None,
    ) -> None:
        errors: dict[str, list[str]] = {}
        if weight_kg is not None and weight_kg <= 0:
            errors["weight_kg"] = ["Weight must be greater than zero."]
        if body_mass is not None and body_mass <= 0:
            errors["body_mass"] = ["Body mass must be greater than zero."]
        if daily_calories is not None and daily_calories <= 0:
            errors["daily_calories"] = ["Daily calories must be greater than zero."]
        if errors:
            raise InvalidMeasurementError(details=errors)

    @staticmethod
    def _resolve_active_trainer(trainer_id: int, *, for_update: bool = True) -> User:
        """
        Lock and validate the target trainer row to prevent TOCTOU race conditions
        where an Owner deactivates a trainer concurrently with assignment (BR-05).
        """
        qs = User.objects.select_for_update() if for_update else User.objects.all()
        try:
            trainer = qs.get(pk=trainer_id)
        except User.DoesNotExist:
            raise InvalidTrainerError()

        if trainer.role != UserRole.TRAINER:
            raise InvalidTrainerError()
        if not trainer.is_active:
            raise InactiveTrainerError()
        return trainer

    @staticmethod
    def _validate_subscription_status(subscription_status: str) -> str:
        normalized = subscription_status.strip().upper()
        if normalized not in VALID_SUBSCRIPTION_STATUSES:
            raise InvalidSubscriptionStatusError()
        return normalized

    @staticmethod
    def list_trainees(
        *,
        search: str | None = None,
        subscription_status: str | None = None,
    ) -> QuerySet[TraineeProfile]:
        """
        Return paginated-ready TraineeProfile queryset with zero N+1 queries.
        """
        qs = TraineeProfile.objects.select_related("user", "trainer").filter(
            user__role=UserRole.TRAINEE
        )

        if search:
            term = search.strip()
            if term:
                normalized_phone = User.objects.normalize_phone(term)
                query = (
                    Q(user__full_name__icontains=term)
                    | Q(user__email__icontains=term)
                    | Q(user__phone__icontains=term)
                )
                if normalized_phone:
                    query |= Q(user__phone__icontains=normalized_phone)
                qs = qs.filter(query)

        if subscription_status:
            normalized_status = TraineeService._validate_subscription_status(
                subscription_status
            )
            # TODO(subscriptions): Wire subscription_status filtering once apps.subscriptions
            # is implemented (annotate latest Subscription.status via Subquery to avoid N+1
            # and filter on PENDING / ACTIVE / EXPIRED / NONE using normalized_status).
            _ = normalized_status

        return qs.order_by("-user__created_at", "-id")

    @staticmethod
    def get_trainee_by_id(
        trainee_id: int,
        *,
        for_update: bool = False,
    ) -> TraineeProfile:
        """
        Retrieve TraineeProfile by primary key (TraineeProfile.id).
        When locking in PostgreSQL, restrict FOR UPDATE to non-nullable tables
        ('self', 'user') because 'trainer' is a nullable LEFT OUTER JOIN.
        """
        qs = TraineeProfile.objects.select_related("user", "trainer")
        if for_update:
            qs = qs.select_for_update(of=("self", "user"))

        try:
            profile = qs.get(pk=trainee_id, user__role=UserRole.TRAINEE)
        except TraineeProfile.DoesNotExist:
            raise TraineeNotFoundError()

        return profile

    @staticmethod
    def create_trainee(
        *,
        actor: User,
        request,
        full_name: str,
        email: str,
        phone: str,
        password: str,
        trainer_id: int | None = None,
        weight_kg: Decimal | None = None,
        body_mass: Decimal | None = None,
        daily_calories: int | None = None,
    ) -> TraineeProfile:
        """
        Atomically register a new TRAINEE User + TraineeProfile (with optional measurements
        and optional active trainer assignment) and log trainee.created.
        """
        TraineeService._validate_measurements(
            weight_kg=weight_kg,
            body_mass=body_mass,
            daily_calories=daily_calories,
        )

        try:
            validate_password(password)
        except DjangoValidationError as exc:
            raise WeakTraineePasswordError(details={"password": list(exc.messages)})

        with transaction.atomic():
            normalized_email = TraineeService._normalize_and_validate_email(email)
            normalized_phone = TraineeService._normalize_and_validate_phone(phone)

            trainer = None
            if trainer_id is not None:
                trainer = TraineeService._resolve_active_trainer(
                    trainer_id, for_update=True
                )

            try:
                with transaction.atomic():
                    trainee_user = User.objects.create_user(
                        email=normalized_email,
                        phone=normalized_phone,
                        password=password,
                        full_name=full_name.strip(),
                        role=UserRole.TRAINEE,
                    )
            except IntegrityError:
                # Race-safe fallback if a concurrent request inserted the same email/phone
                if User.objects.filter(email__iexact=normalized_email).exists():
                    raise TraineeEmailAlreadyExistsError()
                if User.objects.filter(phone=normalized_phone).exists():
                    raise TraineePhoneAlreadyExistsError()
                raise

            profile = TraineeProfile.objects.create(
                user=trainee_user,
                trainer=trainer,
                weight_kg=weight_kg,
                body_mass=body_mass,
                daily_calories=daily_calories,
            )

            record_audit_event(
                request=request,
                actor=actor,
                action=TraineeAuditAction.CREATED,
                target_model="TraineeProfile",
                target_id=profile.id,
                new_values=TraineeService._snapshot_trainee(profile),
            )

        return profile

    @staticmethod
    def update_trainee(
        *,
        actor: User,
        request,
        trainee_id: int,
        data: dict,
    ) -> TraineeProfile:
        """
        Partially update trainee basic info, assign/unassign an active trainer (BR-05),
        or soft-deactivate/reactivate the account (BR-01).

        Physical measurements are intentionally excluded from this Receptionist/Owner endpoint
        and remain managed by the Trainer Portal (PATCH /trainer/trainees/{id}/measurements/).
        """
        with transaction.atomic():
            profile = TraineeService.get_trainee_by_id(trainee_id, for_update=True)
            user = profile.user
            old_values = TraineeService._snapshot_trainee(profile)
            was_active = user.is_active
            old_trainer_id = profile.trainer_id

            user_update_fields: list[str] = []
            profile_update_fields: list[str] = []

            if "full_name" in data:
                user.full_name = data["full_name"].strip()
                user_update_fields.append("full_name")

            if "email" in data:
                user.email = TraineeService._normalize_and_validate_email(
                    data["email"], exclude_pk=user.pk
                )
                user_update_fields.append("email")

            if "phone" in data:
                user.phone = TraineeService._normalize_and_validate_phone(
                    data["phone"], exclude_pk=user.pk
                )
                user_update_fields.append("phone")

            deactivated_now = False
            reactivated_now = False
            if "is_active" in data and data["is_active"] != was_active:
                user.is_active = data["is_active"]
                user_update_fields.append("is_active")

                if was_active and not user.is_active:
                    deactivated_now = True
                    user.token_version += 1
                    user_update_fields.append("token_version")
                elif not was_active and user.is_active:
                    reactivated_now = True

            trainer_assigned_now = False
            trainer_unassigned_now = False
            if "trainer_id" in data:
                new_trainer_id = data["trainer_id"]
                if new_trainer_id is None:
                    if old_trainer_id is not None:
                        profile.trainer = None
                        profile_update_fields.append("trainer")
                        trainer_unassigned_now = True
                else:
                    trainer = TraineeService._resolve_active_trainer(
                        new_trainer_id, for_update=True
                    )
                    if trainer.id != old_trainer_id:
                        profile.trainer = trainer
                        profile_update_fields.append("trainer")
                        trainer_assigned_now = True

            if user_update_fields:
                user_update_fields.append("updated_at")
                try:
                    with transaction.atomic():
                        user.save(update_fields=user_update_fields)
                except IntegrityError:
                    if "email" in data and User.objects.filter(
                        email__iexact=user.email
                    ).exclude(pk=user.pk).exists():
                        raise TraineeEmailAlreadyExistsError()
                    if "phone" in data and User.objects.filter(
                        phone=user.phone
                    ).exclude(pk=user.pk).exists():
                        raise TraineePhoneAlreadyExistsError()
                    raise

            if profile_update_fields or user_update_fields:
                profile_update_fields.append("updated_at")
                profile.save(update_fields=profile_update_fields)

            if deactivated_now:
                outstanding_tokens = list(OutstandingToken.objects.filter(user=user))
                if outstanding_tokens:
                    BlacklistedToken.objects.bulk_create(
                        [BlacklistedToken(token=token) for token in outstanding_tokens],
                        ignore_conflicts=True,
                    )

            if deactivated_now:
                audit_action = TraineeAuditAction.DEACTIVATED
            elif reactivated_now:
                audit_action = TraineeAuditAction.REACTIVATED
            elif trainer_assigned_now:
                audit_action = TraineeAuditAction.TRAINER_ASSIGNED
            elif trainer_unassigned_now:
                audit_action = TraineeAuditAction.TRAINER_UNASSIGNED
            else:
                audit_action = TraineeAuditAction.UPDATED

            record_audit_event(
                request=request,
                actor=actor,
                action=audit_action,
                target_model="TraineeProfile",
                target_id=profile.id,
                old_values=old_values,
                new_values=TraineeService._snapshot_trainee(profile),
            )

        return profile
