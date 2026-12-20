from django.utils import timezone

from accounts.permissions import require_manager
from events.models import Event
from server.api import Problem


def require_open_protocol(user, event, expected_format=None):
    require_manager(user, event)
    if expected_format and event.format != expected_format:
        raise Problem("invalid_format", "Выбран другой формат соревнования.", 400)
    if event.status != Event.Status.PUBLISHED or event.starts_at > timezone.now():
        raise Problem("invalid_transition", "Протокол доступен после старта и до публикации итогов.")
