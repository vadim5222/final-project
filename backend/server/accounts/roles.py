from django.db import models


class Role(models.TextChoices):
    PARTICIPANT = "participant", "Участник"
    COACH = "coach", "Тренер"
    ADMIN = "admin", "Администратор"


def has_role(user, role):
    return bool(user and user.is_active and user.pk and user.groups.filter(name=role).exists())


def get_role(user):
    if not user.is_authenticated or not user.is_active:
        return None
    names = {group.name for group in user.groups.all()}
    if user.is_superuser or Role.ADMIN in names:
        return Role.ADMIN
    if Role.COACH in names:
        return Role.COACH
    if Role.PARTICIPANT in names:
        return Role.PARTICIPANT
    return None
