from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from server.api import Conflict

from .permissions import RolePermission
from .roles import Role
from .serializers import AccountSerializer, LoginSerializer, RefreshSerializer, RegisterSerializer, RoleSerializer


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @transaction.atomic
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(AccountSerializer(serializer.save()).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class RefreshView(TokenRefreshView):
    serializer_class = RefreshSerializer


class MeView(APIView):
    def get(self, request):
        return Response(AccountSerializer(request.user).data)


class UserListView(generics.ListAPIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.ADMIN,)
    serializer_class = AccountSerializer

    def get_queryset(self):
        return get_user_model().objects.prefetch_related("groups").order_by("username", "pk")


class UserRoleView(APIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.ADMIN,)

    @transaction.atomic
    def patch(self, request, pk):
        serializer = RoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = serializer.validated_data["role"]
        user = get_object_or_404(get_user_model().objects.select_for_update(), pk=pk)
        if user.is_superuser and role != Role.ADMIN:
            raise Conflict("У суперпользователя сохраняется роль администратора.", code="protected_account")
        if role != Role.COACH and user.training_groups.exists():
            raise Conflict("Сначала назначьте группам другого тренера.", code="coach_assigned")
        role_group, _ = Group.objects.get_or_create(name=role)
        obsolete_roles = user.groups.filter(name__in=Role.values).exclude(pk=role_group.pk)
        user.groups.remove(*obsolete_roles)
        user.groups.add(role_group)
        return Response(AccountSerializer(user).data)
