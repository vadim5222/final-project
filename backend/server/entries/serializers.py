from django.utils import timezone
from rest_framework import serializers

from accounts.serializers import UserSerializer
from server.api import InputSerializer, ModelSerializer

from .models import HISTORY_READ_ONLY, Entry, EntryLog, Team


class TeamSerializer(ModelSerializer):
    captain = UserSerializer(read_only=True)
    captain_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Team
        fields = ["id", "name", "captain_id", "captain"]


class EntrySerializer(ModelSerializer):
    event = serializers.CharField(source="event.title", read_only=True)
    event_id = serializers.IntegerField(read_only=True)
    applicant = serializers.CharField(source="applicant.username", read_only=True)
    applicant_id = serializers.IntegerField(read_only=True)
    team = serializers.CharField(source="team.name", read_only=True, allow_null=True)
    team_id = serializers.IntegerField(read_only=True, allow_null=True)
    status = serializers.SerializerMethodField()
    checked_in_at = serializers.DateTimeField(source="attendance.checked_in_at", allow_null=True, read_only=True)
    event_status = serializers.CharField(source="event.status", read_only=True)

    class Meta:
        model = Entry
        fields = [
            "id", "event_id", "event", "applicant_id", "applicant", "team_id",
            "team", "status", "created_at", "checked_in_at", "event_status",
        ]
        read_only_fields = fields

    def get_status(self, entry):
        if entry.status == Entry.Status.PENDING and entry.event.starts_at <= timezone.now():
            return "expired"
        return entry.status


class EntryFilters(serializers.Serializer):
    status = serializers.ChoiceField(choices=[*Entry.Status.values, "expired"], required=False)


class SubmissionSerializer(InputSerializer):
    team_id = serializers.IntegerField(
        min_value=1, max_value=2**63 - 1, allow_null=True, required=False
    )


class RejectionSerializer(InputSerializer):
    reason = serializers.CharField(allow_blank=False)


class EntryLogSerializer(serializers.ModelSerializer):
    actor = UserSerializer(read_only=True)

    class Meta:
        model = EntryLog
        fields = ["id", "entry", "actor", "old_status", "new_status", "reason", "changed_at"]
        read_only_fields = fields

    def validate(self, attrs):
        raise serializers.ValidationError(HISTORY_READ_ONLY)
