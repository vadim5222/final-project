from datetime import datetime, timedelta

from django.utils import timezone
from rest_framework import serializers

from server.api import StrictInput


class DatesSerializer(serializers.Serializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)

    def validate(self, attrs):
        if attrs.get("start") and attrs.get("end") and attrs["start"] > attrs["end"]:
            raise serializers.ValidationError({"end": "Конец периода должен быть позже начала."})
        return attrs


class CalendarQuery(DatesSerializer):
    start = serializers.DateField()
    end = serializers.DateField()

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if (attrs["end"] - attrs["start"]).days >= 42:
            raise serializers.ValidationError({"end": "Выберите период не длиннее 42 дней."})
        return attrs


class TrainingChangeInput(StrictInput, serializers.Serializer):
    action = serializers.ChoiceField(choices=["move", "cancel", "restore"])
    date = serializers.DateField(required=False)
    starts_at = serializers.TimeField(required=False)
    ends_at = serializers.TimeField(required=False)

    def validate(self, attrs):
        if attrs["action"] != "move":
            return attrs
        for field in ("date", "starts_at", "ends_at"):
            if field not in attrs:
                raise serializers.ValidationError({field: "Заполните поле."})
        if attrs["starts_at"] >= attrs["ends_at"]:
            raise serializers.ValidationError({"ends_at": "Окончание должно быть позже начала."})
        return attrs


def training_start(day, time):
    return timezone.make_aware(datetime.combine(day, time), timezone.get_default_timezone())


def training_key(day, time):
    return f"{day.isoformat()}T{time.isoformat()}"


def training_row(group, original_date, original_start, original_end, change=None):
    day = change.date if change else original_date
    start = change.starts_at if change else original_start
    end = change.ends_at if change else original_end
    return {
        "group": group.pk,
        "group_name": group.name,
        "section": group.section.name,
        "venue": group.venue.name,
        "address": group.venue.address,
        "key": training_key(original_date, original_start),
        "date": day.isoformat(),
        "starts_at": start.isoformat(),
        "ends_at": end.isoformat(),
        "starts_at_iso": training_start(day, start).isoformat(),
        "ends_at_iso": training_start(day, end).isoformat(),
        "changed": bool(change and (change.cancelled or (day, start, end) != (
            original_date, original_start, change.original_end
        ))),
        "cancelled": bool(change and change.cancelled),
    }


def regular_rows(group, start, end, changes):
    slots = list(group.slots.all())
    if not slots:
        return
    day = max(start, group.starts_on)
    last = min(end, group.ends_on)
    while day <= last:
        for slot in slots:
            if slot.weekday == day.isoweekday() and training_key(day, slot.starts_at) not in changes:
                yield training_row(group, day, slot.starts_at, slot.ends_at)
        if day == last:
            break
        day += timedelta(days=1)


def calendar_rows(group, start, end):
    changes = {change.key: change for change in group.training_changes.all()}
    yield from regular_rows(group, start, end, changes)
    for change in changes.values():
        if start <= change.date <= end:
            yield training_row(group, change.original_date, change.original_start, change.original_end, change)


def training_groups():
    from sections.models import TrainingGroup

    return TrainingGroup.objects.select_related("section", "venue").prefetch_related("slots", "training_changes")


def calendar_range(params):
    query = CalendarQuery(data=params)
    query.is_valid(raise_exception=True)
    return query.validated_data["start"], query.validated_data["end"]
