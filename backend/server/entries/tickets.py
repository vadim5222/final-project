from django.core import signing
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsOrganizerOrAdmin, IsParticipant, require_manager
from events.models import Event
from server.api import InputSerializer, Problem, validated

from .models import Attendance, Entry
from .serializers import EntrySerializer


def ticket_signer():
    return signing.Signer(salt="start.entry.ticket.v1")


def require_active(entry, event):
    if event.status != Event.Status.PUBLISHED:
        raise Problem("inactive_event", "Отметка доступна с публикации старта до подведения итогов.")
    if entry.status != Entry.Status.APPROVED:
        raise Problem("not_approved", "Заявка не одобрена.")


class TicketView(APIView):
    permission_classes = [IsParticipant]

    def get(self, request, pk):
        entry = get_object_or_404(Entry.objects.select_related("event", "attendance"), pk=pk)
        if entry.applicant_id != request.user.pk:
            raise PermissionDenied()
        require_active(entry, entry.event)
        mark = getattr(entry, "attendance", None)
        code = None if mark else ticket_signer().sign(f"{entry.event_id}.{entry.pk}")
        return Response({
            "code": code,
            "checked_in_at": mark.checked_in_at if mark else None,
        }, headers={"Cache-Control": "private, no-store"})


class CheckInInput(InputSerializer):
    code = serializers.CharField(max_length=180, required=False)
    entry_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)

    def validate(self, attrs):
        if len(attrs) != 1:
            raise serializers.ValidationError("Передайте код билета или выберите одну заявку.")
        return attrs


class CheckInView(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    @transaction.atomic
    def post(self, request, pk):
        # Та же блокировка используется при публикации итогов.
        event = get_object_or_404(Event.objects.select_for_update(), pk=pk)
        require_manager(request.user, event)
        data = validated(CheckInInput, request.data)
        if "code" in data:
            try:
                event_id, entry_id = ticket_signer().unsign(data["code"]).split(".")
                entry_id = int(entry_id)
            except (signing.BadSignature, ValueError):
                raise Problem("invalid_ticket", "Код билета недействителен.", 400)
            if event_id != str(event.pk):
                raise Problem("wrong_event", "Билет выдан на другое соревнование.", 400)
        else:
            entry_id = data["entry_id"]
        entry = get_object_or_404(event.entries.select_related("applicant", "team"), pk=entry_id)
        require_active(entry, event)
        mark, created = Attendance.objects.get_or_create(entry=entry, defaults={"checked_by": request.user})
        if not created:
            raise Problem("already_checked_in", "Присутствие уже отмечено.")
        return Response(EntrySerializer(entry).data, status=201)
