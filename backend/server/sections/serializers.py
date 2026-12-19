from rest_framework import serializers

from server.api import StrictInput

from .models import ScheduleSlot, Section, Sport, TrainingGroup, Venue


class SportSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        model = Sport
        fields = ["id", "name"]
        read_only_fields = ["id"]


class VenueSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = ["id", "name", "address"]
        read_only_fields = ["id"]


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


class SectionWriteSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        model = Section
        fields = ["sport", "name", "description", "is_published"]

    def to_representation(self, instance):
        return SectionSerializer(instance, context=self.context).data


class TrainingGroupWriteSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        model = TrainingGroup
        fields = [
            "section", "venue", "coach", "name", "level", "capacity",
            "starts_on", "ends_on", "enrollment_deadline", "is_open",
        ]

    def to_representation(self, instance):
        return TrainingGroupSerializer(instance, context=self.context).data


class ScheduleSlotInputSerializer(StrictInput, serializers.Serializer):
    weekday = serializers.ChoiceField(choices=ScheduleSlot.Weekday.choices)
    starts_at = serializers.TimeField(input_formats=["%H:%M"])
    ends_at = serializers.TimeField(input_formats=["%H:%M"])

    def validate(self, attrs):
        if attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError({"ends_at": "Окончание тренировки должно быть позже начала."})
        return attrs


class ScheduleSerializer(StrictInput, serializers.Serializer):
    slots = ScheduleSlotInputSerializer(many=True)

    def validate_slots(self, slots):
        starts = {(slot["weekday"], slot["starts_at"]) for slot in slots}
        if len(starts) != len(slots):
            raise serializers.ValidationError("День и начало тренировки не должны повторяться.")
        return slots


class CatalogQuerySerializer(serializers.Serializer):
    visibility = serializers.ChoiceField(choices=["public", "all"], default="public")
    level = serializers.ChoiceField(choices=TrainingGroup.Level.choices, required=False)
    ordering = serializers.ChoiceField(choices=["name", "-name", "starts_on", "-starts_on"], required=False)


class SectionQuerySerializer(CatalogQuerySerializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=200)
    sport = serializers.IntegerField(min_value=1, required=False)


class GroupQuerySerializer(CatalogQuerySerializer):
    section = serializers.IntegerField(min_value=1, required=False)
