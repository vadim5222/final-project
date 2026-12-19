from django.db import models


class Role(models.TextChoices):
    PARTICIPANT = "participant", "Участник"
    COACH = "coach", "Тренер"
    ADMIN = "admin", "Администратор"


def has_role(user, role):
    return bool(user and user.is_active and user.pk and user.groups.filter(name=role).exists())
