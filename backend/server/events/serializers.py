from rest_framework import serializers

from accounts.serializers import UserSerializer
from server.api import ModelSerializer

from .models import Event, Sport, Venue


class SportSerializer(ModelSerializer):
    class Meta:
        model = Sport
        fields = ["id", "name"]


class VenueSerializer(ModelSerializer):
    class Meta:
        model = Venue
        fields = ["id", "name", "address"]


class EventSerializer(ModelSerializer):
    organizer = UserSerializer(read_only=True)
    organizer_id = serializers.IntegerField(read_only=True)
    sport = SportSerializer(read_only=True)
    venue = VenueSerializer(read_only=True)
    sport_id = serializers.PrimaryKeyRelatedField(
        source="sport", queryset=Sport.objects.all(), write_only=True,
        pk_field=serializers.IntegerField(min_value=1, max_value=2**63 - 1),
    )
    venue_id = serializers.PrimaryKeyRelatedField(
        source="venue", queryset=Venue.objects.all(), write_only=True,
        pk_field=serializers.IntegerField(min_value=1, max_value=2**63 - 1),
    )
    available = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id", "title", "organizer_id", "organizer", "sport", "sport_id",
            "venue", "venue_id", "format", "deadline", "starts_at", "capacity",
            "available", "status",
        ]
        read_only_fields = ["status"]
        extra_kwargs = {"capacity": {"min_value": 1}}

    def get_available(self, event):
        approved = getattr(event, "approved_total", None)
        if approved is None:
            approved = event.approved_count()
        return event.capacity - approved

    def validate(self, attrs):
        deadline = attrs.get("deadline", getattr(self.instance, "deadline", None))
        start = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        if deadline >= start:
            raise serializers.ValidationError({"deadline": ["Регистрация должна закончиться до старта."]})
        return attrs


class EventFilters(serializers.Serializer):
    sport = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    format = serializers.ChoiceField(choices=Event.Format.choices, required=False)
    ordering = serializers.ChoiceField(
        choices=["starts_at", "-starts_at", "title", "-title"], default="starts_at"
    )
    mine = serializers.BooleanField(default=False)
    upcoming = serializers.BooleanField(default=False)
