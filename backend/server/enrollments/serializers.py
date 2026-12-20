from rest_framework import serializers

from sections.models import TrainingGroup
from sections.serializers import UserSummarySerializer
from server.api import StrictInput

from .models import Enrollment, EnrollmentLog, FamilyMember


class FamilyMemberSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        model = FamilyMember
        fields = ["id", "name"]
        read_only_fields = ["id"]


class ApplySerializer(StrictInput, serializers.Serializer):
    family_member = serializers.IntegerField(min_value=1, required=False)


class GroupSummarySerializer(serializers.ModelSerializer):
    section_name = serializers.CharField(source="section.name", read_only=True)

    class Meta:
        model = TrainingGroup
        fields = ["id", "name", "section_name", "starts_on"]
        read_only_fields = fields


class EnrollmentSerializer(serializers.ModelSerializer):
    group = GroupSummarySerializer(read_only=True)
    participant = UserSummarySerializer(read_only=True)
    family_member = FamilyMemberSerializer(read_only=True)

    class Meta:
        model = Enrollment
        fields = ["id", "group", "participant", "family_member", "status", "created_at"]
        read_only_fields = fields


class EnrollmentLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnrollmentLog
        fields = ["from_status", "to_status", "actor", "reason", "created_at"]
        read_only_fields = fields


class EnrollmentDecisionSerializer(StrictInput, serializers.Serializer):
    action = serializers.ChoiceField(choices=["approve", "reject"])
    reason = serializers.CharField(required=False, allow_blank=True, max_length=1000)

    def validate(self, attrs):
        reason = attrs.get("reason", "")
        if attrs["action"] == "reject" and not reason:
            raise serializers.ValidationError({"reason": "Укажите причину отказа."})
        if attrs["action"] == "approve" and reason:
            raise serializers.ValidationError({"reason": "Причина указывается при отклонении заявки."})
        return attrs


class CoachQueueQuerySerializer(serializers.Serializer):
    group = serializers.IntegerField(min_value=1, required=False)
    status = serializers.ChoiceField(choices=Enrollment.Status.choices, required=False)
