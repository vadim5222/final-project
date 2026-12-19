from rest_framework import serializers

from .models import ScheduleSlot, Section, Sport, TrainingGroup, Venue


class SportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sport
        fields = ["id", "name"]
        read_only_fields = fields


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = ["id", "name", "address"]
        read_only_fields = fields


class SectionSerializer(serializers.ModelSerializer):
    sport = SportSerializer(read_only=True)

    class Meta:
        model = Section
        fields = ["id", "sport", "name", "description", "is_published"]
        read_only_fields = fields


class SectionSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Section
        fields = ["id", "name"]
        read_only_fields = fields


class UserSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)


class TrainingGroupSerializer(serializers.ModelSerializer):
    section = SectionSummarySerializer(read_only=True)
    venue = VenueSerializer(read_only=True)
    coach = UserSummarySerializer(read_only=True)
    spots_available = serializers.IntegerField(read_only=True)

    class Meta:
        model = TrainingGroup
        fields = [
            "id", "section", "venue", "coach", "name", "level", "capacity", "spots_available",
            "starts_on", "ends_on", "enrollment_deadline", "is_open",
        ]
        read_only_fields = fields


class ScheduleSlotSerializer(serializers.ModelSerializer):
    starts_at = serializers.TimeField(format="%H:%M", read_only=True)
    ends_at = serializers.TimeField(format="%H:%M", read_only=True)

    class Meta:
        model = ScheduleSlot
        fields = ["id", "weekday", "starts_at", "ends_at"]
        read_only_fields = fields
