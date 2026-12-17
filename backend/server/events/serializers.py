from rest_framework import serializers

from .models import Event, Sport, Venue


class SportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sport
        fields = ["id", "name"]


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = ["id", "name", "address"]


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "organizer",
            "sport",
            "venue",
            "format",
            "deadline",
            "starts_at",
            "capacity",
            "status",
        ]
