from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from accounts.roles import Role, get_role
from sections.models import TrainingGroup
from server.api import Conflict, EmptyInputSerializer

from .models import Enrollment, FamilyMember
from .serializers import (
    ApplySerializer, CoachQueueQuerySerializer, EnrollmentDecisionSerializer, EnrollmentLogSerializer,
    EnrollmentSerializer,
)


def enrollments_for(user):
    queryset = Enrollment.objects.select_related("group__section", "participant", "family_member")
    if get_role(user) == Role.COACH:
        return queryset.filter(group__coach=user)
    return queryset.filter(participant=user)


class ApplyView(APIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.PARTICIPANT,)

    @transaction.atomic
    def post(self, request, pk):
        serializer = ApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        groups = TrainingGroup.objects.select_for_update().select_related("section")
        group = get_object_or_404(groups, pk=pk, section__is_published=True)
        child_id = serializer.validated_data.get("family_member")
        child = get_object_or_404(FamilyMember, pk=child_id, parent=request.user) if child_id else None
        if group.enrollments.filter(participant=request.user, family_member=child).exists():
            raise Conflict("Заявка в эту группу уже существует.", code="enrollment_exists")
        enrollment = Enrollment.objects.create(group=group, participant=request.user, family_member=child)
        return Response(EnrollmentSerializer(enrollment).data, status=status.HTTP_201_CREATED)


class EnrollmentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [RolePermission]
    serializer_class = EnrollmentSerializer
    lookup_value_converter = "int"

    @property
    def allowed_roles(self):
        if self.action in {"list", "cancel"}:
            return (Role.PARTICIPANT,)
        if self.action == "decision":
            return (Role.COACH,)
        return (Role.PARTICIPANT, Role.COACH)

    def get_queryset(self):
        return enrollments_for(self.request.user)

    @action(detail=True)
    def history(self, request, pk=None):
        logs = self.get_object().logs.all()
        page = self.paginate_queryset(logs)
        return self.get_paginated_response(EnrollmentLogSerializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        serializer = EmptyInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self.change_status(self.get_object(), Enrollment.Status.CANCELLED)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def decision(self, request, pk=None):
        serializer = EnrollmentDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        target = Enrollment.Status.APPROVED if data["action"] == "approve" else Enrollment.Status.REJECTED
        return self.change_status(self.get_object(), target, reason=data.get("reason", ""))

    def change_status(self, enrollment, target, reason=""):
        if enrollment.status == target:
            raise Conflict("Этот переход статуса недопустим.", code="invalid_transition")
        enrollment.status = target
        enrollment.save(actor=self.request.user, reason=reason, update_fields=["status"])
        return Response(self.get_serializer(enrollment).data)


class CoachEnrollmentListView(generics.ListAPIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.COACH,)
    serializer_class = EnrollmentSerializer

    def get_queryset(self):
        query = CoachQueueQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        enrollments = enrollments_for(self.request.user)
        if group := query.validated_data.get("group"):
            enrollments = enrollments.filter(group_id=group)
        if status_value := query.validated_data.get("status"):
            enrollments = enrollments.filter(status=status_value)
        return enrollments
