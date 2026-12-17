from django.core.exceptions import ValidationError
from django.db import models

from entries.models import Entry
from events.models import Event


class PersonalResult(models.Model):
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

    def __str__(self):
        return f"{self.entry} — {self.place} место"


class Match(models.Model):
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
        try:
            home = self.home_entry
            away = self.away_entry
        except Entry.DoesNotExist:
            return  

        if home.event_id != away.event_id:
            raise ValidationError("Обе команды должны участвовать в одном турнире.")

    def __str__(self):
        score = f"{self.home_score}:{self.away_score}"
        return f"{self.home_entry.team} {score} {self.away_entry.team}"
