from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models, router, transaction
from django.utils import timezone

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

    def clean(self):
        if self.pk and self.entries.exclude(applicant_id=self.captain_id).exists():
            raise ValidationError({"captain": "Нельзя сменить капитана команды с заявками."})

    @transaction.atomic
    def save(self, **kwargs):
        self.clean()
        super().save(**kwargs)

    def __str__(self):
        return self.name


class EntryQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if "status" in kwargs:
            raise ValidationError("Меняйте статус через Entry.save() с указанием автора.")
        if {"event", "event_id", "team", "team_id", "applicant", "applicant_id"} & kwargs.keys():
            raise ValidationError("Нельзя переносить заявку на другого участника или старт.")
        return super().update(**kwargs)

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError("Создавайте заявки через Entry.save() для записи истории.")


class Entry(models.Model):
    objects = EntryQuerySet.as_manager()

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
    created_at = models.DateTimeField("Дата подачи", default=timezone.now, editable=False)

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

    def validate_registration(self, event, old_status, at):
        if old_status == self.status:
            return
        if event.status != Event.Status.PUBLISHED:
            raise ValidationError({"event": "Выберите опубликованное мероприятие."})
        if old_status is None:
            if at >= event.deadline:
                raise ValidationError({"event": "Регистрация на мероприятие завершена."})
        elif self.status == self.Status.WITHDRAWN:
            if at >= event.deadline:
                raise ValidationError({"status": "Срок отзыва заявки истёк."})
        elif at >= event.starts_at:
            raise ValidationError({"status": "Мероприятие уже началось."})
        elif self.status == self.Status.APPROVED and event.approved_count() >= event.capacity:
            raise ValidationError({"status": "Свободных мест нет."})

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
        previous = None
        if self.pk:
            previous = Entry.objects.filter(pk=self.pk).values_list("status", flat=True).first()
        self.validate_registration(event, previous, timezone.now())

    @classmethod
    def validate_status_change(cls, old_status, new_status, reason):
        if old_status is None and new_status != cls.Status.PENDING:
            raise ValidationError({"status": "Новая заявка должна быть на рассмотрении."})
        if old_status != new_status and old_status not in (None, cls.Status.PENDING):
            raise ValidationError({"status": "По этой заявке уже принято решение."})
        if new_status not in cls.Status.values:
            raise ValidationError({"status": "Неизвестный статус заявки."})
        rejecting = old_status != new_status and new_status == cls.Status.REJECTED
        if rejecting and not reason:
            raise ValidationError({"reason": "При отклонении заявки укажите причину."})
        if not rejecting and reason:
            raise ValidationError({"reason": "Причина нужна только при отклонении заявки."})

    def save(
        self, *, actor=None, reason="", changed_at=None, using=None, update_fields=None, **kwargs
    ):
        """Сохранить заявку и её переход в одной транзакции."""
        using = using or router.db_for_write(Entry, instance=self)
        if update_fields is not None:
            update_fields = frozenset(update_fields)
            if not update_fields:
                return super().save(using=using, update_fields=update_fields, **kwargs)

        with transaction.atomic(using=using):
            old_status = None
            if self.pk is not None:
                previous = Entry.objects.using(using).select_for_update().filter(pk=self.pk).first()
                if previous:
                    old_status = previous.status
                    if any(
                        getattr(previous, key) != getattr(self, key)
                        for key in ("event_id", "team_id", "applicant_id")
                    ):
                        raise ValidationError("Нельзя переносить заявку на другого участника или старт.")
                    if update_fields is not None and "status" not in update_fields:
                        return super().save(using=using, update_fields=update_fields, **kwargs)
            reason = (reason or "").strip()
            self.validate_status_change(old_status, self.status, reason)
            if old_status is None and actor is None:
                actor = self.applicant
            if old_status != self.status and actor is None:
                raise ValidationError("Укажите пользователя, изменившего статус заявки.")

            if old_status != self.status:
                changed_at = self.created_at if old_status is None else changed_at or timezone.now()
                if changed_at < self.created_at:
                    raise ValidationError("Дата решения не может предшествовать подаче заявки.")
                event = Event.objects.using(using).select_for_update().get(pk=self.event_id)
                self.validate_registration(event, old_status, changed_at)

            super().save(using=using, update_fields=update_fields, **kwargs)
            if old_status != self.status:
                EntryLog(
                    entry=self,
                    actor=actor,
                    old_status=old_status,
                    new_status=self.status,
                    reason=reason,
                    changed_at=changed_at,
                ).save(using=using, _from_entry=True)
                # После prefetch_related("logs") тот же экземпляр должен видеть новый переход.
                getattr(self, "_prefetched_objects_cache", {}).pop("logs", None)

    def __str__(self):
        return f"{self.team or self.applicant} — {self.event}"


class Attendance(models.Model):
    entry = models.OneToOneField(Entry, on_delete=models.PROTECT, related_name="attendance")
    checked_in_at = models.DateTimeField("Время отметки", auto_now_add=True)
    checked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        verbose_name = "отметка присутствия"
        verbose_name_plural = "отметки присутствия"


HISTORY_READ_ONLY = "История формируется при сохранении заявки и доступна только для чтения."


class EntryLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError(HISTORY_READ_ONLY)

    def delete(self):
        raise ValidationError(HISTORY_READ_ONLY)

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError(HISTORY_READ_ONLY)


class EntryLog(models.Model):
    objects = EntryLogQuerySet.as_manager()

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
    changed_at = models.DateTimeField("Дата изменения", default=timezone.now, editable=False)

    class Meta:
        base_manager_name = "objects"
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

    def save(self, *, _from_entry=False, **kwargs):
        if not _from_entry or self.pk is not None:
            raise ValidationError(HISTORY_READ_ONLY)
        super().save(force_insert=True, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(HISTORY_READ_ONLY)

    def __str__(self):
        return f"Заявка №{self.entry_id} — {self.get_new_status_display()}"
