from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.users.models import User, UserRole


DEV_ACCOUNTS = [
    ("owner@liftos.gym", "+963900000001", "Khaled", UserRole.OWNER, True),
    ("reception@liftos.gym", "+963900000002", "Sara", UserRole.RECEPTIONIST, True),
    ("trainer@liftos.gym", "+963900000003", "Mahmoud", UserRole.TRAINER, True),
    ("trainee@liftos.gym", "+963900000004", "Anas", UserRole.TRAINEE, True),
    ("inactive@liftos.gym", "+963900000005", "Hayan", UserRole.TRAINEE, False),
]


class Command(BaseCommand):
    help = "Idempotently seed 4-role test accounts (plus 1 deactivated user) for API testing."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default="Password123!",
            help="Shared dev password for seeded users (default: Password123!).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Allow seeding even when DEBUG=False.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Refusing to seed dev users when DEBUG=False. Pass --force to override."
            )

        password = options["password"]
        created_count = 0

        for email, phone, full_name, role, is_active in DEV_ACCOUNTS:
            if User.objects.filter(email__iexact=email).exists():
                self.stdout.write(f"Skipped existing: {email} ({role})")
                continue

            User.objects.create_user(
                email=email,
                phone=phone,
                password=password,
                full_name=full_name,
                role=role,
                is_active=is_active,
            )
            created_count += 1
            state = "active" if is_active else "deactivated"
            self.stdout.write(
                self.style.SUCCESS(f"Created {role} [{state}]: {email} / {phone}")
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Created {created_count} dev user(s). Password: {password}"
            )
        )
