from rest_framework import serializers

from server.api import InputSerializer, ModelSerializer

from .models import Match, PersonalResult


class PerformanceInput(InputSerializer):
    place = serializers.IntegerField(min_value=1, max_value=2147483647)
    performance = serializers.CharField(max_length=100)


class ScoreInput(InputSerializer):
    home_score = serializers.IntegerField(min_value=0, max_value=2147483647)
    away_score = serializers.IntegerField(min_value=0, max_value=2147483647)


class MatchInput(ScoreInput):
    home_entry_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    away_entry_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class PersonalResultSerializer(ModelSerializer):
    entry_id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(source="entry.applicant.username", read_only=True)

    class Meta:
        model = PersonalResult
        fields = ["id", "entry_id", "name", "place", "performance"]
        read_only_fields = fields


class MatchSerializer(ModelSerializer):
    home_entry_id = serializers.IntegerField(read_only=True)
    away_entry_id = serializers.IntegerField(read_only=True)
    home = serializers.CharField(source="home_entry.team.name", read_only=True)
    away = serializers.CharField(source="away_entry.team.name", read_only=True)

    class Meta:
        model = Match
        fields = ["id", "home_entry_id", "away_entry_id", "home", "away", "home_score", "away_score"]
        read_only_fields = fields
