from rest_framework.permissions import BasePermission

from apps.users.models import UserRole


class HasRole(BasePermission):
    """Reusable API-only RBAC permission checking request.user.role."""

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            # Layer 1 
            user

            # Layer 2: only Authenticated users
            and user.is_authenticated

            # Layer 3: only Acitve users
            and user.is_active

            # Layer 4: only Has one of allowed roles
            and user.role in self.allowed_roles
        )


class IsOwner(HasRole):
    allowed_roles = (UserRole.OWNER,)


class IsReceptionistOrOwner(HasRole):
    allowed_roles = (UserRole.OWNER, UserRole.RECEPTIONIST)


class IsTrainer(HasRole):
    allowed_roles = (UserRole.TRAINER,)


class IsTrainee(HasRole):
    allowed_roles = (UserRole.TRAINEE,)
