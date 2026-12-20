from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import (
    IsOrganizerOrAdmin, IsParticipant, can_manage, require_manager,
)
from events.models import Event
from server.api import InputSerializer, Problem, validated

from .models import Entry, Team
from .serializers import (
    EntryFilters, EntryLogSerializer, EntrySerializer, RejectionSerializer,
    SubmissionSerializer, TeamSerializer,
)


class TeamList(generics.ListCreateAPIView):
    permission_classes = [IsParticipant]
    serializer_class = TeamSerializer

    def get_queryset(self):
        return Team.objects.filter(captain=self.request.user).select_related("captain").order_by("name")

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(captain=self.request.user)


def entry_list(request, entries):
    status = validated(EntryFilters, request.query_params).get("status")
    if status == "expired":
        entries = entries.filter(status=Entry.Status.PENDING, event__starts_at__lte=timezone.now())
    elif status:
        entries = entries.filter(status=status)
        if status == Entry.Status.PENDING:
            entries = entries.filter(event__starts_at__gt=timezone.now())
    return entries.select_related("event", "applicant", "team", "attendance").order_by("-created_at", "-pk")


class MyEntries(generics.ListAPIView):
    permission_classes = [IsParticipant]
    serializer_class = EntrySerializer

    def get_queryset(self):
        return entry_list(self.request, Entry.objects.filter(applicant=self.request.user))


class EventEntries(generics.ListAPIView):
    serializer_class = EntrySerializer

    def get_permissions(self):
        return [IsParticipant()] if self.request.method == "POST" else [IsOrganizerOrAdmin()]

    def get_queryset(self):
        event = get_object_or_404(Event, pk=self.kwargs["pk"])
        require_manager(self.request.user, event)
        return entry_list(self.request, event.entries.all())

    @transaction.atomic
    def post(self, request, pk):
        event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
        data = validated(SubmissionSerializer, request.data)
        if event.status != Event.Status.PUBLISHED or event.deadline <= timezone.now():
            raise Problem("registration_closed", "Регистрация на мероприятие закрыта.")
        team_id = data.get("team_id")
        if (event.format == Event.Format.TEAM) != (team_id is not None):
            raise Problem("invalid_format", "Команда нужна только для командного турнира.", 400)
        team = None
        duplicate = Q(applicant=request.user)
        if team_id is not None:
            team = get_object_or_404(Team, pk=team_id)
            if team.captain_id != request.user.pk:
                raise PermissionDenied()
            duplicate |= Q(team=team)
        if event.entries.filter(duplicate).exists():
            raise Problem("duplicate_entry", "Такая заявка уже подана.")
        entry = Entry(event=event, applicant=request.user, team=team)
        entry.full_clean()
        entry.save(actor=request.user)
        return Response(EntrySerializer(entry).data, status=201)


class EntryDecision(APIView):
    target = None

    def get_permissions(self):
        return [IsParticipant()] if self.target == Entry.Status.WITHDRAWN else [IsOrganizerOrAdmin()]

    @transaction.atomic
    def post(self, request, pk):
        entry = get_object_or_404(Entry.objects.select_for_update().select_related("event"), pk=pk)
        event = entry.event
        if self.target == Entry.Status.WITHDRAWN:
            if request.user.pk != entry.applicant_id:
                raise PermissionDenied()
        else:
            require_manager(request.user, event)
        form = RejectionSerializer if self.target == Entry.Status.REJECTED else InputSerializer
        data = validated(form, request.data)
        if entry.status != Entry.Status.PENDING or event.status != Event.Status.PUBLISHED:
            raise Problem("invalid_transition", "Эту заявку уже нельзя изменить.")
        if self.target == Entry.Status.WITHDRAWN and timezone.now() >= event.deadline:
            raise Problem("registration_closed", "Срок отзыва истёк.")
        if timezone.now() >= event.starts_at:
            raise Problem("invalid_transition", "Мероприятие уже началось.")
        if self.target == Entry.Status.APPROVED and event.approved_count() >= event.capacity:
            raise Problem("capacity_reached", "Свободных мест больше нет.")
        entry.status = self.target
        entry.save(actor=request.user, reason=data.get("reason", ""), update_fields=["status"])
        return Response({
            **EntrySerializer(entry).data,
            "available": event.capacity - event.approved_count(),
        })


class EntryHistory(generics.ListAPIView):
    serializer_class = EntryLogSerializer

    def get_queryset(self):
        entry = get_object_or_404(Entry.objects.select_related("event"), pk=self.kwargs["pk"])
        user = self.request.user
        if user.pk != entry.applicant_id and not can_manage(user, entry.event):
            raise PermissionDenied()
        return entry.logs.select_related("actor")
