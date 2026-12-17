from collections.abc import Mapping
from re import escape

from django.core.exceptions import ValidationError as ModelError
from django.db.models import ProtectedError
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class Problem(APIException):
    def __init__(self, code, detail, status=409):
        self.status_code = status
        super().__init__(detail, code)


def api_exception_handler(exc, context):
    if isinstance(exc, ModelError):
        exc = serializers.ValidationError(
            exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
        )
    if isinstance(exc, ProtectedError):
        exc = Problem("object_in_use", "Запись используется другими объектами.")
    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, serializers.ValidationError):
        fields = response.data
        duplicate = isinstance(fields, dict) and any(
            getattr(error, "code", "") in ("unique", "unique_together")
            for errors in fields.values()
            for error in (errors if isinstance(errors, list) else [errors])
        )
        if duplicate:
            response.status_code = 409
        response.data = {
            "code": "duplicate" if duplicate else "validation_error",
            "detail": "Такая запись уже существует." if duplicate else "Проверьте поля.",
            "fields": fields,
        }
    elif isinstance(exc, Problem):
        response.data = {"code": exc.get_codes(), "detail": exc.detail}
    else:
        code, detail = {
            400: ("bad_request", "Проверьте формат запроса."),
            401: ("unauthorized", "Требуется вход или действующий токен."),
            403: ("forbidden", "Недостаточно прав для этой операции."),
            404: ("not_found", "Объект или страница не найдены."),
            405: ("method_not_allowed", "Метод не поддерживается."),
            415: ("unsupported_media_type", "Передайте данные в формате JSON."),
        }.get(response.status_code, ("request_error", "Запрос отклонён."))
        response.data = {"code": code, "detail": detail}
    return response


class StrictInput:
    """DRF по умолчанию игнорирует лишние и доступные только для чтения поля."""

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            allowed = {key for key, field in self.fields.items() if not field.read_only}
            extra = set(data) - allowed
            if extra:
                raise serializers.ValidationError({
                    key: ["Поле нельзя передавать в этой операции."] for key in sorted(extra)
                })
        return super().to_internal_value(data)


class InputSerializer(StrictInput, serializers.Serializer):
    pass


class ModelSerializer(StrictInput, serializers.ModelSerializer):
    pass


def validated(serializer, data):
    form = serializer(data=data)
    form.is_valid(raise_exception=True)
    return form.validated_data


def search(queryset, request, field):
    term = request.query_params.get("search", "").strip()
    if len(term) > 200:
        raise serializers.ValidationError({"search": ["Не более 200 символов."]})
    # В SQLite LIKE не меняет регистр кириллицы. Ищем буквальную подстроку.
    return queryset.filter(**{field + "__iregex": escape(term)}) if term else queryset
