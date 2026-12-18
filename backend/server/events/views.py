from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import (
    CatalogPermission, EventPermission, IsAdministrator, role_of,
)
from competitions.models import Match, PersonalResult
from entries.models import Entry, Team
from server.api import InputSerializer, Problem, search, validated

from .models import Event, Sport, Venue
from .serializers import EventFilters, EventSerializer, SportSerializer, VenueSerializer


class SportList(generics.ListCreateAPIView):
    permission_classes = [CatalogPermission]
    serializer_class = SportSerializer
    queryset = Sport.objects.order_by("name", "id")

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)


class SportDelete(generics.DestroyAPIView):
    queryset = Sport.objects.all()
    serializer = SportSerializer


class CatalogViewSet(viewsets.ModelViewSet):
    lookup_value_converter = "int"

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)


class VenueViewSet(CatalogViewSet):
    permission_classes = [CatalogPermission]
    serializer_class = VenueSerializer

    def get_queryset(self):
        venues = Venue.objects.order_by("name", "address", "pk")
        return search(venues, self.request, "name") if self.action == "list" else venues


class EventViewSet(CatalogViewSet):
    permission_classes = [EventPermission]
    serializer_class = EventSerializer

    def get_queryset(self):
        request = self.request
        events = Event.objects.select_related("organizer", "sport", "venue").annotate(
            approved_total=Count("entries", filter=Q(entries__status=Entry.Status.APPROVED))
        )
        public = ~Q(status=Event.Status.DRAFT)
        if self.action != "list":
            role = role_of(request.user)
            if role == "admin":
                return events
            if role == "organizer":
                public |= Q(organizer=request.user)
            return events.filter(public)

        params = validated(EventFilters, request.query_params)
        if params["mine"]:
            if not request.user.is_authenticated:
                raise NotAuthenticated()
            if role_of(request.user) not in ("admin", "organizer"):
                raise PermissionDenied()
            events = events.filter(organizer=request.user)
        else:
            events = events.filter(public)
        if params["upcoming"]:
            events = events.filter(status=Event.Status.PUBLISHED, starts_at__gt=timezone.now())
        if "sport" in params:
            events = events.filter(sport_id=params["sport"])
        if "format" in params:
            events = events.filter(format=params["format"])
        return search(events, request, "title").order_by(params["ordering"], "pk")

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)

    def require_draft(self, event):
        if event.status != Event.Status.DRAFT:
            raise Problem("invalid_transition", "Эта операция доступна только для черновика.")

    def perform_update(self, serializer):
        self.require_draft(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self.require_draft(instance)
        instance.delete()

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def publish(self, request, pk):
        event = self.get_object()
        validated(InputSerializer, request.data)
        self.require_draft(event)
        if event.deadline <= timezone.now():
            raise Problem("registration_closed", "Срок регистрации уже истёк.")
        event.status = Event.Status.PUBLISHED
        event.save(update_fields=["status"])
        return Response(self.get_serializer(event).data)


class StatisticsView(APIView):
    permission_classes = [IsAdministrator]

    def get(self, request):
        events = Event.objects.aggregate(
            total=Count("pk"), capacity=Sum("capacity", default=0),
            **{s.value: Count("pk", filter=Q(status=s)) for s in Event.Status}
        )
        entries = Entry.objects.aggregate(
            total=Count("pk"),
            **{s.value: Count("pk", filter=Q(status=s)) for s in Entry.Status}
        )
        return Response({
            "users": User.objects.count(), "teams": Team.objects.count(),
            "events": events, "entries": entries,
            "personal_results": PersonalResult.objects.count(), "matches": Match.objects.count(),
        })
