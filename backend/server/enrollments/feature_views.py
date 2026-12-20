from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from accounts.roles import Role, get_role
from sections.models import Section
from server.api import Conflict, StrictInput

from .models import Attendance, Enrollment, EnrollmentLog, FamilyMember, Favorite, TrainingChange, TrainingNotice
from .serializers import FamilyMemberSerializer
from .training import (
    TrainingChangeInput, calendar_range, calendar_rows, regular_rows, training_groups, training_key, training_row,
    training_start,
)


def participant_name(enrollment):
    if enrollment.family_member_id:
        return enrollment.family_member.name
    return enrollment.participant.get_full_name() or enrollment.participant.username


class ParticipantView(APIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.PARTICIPANT,)


class FamilyViewSet(viewsets.ModelViewSet):
    permission_classes = [RolePermission]
    allowed_roles = (Role.PARTICIPANT,)
    serializer_class = FamilyMemberSerializer
    lookup_value_converter = "int"
    pagination_class = None

    def get_queryset(self):
        return FamilyMember.objects.filter(parent=self.request.user)

    def perform_create(self, serializer):
        serializer.save(parent=self.request.user)


class FavoritesView(ParticipantView):
    def get(self, request):
        sections = Section.objects.filter(favorite__user=request.user, is_published=True)
        groups = training_groups().with_availability().filter(section__in=sections)
        by_section = {}
        for group in groups:
            by_section.setdefault(group.section_id, []).append({
                "id": group.pk, "name": group.name, "venue": group.venue.name, "address": group.venue.address,
                "spots": group.spots_available, "capacity": group.capacity,
                "open": group.is_open and group.enrollment_deadline > timezone.now(),
                "slots": [
                    {"weekday": slot.weekday, "starts_at": slot.starts_at, "ends_at": slot.ends_at}
                    for slot in group.slots.all()
                ],
            })
        return Response([
            {"id": section.pk, "name": section.name, "groups": by_section.get(section.pk, [])}
            for section in sections
        ])


class FavoriteView(ParticipantView):
    def put(self, request, pk):
        section = get_object_or_404(Section, pk=pk, is_published=True)
        Favorite.objects.get_or_create(user=request.user, section=section)
        return Response(status=204)

    def delete(self, request, pk):
        Favorite.objects.filter(user=request.user, section_id=pk).delete()
        return Response(status=204)


class ParticipantCalendar(ParticipantView):
    def get(self, request):
        start, end = calendar_range(request.query_params)
        enrollments = Enrollment.objects.filter(participant=request.user, status=Enrollment.Status.APPROVED)
        names = {}
        for enrollment in enrollments.select_related("participant", "family_member"):
            names.setdefault(enrollment.group_id, []).append(participant_name(enrollment))
        rows = [
            {**row, "participants": names[group.pk]}
            for group in training_groups().filter(pk__in=names)
            for row in calendar_rows(group, start, end)
        ]
        return Response(sorted(rows, key=lambda row: row["starts_at_iso"]))


class NoticesView(ParticipantView):
    def get(self, request):
        decisions = EnrollmentLog.objects.filter(
            enrollment__participant=request.user,
            to_status__in=[Enrollment.Status.APPROVED, Enrollment.Status.REJECTED],
        ).select_related("enrollment__group", "enrollment__participant", "enrollment__family_member")
        rows = [{
            "id": f"decision-{log.pk}", "created_at": log.created_at,
            "message": f"{participant_name(log.enrollment)} · {log.enrollment.group.name} — "
                       f"{log.get_to_status_display().lower()}" + (f". {log.reason}" if log.reason else "."),
        } for log in decisions[:50]]
        rows.extend({"id": f"training-{notice.pk}", "created_at": notice.created_at, "message": notice.message}
                    for notice in TrainingNotice.objects.filter(user=request.user)[:50])
        now = timezone.now()
        today = timezone.localdate(now, timezone.get_default_timezone())
        tomorrow = today + timedelta(days=1)
        approved = Enrollment.objects.filter(participant=request.user, status=Enrollment.Status.APPROVED)
        group_ids = approved.values("group_id")
        reminders = []
        for group in training_groups().filter(pk__in=group_ids).filter(
            Q(starts_on__lte=tomorrow, ends_on__gte=today) | Q(training_changes__date__range=(today, tomorrow))
        ).distinct():
            changes = list(group.training_changes.all())
            regular = next(regular_rows(group, group.starts_on, tomorrow, {change.key for change in changes}), None)
            candidates = ([regular] if regular else []) + [
                training_row(group, change.original_date, change.original_start, change.original_end, change)
                for change in changes if not change.cancelled
            ]
            if not candidates:
                continue
            first = min(candidates, key=lambda row: row["starts_at_iso"])
            if today.isoformat() <= first["date"] <= tomorrow.isoformat():
                day = datetime.fromisoformat(first["starts_at_iso"]).strftime("%d.%m.%Y в %H:%M")
                reminders.append({
                    "id": f"first-{group.pk}-{first['key']}", "created_at": None,
                    "message": f"Первая тренировка группы «{group.name}» — {day}. {group.venue.address}",
                })
        return Response(reminders + sorted(rows, key=lambda row: row["created_at"], reverse=True)[:50])


class StaffView(APIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.COACH, Role.ADMIN)

    def groups(self):
        groups = training_groups()
        if get_role(self.request.user) == Role.COACH:
            return groups.filter(coach=self.request.user)
        return groups

    def group(self, pk):
        return get_object_or_404(self.groups(), pk=pk)


class StaffGroups(StaffView):
    def get(self, request):
        return Response(list(self.groups().values("id", "name", "section__name", "starts_on", "ends_on")))


class StaffCalendar(StaffView):
    def get(self, request, pk):
        start, end = calendar_range(request.query_params)
        return Response(sorted(calendar_rows(self.group(pk), start, end), key=lambda row: row["starts_at_iso"]))


class TrainingSessionView(StaffView):
    def session(self, pk, key):
        group = self.group(pk)
        try:
            original = datetime.fromisoformat(key)
            day, start = original.date(), original.time()
            if key != training_key(day, start):
                raise ValueError
        except ValueError as error:
            raise serializers.ValidationError({"training": "Некорректная дата тренировки."}) from error
        change = next((item for item in group.training_changes.all() if item.key == key), None)
        if change:
            return group, change
        slots = group.slots.filter(weekday=day.isoweekday(), starts_at=start)
        slot = get_object_or_404(slots) if group.starts_on <= day <= group.ends_on else None
        if slot is None:
            raise NotFound()
        return group, TrainingChange(
            group=group, original_date=day, original_start=start, original_end=slot.ends_at,
            date=day, starts_at=start, ends_at=slot.ends_at,
        )

    @transaction.atomic
    def put(self, request, pk, key):
        serializer = TrainingChangeInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        group, change = self.session(pk, key)
        data = serializer.validated_data
        action = data["action"]
        previous = change.date, change.starts_at, change.ends_at, change.cancelled
        if action == "move":
            target = data["date"], data["starts_at"], data["ends_at"], False
        elif action == "restore":
            target = change.original_date, change.original_start, change.original_end, False
        else:
            target = change.date, change.starts_at, change.ends_at, True
        if target != previous:
            now = timezone.now()
            if training_start(*previous[:2]) <= now or training_start(*target[:2]) <= now:
                raise Conflict("Можно изменить только предстоящую тренировку.", code="training_started")
            day, start, end, cancelled = target
            if not cancelled and any(
                row["key"] != key and not row["cancelled"]
                and start < datetime.fromisoformat(row["ends_at_iso"]).time()
                and end > datetime.fromisoformat(row["starts_at_iso"]).time()
                for row in calendar_rows(group, day, day)
            ):
                raise Conflict("В это время у группы уже есть тренировка.", code="training_overlap")
            change.date, change.starts_at, change.ends_at, change.cancelled = target
            change.save()
            previous_label = f"{previous[0]:%d.%m.%Y} в {previous[1]:%H:%M}"
            current_label = f"{day:%d.%m.%Y} в {start:%H:%M}–{end:%H:%M}"
            detail = {
                "cancel": f"на {previous_label} отменена.",
                "move": f"с {previous_label} перенесена на {current_label}.",
                "restore": f"восстановлена в расписании на {current_label}.",
            }[action]
            users = group.enrollments.filter(status=Enrollment.Status.APPROVED).order_by().values_list(
                "participant_id", flat=True,
            ).distinct()
            TrainingNotice.objects.bulk_create(
                TrainingNotice(user_id=user, message=f"Тренировка группы «{group.name}» {detail}") for user in users
            )
        return Response(training_row(group, change.original_date, change.original_start, change.original_end, change))


class AttendanceMark(StrictInput, serializers.Serializer):
    enrollment = serializers.IntegerField(min_value=1)
    present = serializers.BooleanField()


class AttendanceInput(StrictInput, serializers.Serializer):
    marks = AttendanceMark(many=True, allow_empty=False)

    def validate_marks(self, marks):
        if len({mark["enrollment"] for mark in marks}) != len(marks):
            raise serializers.ValidationError("Укажите одну отметку на участника.")
        return marks


class AttendanceView(TrainingSessionView):
    def roster(self, group, training):
        marks = dict(Attendance.objects.filter(training=training).values_list("enrollment_id", "present")) if training.pk else {}
        enrollments = group.enrollments.filter(
            Q(status=Enrollment.Status.APPROVED) | Q(pk__in=marks)
        ).select_related("participant", "family_member").order_by("participant__username", "pk")
        return [{"id": item.pk, "name": participant_name(item), "present": marks.get(item.pk)} for item in enrollments]

    def get(self, request, pk, key):
        group, training = self.session(pk, key)
        return Response(self.roster(group, training))

    @transaction.atomic
    def put(self, request, pk, key):
        serializer = AttendanceInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        group, training = self.session(pk, key)
        if training.cancelled or training_start(training.date, training.starts_at) > timezone.now():
            raise Conflict("Отметки доступны после начала действующей тренировки.", code="attendance_unavailable")
        marks = serializer.validated_data["marks"]
        allowed = {item["id"] for item in self.roster(group, training)}
        if any(mark["enrollment"] not in allowed for mark in marks):
            raise serializers.ValidationError({"marks": "Часть участников отсутствует в списке группы."})
        if not training.pk:
            training.save()
        for mark in marks:
            Attendance.objects.update_or_create(
                training=training, enrollment_id=mark["enrollment"], defaults={"present": mark["present"]},
            )
        return Response(self.roster(group, training))
