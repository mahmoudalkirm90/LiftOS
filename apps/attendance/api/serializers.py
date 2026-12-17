from rest_framework import serializers

from apps.attendance.models import Attendance


class AttendanceReadSerializer(serializers.ModelSerializer):

    trainee_id = serializers.IntegerField(read_only=True)
    trainee_name = serializers.CharField(source="trainee.user.full_name", read_only=True)
    recorded_by_id = serializers.IntegerField(read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.full_name", read_only=True)

    class Meta:
        model = Attendance
        fields = (
            "id",
            "trainee_id",
            "trainee_name",
            "recorded_by_id",
            "recorded_by_name",
            "check_in_date",
            "check_in_time",
        )
        read_only_fields = fields


class AttendanceCheckInSerializer(serializers.Serializer):
    trainee_id = serializers.IntegerField(min_value=1, required=True)


class AttendanceListQuerySerializer(serializers.Serializer):

    trainee_id = serializers.IntegerField(min_value=1, required=False)
    date = serializers.DateField(
        required=False,
        help_text="Filter check-ins by calendar date (YYYY-MM-DD).",
    )
