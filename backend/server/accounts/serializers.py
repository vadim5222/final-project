from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError as ModelError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer

from server.api import StrictInput

from .roles import Role, get_role

User = get_user_model()


class AccountSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "role"]

    def get_role(self, user):
        return get_role(user)


class RegisterSerializer(StrictInput, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    class Meta:
        model = User
        fields = ["username", "password"]

    def validate(self, attrs):
        try:
            password_validation.validate_password(attrs["password"], User(username=attrs["username"]))
        except ModelError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return attrs

    def create(self, validated_data):
        participant, _ = Group.objects.get_or_create(name=Role.PARTICIPANT)
        user = User.objects.create_user(**validated_data)
        user.groups.add(participant)
        return user


class LoginSerializer(StrictInput, TokenObtainPairSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].trim_whitespace = False

    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except AuthenticationFailed as error:
            raise AuthenticationFailed(code="invalid_credentials") from error


class RefreshSerializer(StrictInput, TokenRefreshSerializer):
    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except (AuthenticationFailed, User.DoesNotExist) as error:
            raise InvalidToken() from error


class RoleSerializer(StrictInput, serializers.Serializer):
    role = serializers.ChoiceField(choices=Role.choices)
