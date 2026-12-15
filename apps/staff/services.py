from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import QuerySet
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.staff.audit import StaffAuditAction
from apps.staff.exceptions import (
    InvalidStaffPhoneError,
    InvalidStaffRoleError,
    OwnerAccountProtectedError,
    StaffEmailAlreadyExistsError,
    StaffNotFoundError,
    StaffPhoneAlreadyExistsError,
    WeakStaffPasswordError,
)
from apps.users.models import User, UserRole
from core.audit import record_audit_event, snapshot_fields

# Strictly matches LiftOS ERD & API Doc Section 2 (FR-OWN-01, BR-01):
# Staff members (RECEPTIONIST & TRAINER) live directly in apps.users.User.
STAFF_ROLES = (UserRole.RECEPTIONIST, UserRole.TRAINER)
TRACKED_STAFF_FIELDS = ("full_name", "email", "phone", "role", "is_active")


class StaffService:
    """
    Isolated business-logic & transaction orchestration layer for /api/v1/staff/.
    Hard delete is strictly prohibited (BR-01); deactivation happens via PATCH {is_active: false}.
    """

    @staticmethod
    def _validate_staff_role(role: str) -> str:
        if role not in STAFF_ROLES:
            raise InvalidStaffRoleError()
        return role

    @staticmethod
    def _normalize_and_validate_email(email: str, *, exclude_pk: int | None = None) -> str:
        normalized = email.strip().lower()
        qs = User.objects.filter(email__iexact=normalized)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise StaffEmailAlreadyExistsError()
        return normalized

    @staticmethod
    def _normalize_and_validate_phone(phone: str, *, exclude_pk: int | None = None) -> str:
        normalized = User.objects.normalize_phone(phone)
        if len(normalized) < 8:
            raise InvalidStaffPhoneError()
        qs = User.objects.filter(phone=normalized)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise StaffPhoneAlreadyExistsError()
        return normalized

    @staticmethod
    def list_staff(
        *,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> QuerySet[User]:
        qs = User.objects.filter(role__in=STAFF_ROLES)

        if role:
            StaffService._validate_staff_role(role)
            qs = qs.filter(role=role)

        if is_active is not None:
            qs = qs.filter(is_active=is_active)

        return qs.order_by("-created_at")

    @staticmethod
    def get_staff_by_id(staff_id: int, *, for_update: bool = False) -> User:
        qs = User.objects.select_for_update() if for_update else User.objects.all()

        try:
            user = qs.get(pk=staff_id)
        except User.DoesNotExist:
            raise StaffNotFoundError()

        if user.role == UserRole.OWNER:
            raise OwnerAccountProtectedError()
        if user.role not in STAFF_ROLES:
            raise StaffNotFoundError()

        return user

    @staticmethod
    def create_staff(
        *,
        actor: User,
        request,
        full_name: str,
        email: str,
        phone: str,
        password: str,
        role: str,
    ) -> User:
        validated_role = StaffService._validate_staff_role(role)
        normalized_email = StaffService._normalize_and_validate_email(email)
        normalized_phone = StaffService._normalize_and_validate_phone(phone)

        try:
            validate_password(password)
        except DjangoValidationError as exc:
            raise WeakStaffPasswordError(details={"password": list(exc.messages)})

        with transaction.atomic():
            staff_user = User.objects.create_user(
                email=normalized_email,
                phone=normalized_phone,
                password=password,
                full_name=full_name.strip(),
                role=validated_role,
            )

            record_audit_event(
                request=request,
                actor=actor,
                action=StaffAuditAction.CREATED,
                target_model="User",
                target_id=staff_user.id,
                new_values=snapshot_fields(staff_user, TRACKED_STAFF_FIELDS),
            )

        return staff_user

    @staticmethod
    def update_staff(
        *,
        actor: User,
        request,
        staff_id: int,
        data: dict,
    ) -> User:
        """
        Partially updates staff details and/or soft-deactivates account (is_active: false).
        Deactivating immediately bumps token_version and blacklists all active refresh tokens.
        """
        with transaction.atomic():
            staff_user = StaffService.get_staff_by_id(staff_id, for_update=True)
            old_values = snapshot_fields(staff_user, TRACKED_STAFF_FIELDS)
            was_active = staff_user.is_active

            update_fields: list[str] = []

            if "role" in data:
                staff_user.role = StaffService._validate_staff_role(data["role"])
                update_fields.append("role")

            if "email" in data:
                staff_user.email = StaffService._normalize_and_validate_email(
                    data["email"], exclude_pk=staff_user.pk
                )
                update_fields.append("email")

            if "phone" in data:
                staff_user.phone = StaffService._normalize_and_validate_phone(
                    data["phone"], exclude_pk=staff_user.pk
                )
                update_fields.append("phone")

            if "full_name" in data:
                staff_user.full_name = data["full_name"].strip()
                update_fields.append("full_name")

            deactivated_now = False
            reactivated_now = False
            if "is_active" in data and data["is_active"] != was_active:
                staff_user.is_active = data["is_active"]
                update_fields.append("is_active")

                if was_active and not staff_user.is_active:
                    deactivated_now = True
                    staff_user.token_version += 1
                    update_fields.append("token_version")
                elif not was_active and staff_user.is_active:
                    reactivated_now = True

            if update_fields:
                staff_user.save(update_fields=update_fields)

            if deactivated_now:
                outstanding_tokens = list(OutstandingToken.objects.filter(user=staff_user))
                if outstanding_tokens:
                    BlacklistedToken.objects.bulk_create(
                        [BlacklistedToken(token=token) for token in outstanding_tokens],
                        ignore_conflicts=True,
                    )

            if deactivated_now:
                audit_action = StaffAuditAction.DEACTIVATED
            elif reactivated_now:
                audit_action = StaffAuditAction.REACTIVATED
            else:
                audit_action = StaffAuditAction.UPDATED

            record_audit_event(
                request=request,
                actor=actor,
                action=audit_action,
                target_model="User",
                target_id=staff_user.id,
                old_values=old_values,
                new_values=snapshot_fields(staff_user, TRACKED_STAFF_FIELDS),
            )

        return staff_user