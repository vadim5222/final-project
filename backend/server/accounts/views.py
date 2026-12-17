from django.contrib.auth.models import Group, User
from django.db import transaction
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from server.api import search, validated

from .permissions import IsAdministrator, role_of
from .serializers import (
    LoginSerializer, ProfileSerializer, RefreshSerializer, RegistrationSerializer, RoleSerializer,
)


class RegisterView(generics.CreateAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = RegistrationSerializer

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class RefreshView(TokenRefreshView):
    serializer_class = RefreshSerializer


class MeView(APIView):
    def get(self, request):
        return Response(ProfileSerializer(request.user).data)


class UserList(generics.ListAPIView):
    permission_classes = [IsAdministrator]
    serializer_class = ProfileSerializer

    def get_queryset(self):
        users = User.objects.prefetch_related("groups").order_by("username")
        return search(users, self.request, "username")


class RoleView(generics.GenericAPIView):
    permission_classes = [IsAdministrator]
    serializer_class = RoleSerializer
    queryset = User.objects.all()

    @transaction.atomic
    def post(self, request, pk):
        user = self.get_object()
        if role_of(user) == "admin":
            raise PermissionDenied()
        role = validated(RoleSerializer, request.data)["role"]
        user.groups.remove(*user.groups.filter(name__in=["participant", "organizer"]))
        user.groups.add(Group.objects.get_or_create(name=role)[0])
        return Response(ProfileSerializer(user).data)
