from django.contrib.auth.base_user import BaseUserManager
from django.db.models import Q


class UserManager(BaseUserManager):
    """API-only manager for LiftOS users across all 4 RBAC roles."""

    def normalize_phone(self, phone: str) -> str:
        return "".join(ch for ch in phone.strip() if ch.isdigit() or ch == "+")

    def create_user(
        self,
        email: str,
        phone: str,
        password: str,
        full_name: str,
        role: str,
        **extra_fields,
    ):
        if not email:
            raise ValueError("Email address is required.")
        if not phone:
            raise ValueError("Phone number is required.")
        if not password:
            raise ValueError("Password is required.")

        normalized_email = self.normalize_email(email).strip().lower()
        normalized_phone = self.normalize_phone(phone)

        user = self.model(
            email=normalized_email,
            phone=normalized_phone,
            full_name=full_name.strip(),
            role=role,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def get_by_identifier(self, identifier: str):
        """Resolve an account by email (case-insensitive) or normalized phone."""
        raw = identifier.strip()
        normalized_phone = self.normalize_phone(raw)
        return self.get(
            Q(email__iexact=raw) | Q(phone=normalized_phone)
        )
