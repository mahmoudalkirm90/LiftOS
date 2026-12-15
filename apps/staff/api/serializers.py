from rest_framework import serializers

from apps.users.models import User


class StaffReadSerializer(serializers.ModelSerializer):
    """Output serializer strictly matching the LiftOS ERD User table."""

    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "email",
            "phone",
            "role",
            "is_active",
            "created_at",
        )
        read_only_fields = fields


class StaffCreateSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/staff/ (delegates business rules to StaffService)."""

    full_name = serializers.CharField(max_length=150, required=True)
    email = serializers.EmailField(required=True)
    phone = serializers.CharField(max_length=20, required=True)
    password = serializers.CharField(write_only=True, required=True, trim_whitespace=False)
    role = serializers.CharField(required=True, help_text="Must be RECEPTIONIST or TRAINER.")


class StaffUpdateSerializer(serializers.Serializer):
    """Input serializer for PATCH /api/v1/staff/{id}/ (updates details or sets is_active)."""

    full_name = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField(required=False)
    phone = serializers.CharField(max_length=20, required=False)
    role = serializers.CharField(required=False, help_text="Must be RECEPTIONIST or TRAINER.")
    is_active = serializers.BooleanField(
        required=False,
        help_text="Set to false to soft-deactivate the staff account (BR-01; hard delete prohibited).",
    )


class StaffListQuerySerializer(serializers.Serializer):
    """Documented query filters for GET /api/v1/staff/ (role, is_active)."""

    role = serializers.CharField(required=False, help_text="Filter by RECEPTIONIST or TRAINER.")
    is_active = serializers.BooleanField(required=False, allow_null=True, default=None)