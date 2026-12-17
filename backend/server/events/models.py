from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction


class Sport(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)

    class Meta:
        verbose_name = "вид спорта"
        verbose_name_plural = "виды спорта"

    def __str__(self):
        return self.name


class Venue(models.Model):
    name = models.CharField("Название", max_length=150)
    address = models.CharField("Адрес", max_length=255)

    class Meta:
        verbose_name = "площадка"
        verbose_name_plural = "площадки"
        constraints = [
            models.UniqueConstraint(
                fields=["name", "address"],
                name="unique_venue_name_address",
            ),
        ]

    def __str__(self):
        return f"{self.name}, {self.address}"


class Event(models.Model):
    class Format(models.TextChoices):
        INDIVIDUAL = "individual", "Личный"
        TEAM = "team", "Командный"

    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        PUBLISHED = "published", "Опубликовано"
        FINISHED = "finished", "Завершено"

    title = models.CharField("Название", max_length=200)
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="organized_events",
        verbose_name="Организатор",
    )
    sport = models.ForeignKey(
        Sport,
        on_delete=models.PROTECT,
        related_name="events",
        verbose_name="Вид спорта",
    )
    venue = models.ForeignKey(
        Venue,
        on_delete=models.PROTECT,
        related_name="events",
        verbose_name="Площадка",
    )
    format = models.CharField("Формат", max_length=10, choices=Format.choices)
    deadline = models.DateTimeField("Окончание регистрации")
    starts_at = models.DateTimeField("Начало мероприятия")
    capacity = models.PositiveIntegerField("Количество мест")
    status = models.CharField(
        "Статус", max_length=10, choices=Status.choices, default=Status.DRAFT
    )

    class Meta:
        verbose_name = "мероприятие"
        verbose_name_plural = "мероприятия"
        indexes = [
            models.Index(fields=["status", "starts_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(capacity__gt=0),
                name="event_positive_capacity",
                violation_error_message="Количество мест должно быть больше нуля.",
            ),
            models.CheckConstraint(
                condition=models.Q(deadline__lt=models.F("starts_at")),
                name="event_deadline_before_start",
                violation_error_message="Регистрация должна закончиться до старта.",
            ),
        ]

    def clean(self):
        if self.pk is None:
            return
        previous = Event.objects.filter(pk=self.pk).values("format", "status").first()
        if not previous:
            return
        errors = {}
        if previous["status"] == self.Status.FINISHED and self.status != self.Status.FINISHED:
            errors["status"] = "Нельзя повторно открыть завершённое мероприятие."
        if self.entries.exists():
            if self.format != previous["format"]:
                errors["format"] = "Нельзя менять формат мероприятия с заявками."
            if self.status == self.Status.DRAFT:
                errors["status"] = "Мероприятие с заявками нельзя вернуть в черновики."
            if self.capacity is not None and self.capacity < self.approved_count():
                errors["capacity"] = "Мест не может быть меньше, чем одобренных заявок."
        if errors:
            raise ValidationError(errors)

    def approved_count(self):
        return self.entries.filter(status=self.entries.model.Status.APPROVED).count()

    @transaction.atomic
    def save(self, **kwargs):
        self.clean()
        super().save(**kwargs)

    def __str__(self):
        return self.title
