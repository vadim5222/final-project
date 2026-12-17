from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models

from events.models import Event


class Team(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)
    captain = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="teams",
        verbose_name="Капитан",
    )

    class Meta:
        verbose_name = "команда"
        verbose_name_plural = "команды"

    def __str__(self):
        return self.name


class Entry(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "На рассмотрении"
        APPROVED = "approved", "Одобрена"
        REJECTED = "rejected", "Отклонена"
        WITHDRAWN = "withdrawn", "Отозвана"

    event = models.ForeignKey(
        Event,
        on_delete=models.PROTECT,
        related_name="entries",
        verbose_name="Мероприятие",
    )
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="entries",
        verbose_name="Заявитель",
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.PROTECT,
        related_name="entries",
        verbose_name="Команда",
        null=True,
        blank=True,
    )
    status = models.CharField(
        "Статус", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField("Дата подачи", auto_now_add=True)

    class Meta:
        verbose_name = "заявка"
        verbose_name_plural = "заявки"
        indexes = [
            models.Index(fields=["event", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "applicant"],
                name="unique_applicant_per_event",
            ),
            models.UniqueConstraint(
                fields=["event", "team"],
                name="unique_team_per_event",
            ),
        ]

    def clean(self):
        try:
            event = self.event
            team = self.team
        except ObjectDoesNotExist:
            return  # Отсутствующие связи проверяет сам Django.

        if event.format == Event.Format.INDIVIDUAL and team:
            raise ValidationError({"team": "Для личного старта команда не нужна."})
        if event.format == Event.Format.TEAM and not team:
            raise ValidationError({"team": "Для турнира выберите команду."})
        if team and team.captain_id != self.applicant_id:
            raise ValidationError({"team": "Подать заявку может только капитан команды."})

    def __str__(self):
        return f"{self.team or self.applicant} — {self.event}"


class EntryLog(models.Model):
    entry = models.ForeignKey(
        Entry,
        on_delete=models.PROTECT,
        related_name="logs",
        verbose_name="Заявка",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="entry_logs",
        verbose_name="Автор изменения",
    )
    old_status = models.CharField(
        "Предыдущий статус",
        max_length=10,
        choices=Entry.Status.choices,
        null=True,
        blank=True,
    )
    new_status = models.CharField(
        "Новый статус", max_length=10, choices=Entry.Status.choices
    )
    reason = models.TextField("Причина отказа", blank=True)
    changed_at = models.DateTimeField("Дата изменения", auto_now_add=True)

    class Meta:
        verbose_name = "изменение статуса заявки"
        verbose_name_plural = "история заявок"
        ordering = ["changed_at", "pk"]
        indexes = [
            models.Index(fields=["entry", "changed_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(new_status=Entry.Status.REJECTED, reason=""),
                name="rejected_entry_requires_reason",
                violation_error_message="При отклонении заявки укажите причину.",
            ),
        ]

    def __str__(self):
        return f"Заявка №{self.entry_id} — {self.get_new_status_display()}"
