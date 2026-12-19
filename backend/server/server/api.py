from collections.abc import Mapping

from django.core.exceptions import ValidationError as ModelError
from django.db.models import ProtectedError
from rest_framework import serializers
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.views import exception_handler
from rest_framework_simplejwt.exceptions import AuthenticationFailed as JWTAuthenticationFailed


class Conflict(APIException):
    status_code = 409


CONFLICT_CODES = {
    "capacity_below_confirmed", "group_full", "intake_closed", "invalid_transition", "season_started"
}


def api_exception_handler(error, context):
    if isinstance(error, ModelError):
        fields = getattr(error, "error_dict", {"non_field_errors": getattr(error, "error_list", [])})
        errors = [item for values in fields.values() for item in values]
        first = errors[0]
        if first.code in CONFLICT_CODES:
            error = Conflict(first.messages[0], code=first.code)
        elif first.code == "permission_denied":
            error = PermissionDenied()
        else:
            error = serializers.ValidationError(
                {key: [item.messages[0] for item in value] for key, value in fields.items()}
            )
    elif isinstance(error, ProtectedError):
        error = Conflict("Запись используется другими объектами.", code="protected_reference")

    response = exception_handler(error, context)
    if response is None:
        return None

    if isinstance(error, serializers.ValidationError):
        response.data = {"code": "validation_error", "detail": "Проверьте поля.", "fields": response.data}
    elif isinstance(error, Conflict):
        response.data = {"code": error.get_codes(), "detail": error.detail}
    elif getattr(error, "get_codes", lambda: None)() == "invalid_credentials":
        response.data = {"code": "invalid_credentials", "detail": "Неверное имя пользователя или пароль."}
    elif isinstance(error, JWTAuthenticationFailed):
        response.data = {"code": "token_invalid", "detail": "Токен недействителен или просрочен."}
    else:
        code, detail = {
            400: ("bad_request", "Проверьте формат запроса."),
            401: ("authentication_required", "Войдите в систему."),
            403: ("permission_denied", "У вашей роли нет доступа."),
            404: ("not_found", "Объект не найден."),
            405: ("method_not_allowed", "Метод не поддерживается."),
            415: ("unsupported_media_type", "Передайте данные в формате JSON."),
        }.get(response.status_code, ("request_error", "Запрос отклонён."))
        response.data = {"code": code, "detail": detail}
    return response


class StrictInput:
    """Отклоняет поля, которые нельзя записать через этот маршрут."""

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            writable = {name for name, field in self.fields.items() if not field.read_only}
            extra = data.keys() - writable
            if extra:
                raise serializers.ValidationError({
                    name: ["Поле нельзя передавать в этой операции."] for name in sorted(extra)
                })
        return super().to_internal_value(data)


class EmptyInputSerializer(StrictInput, serializers.Serializer):
    pass
