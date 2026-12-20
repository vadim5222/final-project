from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOrganizerOrAdmin, role_of
from entries.models import Entry
from server.api import InputSerializer, validated

from .models import Event


class Period(InputSerializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)

    def validate(self, data):
        if "start" in data and "end" in data and data["start"] > data["end"]:
            raise serializers.ValidationError("Дата начала периода позже даты окончания.")
        return data


class AnalyticsView(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    def get(self, request):
        period = validated(Period, request.query_params)
        events = Event.objects.exclude(status=Event.Status.DRAFT)
        if role_of(request.user) != "admin":
            events = events.filter(organizer=request.user)
        if "start" in period:
            events = events.filter(starts_at__date__gte=period["start"])
        if "end" in period:
            events = events.filter(starts_at__date__lte=period["end"])

        rows = list(events.values("id", "title", "starts_at", "capacity", "sport__name").annotate(
            applications=Count("entries"),
            approved=Count("entries", filter=Q(entries__status=Entry.Status.APPROVED)),
            attended=Count("entries__attendance"),
            pending=Count("entries", filter=Q(entries__status=Entry.Status.PENDING)),
            rejected=Count("entries", filter=Q(entries__status=Entry.Status.REJECTED)),
            withdrawn=Count("entries", filter=Q(entries__status=Entry.Status.WITHDRAWN)),
        ).order_by("-starts_at", "id"))
        sports = {}
        now = timezone.now()
        statuses = dict.fromkeys([*Entry.Status.values, "expired"], 0)
        for row in rows:
            row["entries"] = row.pop("applications")
            name = row.pop("sport__name")
            sports[name] = sports.get(name, 0) + row["entries"]
            statuses["approved"] += row["approved"]
            statuses["rejected"] += row.pop("rejected")
            statuses["withdrawn"] += row.pop("withdrawn")
            statuses["pending" if row["starts_at"] > now else "expired"] += row.pop("pending")
        totals = {field: sum(row[field] for row in rows)
                  for field in ("entries", "capacity", "approved", "attended")}
        entries = Entry.objects.filter(event__in=events)
        days = entries.annotate(day=TruncDate("created_at")).values("day").annotate(
            count=Count("pk")
        ).order_by("day")
        return Response({
            "totals": totals, "events": rows, "statuses": statuses,
            "sports": sorted(
                [{"name": name, "count": value} for name, value in sports.items()],
                key=lambda item: (-item["count"], item["name"]),
            ),
            "days": list(days),
        })
