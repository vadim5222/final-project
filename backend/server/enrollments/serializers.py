from rest_framework import serializers

from sections.models import TrainingGroup
from sections.serializers import UserSummarySerializer

from .models import Enrollment, EnrollmentLog


class GroupSummarySerializer(serializers.ModelSerializer):
    section_name = serializers.CharField(source="section.name", read_only=True)

    class Meta:
        model = TrainingGroup
        fields = ["id", "name", "section_name"]
        read_only_fields = fields


class EnrollmentSerializer(serializers.ModelSerializer):
    group = GroupSummarySerializer(read_only=True)
    participant = UserSummarySerializer(read_only=True)

    class Meta:
        model = Enrollment
        fields = ["id", "group", "participant", "status", "created_at"]
        read_only_fields = fields


class EnrollmentLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnrollmentLog
        fields = ["from_status", "to_status", "actor", "reason", "created_at"]
        read_only_fields = fields
