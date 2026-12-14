from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.users.models import User, UserRole


class Command(BaseCommand):
    help = "Bootstrap a Gym Owner (OWNER) account via CLI without Django Admin."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="Owner email address (unique).")
        parser.add_argument("--phone", required=True, help="Owner phone number (unique).")
        parser.add_argument("--full-name", required=True, help="Owner full name.")
        parser.add_argument(
            "--password",
            default=None,
            help="Owner password (omit to enter interactively).",
        )

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        phone = User.objects.normalize_phone(options["phone"])
        full_name = options["full_name"].strip()
        password = options["password"] or getpass("Owner password: ")

        if User.objects.filter(email__iexact=email).exists():
            raise CommandError(f"A user with email '{email}' already exists.")
        if User.objects.filter(phone=phone).exists():
            raise CommandError(f"A user with phone '{phone}' already exists.")

        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc

        owner = User.objects.create_user(
            email=email,
            phone=phone,
            password=password,
            full_name=full_name,
            role=UserRole.OWNER,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Created OWNER account #{owner.id}: {owner.email} ({owner.phone})"
            )
        )
