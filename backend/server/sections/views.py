from re import escape

from django.db import transaction
from django.db.models import Exists, F, Min, OuterRef, Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import CatalogPermission
from accounts.roles import Role, get_role

from .models import ScheduleSlot, Section, Sport, TrainingGroup, Venue
from .serializers import (
    GroupQuerySerializer, ScheduleSerializer, ScheduleSlotSerializer, SectionQuerySerializer,
    SectionSerializer, SectionWriteSerializer, SportSerializer, TrainingGroupSerializer,
    TrainingGroupWriteSerializer, VenueSerializer,
)


class CatalogViewSet(viewsets.ModelViewSet):
    permission_classes = [CatalogPermission]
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

    def read_query(self, serializer_class):
        if self.action != "list":
            return {}
        serializer = serializer_class(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def visible(self, queryset, published_field, query):
        admin = get_role(self.request.user) == Role.ADMIN
        if admin and (self.action != "list" or query["visibility"] == "all"):
            return queryset
        return queryset.filter(**{published_field: True})


class SportViewSet(CatalogViewSet):
    serializer_class = SportSerializer
    queryset = Sport.objects.all()


class VenueViewSet(CatalogViewSet):
    serializer_class = VenueSerializer
    queryset = Venue.objects.all()


class SectionViewSet(CatalogViewSet):
    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return SectionWriteSerializer
        return SectionSerializer

    def get_queryset(self):
        query = self.read_query(SectionQuerySerializer)
        sections = self.visible(Section.objects.select_related("sport"), "is_published", query)
        if term := query.get("search"):
            # SQLite LIKE ignores case only for ASCII. Escape the term for Django's Unicode regex lookup.
            sections = sections.filter(name__iregex=escape(term))
        if sport := query.get("sport"):
            sections = sections.filter(sport_id=sport)
        level = query.get("level")
        if level:
            sections = sections.filter(Exists(TrainingGroup.objects.filter(section=OuterRef("pk"), level=level)))
        ordering = query.get("ordering", "name")
        if ordering in {"starts_on", "-starts_on"}:
            season = Q(groups__starts_on__gte=timezone.localdate())
            if level:
                season &= Q(groups__level=level)
            sections = sections.annotate(next_season=Min("groups__starts_on", filter=season))
            date_order = F("next_season").asc(nulls_last=True)
            if ordering == "-starts_on":
                date_order = F("next_season").desc(nulls_last=True)
            return sections.order_by(date_order, "name", "pk")
        return sections.order_by(ordering, "pk")


class TrainingGroupViewSet(CatalogViewSet):
    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return TrainingGroupWriteSerializer
        return TrainingGroupSerializer

    def get_queryset(self):
        query = self.read_query(GroupQuerySerializer)
        groups = TrainingGroup.objects.select_related("section", "venue", "coach").with_availability()
        groups = self.visible(groups, "section__is_published", query)
        if section := query.get("section"):
            groups = groups.filter(section_id=section)
        if level := query.get("level"):
            groups = groups.filter(level=level)
        return groups.order_by(query.get("ordering", "starts_on"), "pk")

    @action(detail=True, methods=["get", "put"])
    def schedule(self, request, pk=None):
        if request.method == "PUT":
            serializer = ScheduleSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            with transaction.atomic():
                group = self.get_object()
                group.slots.all().delete()
                ScheduleSlot.objects.bulk_create(
                    ScheduleSlot(group=group, **slot) for slot in serializer.validated_data["slots"]
                )
                slots = list(group.slots.all())
        else:
            slots = self.get_object().slots.all()
        return Response({"slots": ScheduleSlotSerializer(slots, many=True).data})
