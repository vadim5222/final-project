from django.core.exceptions import ValidationError
from django.db import models, transaction

from entries.models import Entry
from events.models import Event


class ResultQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Изменяйте результаты по одному с проверкой протокола.")

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError("Добавляйте результаты по одному с проверкой протокола.")

    def delete(self):
        with transaction.atomic():
            if self.filter(**{self.model.event_status_path: Event.Status.FINISHED}).exists():
                raise ValidationError("Опубликованный протокол нельзя удалять.")
            return super().delete()

    delete.queryset_only = True


class Result(models.Model):
    objects = ResultQuerySet.as_manager()

    class Meta:
        abstract = True

    def is_published(self):
        if self.pk is None:
            return False
        return type(self).objects.filter(
            pk=self.pk, **{self.event_status_path: Event.Status.FINISHED}
        ).exists()

    def clean(self):
        if self.is_published():
            raise ValidationError("Опубликованный протокол нельзя изменять.")

    @transaction.atomic
    def save(self, **kwargs):
        self.clean()
        super().save(**kwargs)

    @transaction.atomic
    def delete(self, **kwargs):
        if self.is_published():
            raise ValidationError("Опубликованный протокол нельзя удалять.")
        return super().delete(**kwargs)


class PersonalResult(Result):
    event_status_path = "entry__event__status"
    entry = models.OneToOneField(
        Entry,
        on_delete=models.PROTECT,
        related_name="personal_result",
        verbose_name="Заявка",
        limit_choices_to={
            "status": Entry.Status.APPROVED,
            "event__format": Event.Format.INDIVIDUAL,
        },
    )
    place = models.PositiveIntegerField("Место")
    performance = models.CharField("Показатель", max_length=100)

    class Meta:
        verbose_name = "личный результат"
        verbose_name_plural = "личные результаты"
        ordering = ["place"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(place__gt=0),
                name="personal_result_positive_place",
                violation_error_message="Место должно быть больше нуля.",
            ),
        ]

    def clean(self):
        super().clean()
        entry = Entry.objects.select_related("event").filter(pk=self.entry_id).first()
        if not entry:
            return
        event = entry.event
        if event.status == Event.Status.FINISHED:
            raise ValidationError({"entry": "Результаты мероприятия уже опубликованы."})
        if event.format != Event.Format.INDIVIDUAL or entry.status != Entry.Status.APPROVED:
            raise ValidationError({"entry": "Нужна одобренная заявка на личный старт."})
        same_place = PersonalResult.objects.filter(entry__event=event, place=self.place)
        if same_place.exclude(pk=self.pk).exists():
            raise ValidationError({"place": "Это место уже занято в данном старте."})

    def __str__(self):
        return f"{self.entry} — {self.place} место"


class Match(Result):
    event_status_path = "home_entry__event__status"
    APPROVED_TEAM_ENTRIES = {
        "status": Entry.Status.APPROVED,
        "event__format": Event.Format.TEAM,
    }

    home_entry = models.ForeignKey(
        Entry,
        on_delete=models.PROTECT,
        related_name="home_matches",
        verbose_name="Заявка хозяев",
        limit_choices_to=APPROVED_TEAM_ENTRIES,
    )
    away_entry = models.ForeignKey(
        Entry,
        on_delete=models.PROTECT,
        related_name="away_matches",
        verbose_name="Заявка гостей",
        limit_choices_to=APPROVED_TEAM_ENTRIES,
    )
    home_score = models.PositiveIntegerField("Счёт хозяев")
    away_score = models.PositiveIntegerField("Счёт гостей")

    class Meta:
        verbose_name = "матч"
        verbose_name_plural = "матчи"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(home_entry=models.F("away_entry")),
                name="match_different_entries",
                violation_error_message="Команда не может играть сама с собой.",
            ),
        ]

    def clean(self):
        super().clean()
        entries = Entry.objects.select_related("event").in_bulk(
            [self.home_entry_id, self.away_entry_id]
        )
        home, away = entries.get(self.home_entry_id), entries.get(self.away_entry_id)
        if not home or not away:
            return

        if home.event_id != away.event_id:
            raise ValidationError("Обе команды должны участвовать в одном турнире.")
        if home.event.status == Event.Status.FINISHED:
            raise ValidationError("Результаты турнира уже опубликованы.")
        if home.event.format != Event.Format.TEAM or any(
            entry.status != Entry.Status.APPROVED for entry in (home, away)
        ):
            raise ValidationError("Для матча нужны две одобренные командные заявки.")

    def __str__(self):
        score = f"{self.home_score}:{self.away_score}"
        return f"{self.home_entry.team} {score} {self.away_entry.team}"


class BracketGame(models.Model):
    """Место в сетке. Результат по-прежнему хранится в общем протоколе."""

    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name="bracket")
    round_number = models.PositiveIntegerField()
    position = models.PositiveIntegerField()
    home = models.ForeignKey(Entry, null=True, on_delete=models.PROTECT, related_name="+")
    away = models.ForeignKey(Entry, null=True, on_delete=models.PROTECT, related_name="+")
    match = models.OneToOneField(Match, null=True, on_delete=models.PROTECT, related_name="game")

    class Meta:
        ordering = ["round_number", "position"]
        constraints = [
            models.UniqueConstraint(fields=["event", "round_number", "position"], name="unique_game_slot"),
        ]

    @property
    def bye(self):
        return self.round_number == 1 and self.away_id is None

    @property
    def winner(self):
        if self.bye:
            return self.home
        if self.match_id:
            return self.home if self.match.home_score > self.match.away_score else self.away
        return None
