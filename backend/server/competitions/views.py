from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOrganizerOrAdmin, can_manage
from entries.models import Entry
from events.models import Event
from events.serializers import EventSerializer
from server.api import InputSerializer, Problem, validated

from .bracket import bracket_data
from .permissions import require_open_protocol
from .models import Match, PersonalResult
from .serializers import (
    MatchInput, MatchSerializer, PerformanceInput, PersonalResultSerializer, ScoreInput,
)


class PersonalResultView(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    @transaction.atomic
    def put(self, request, pk):
        entry = get_object_or_404(Entry.objects.select_related("event", "applicant"), pk=pk)
        require_open_protocol(request.user, entry.event, Event.Format.INDIVIDUAL)
        if entry.status != Entry.Status.APPROVED:
            raise Problem("not_approved", "Участник не допущен к старту.")
        data = validated(PerformanceInput, request.data)
        results = PersonalResult.objects.filter(entry__event=entry.event)
        if results.filter(place=data["place"]).exclude(entry=entry).exists():
            raise Problem("place_taken", "Это место уже занято в данном старте.")
        result, created = PersonalResult.objects.update_or_create(entry=entry, defaults=data)
        return Response(PersonalResultSerializer(result).data, status=201 if created else 200)


class EventMatches(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    @transaction.atomic
    def post(self, request, pk):
        event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
        require_open_protocol(request.user, event, Event.Format.TEAM)
        if event.bracket.exists():
            raise Problem("bracket_active", "Заполняйте результаты в турнирной сетке.")
        data = validated(MatchInput, request.data)
        home, away = data["home_entry_id"], data["away_entry_id"]
        if home == away or event.entries.filter(pk__in=[home, away]).count() != 2:
            raise Problem("invalid_pair", "Нужны две разные заявки этого турнира.", 400)
        if event.entries.filter(pk__in=[home, away]).exclude(status=Entry.Status.APPROVED).exists():
            raise Problem("not_approved", "Обе команды должны быть допущены к турниру.")
        match = Match.objects.create(**data)
        return Response(MatchSerializer(match).data, status=201)


class MatchDetail(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    @transaction.atomic
    def patch(self, request, pk):
        match = get_object_or_404(Match.objects.select_for_update().select_related("home_entry__event"), pk=pk)
        require_open_protocol(request.user, match.home_entry.event, Event.Format.TEAM)
        if hasattr(match, "game"):
            raise Problem("bracket_active", "Заполняйте результаты в турнирной сетке.")
        form = ScoreInput(data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        if not form.validated_data:
            raise Problem("validation_error", "Укажите хотя бы один счёт.", 400)
        for key, value in form.validated_data.items():
            setattr(match, key, value)
        match.save(update_fields=list(form.validated_data))
        return Response(MatchSerializer(match).data)


class FinishEvent(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    @transaction.atomic
    def post(self, request, pk):
        event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
        require_open_protocol(request.user, event)
        validated(InputSerializer, request.data)
        approved = event.entries.filter(status=Entry.Status.APPROVED)
        if event.format == Event.Format.INDIVIDUAL:
            missing = approved.filter(personal_result__isnull=True)
        else:
            final = event.bracket.last()
            if final and final.match_id is None:
                raise Problem("incomplete_bracket", "Завершите все матчи турнирной сетки до финала включительно.")
            missing = approved.filter(home_matches__isnull=True, away_matches__isnull=True)
        if not approved.exists() or missing.exists():
            raise Problem("incomplete_protocol", "Заполните результаты всех допущенных участников.")
        event.status = Event.Status.FINISHED
        event.save(update_fields=["status"])
        return Response(EventSerializer(event).data)


class EventResults(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        if event.status != Event.Status.FINISHED and not can_manage(request.user, event):
            raise Http404
        if event.format == Event.Format.INDIVIDUAL:
            results = PersonalResult.objects.filter(entry__event=event).select_related("entry__applicant")
            data = PersonalResultSerializer(results, many=True).data
        else:
            matches = Match.objects.filter(home_entry__event=event).select_related(
                "home_entry__team", "away_entry__team"
            ).order_by("pk")
            data = MatchSerializer(matches, many=True).data
        return Response({
            "format": event.format, "results": data,
            "bracket": bracket_data(event) if event.format == Event.Format.TEAM else [],
        })
