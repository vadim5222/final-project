from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer

from server.api import InputSerializer, ModelSerializer, StrictInput

from .permissions import role_of


class UserSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username"]


class ProfileSerializer(UserSerializer):
    role = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = ["id", "username", "role"]

    def get_role(self, obj):
        return role_of(obj)


class RegistrationSerializer(ProfileSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    class Meta(ProfileSerializer.Meta):
        fields = ["id", "username", "password", "role"]

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], User(username=attrs["username"]))
        except ValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        user.groups.add(Group.objects.get_or_create(name="participant")[0])
        return user


class LoginSerializer(StrictInput, TokenObtainPairSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].trim_whitespace = False


class RefreshSerializer(StrictInput, TokenRefreshSerializer):
    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except User.DoesNotExist as exc:
            raise AuthenticationFailed() from exc


class RoleSerializer(InputSerializer):
    role = serializers.ChoiceField(choices=["participant", "organizer"])
