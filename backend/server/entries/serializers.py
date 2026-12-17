from rest_framework import serializers

from .models import HISTORY_READ_ONLY, Entry, EntryLog, Team


class TeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = ["id", "name", "captain"]


class EntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Entry
        fields = ["id", "event", "applicant", "team", "status", "created_at"]
        read_only_fields = ["status", "created_at"]

    def to_internal_value(self, data):
        if isinstance(data, dict) and "status" in data:
            raise serializers.ValidationError({"status": "Статус меняется отдельным действием."})
        return super().to_internal_value(data)


class EntryLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EntryLog
        fields = [
            "id",
            "entry",
            "actor",
            "old_status",
            "new_status",
            "reason",
            "changed_at",
        ]
        read_only_fields = fields

    def validate(self, attrs):
        raise serializers.ValidationError(HISTORY_READ_ONLY)
