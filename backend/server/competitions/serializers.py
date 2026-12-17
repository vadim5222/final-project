from rest_framework import serializers

from .models import Match, PersonalResult


class PersonalResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = PersonalResult
        fields = ["id", "entry", "place", "performance"]


class MatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Match
        fields = ["id", "home_entry", "away_entry", "home_score", "away_score"]
