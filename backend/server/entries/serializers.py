from rest_framework import serializers

from .models import Entry, EntryLog, Team


class TeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = ["id", "name", "captain"]


class EntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Entry
        fields = ["id", "event", "applicant", "team", "status", "created_at"]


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
