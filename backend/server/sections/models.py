from datetime import date, datetime, time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, router, transaction
from django.utils import timezone

from accounts.roles import Role


class Sport(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)

    class Meta:
        verbose_name = "вид спорта"
        verbose_name_plural = "виды спорта"
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name


class Venue(models.Model):
    name = models.CharField("Название", max_length=120)
    address = models.CharField("Адрес", max_length=255)

    class Meta:
        verbose_name = "площадка"
        verbose_name_plural = "площадки"
        ordering = ["name", "pk"]

    def __str__(self):
        return f"{self.name} · {self.address}"


class Section(models.Model):
    sport = models.ForeignKey(
        Sport, on_delete=models.PROTECT, related_name="sections", verbose_name="Вид спорта"
    )
    name = models.CharField("Название", max_length=120)
    description = models.TextField("Описание", blank=True)
    is_published = models.BooleanField("Опубликована", default=False)

    class Meta:
        verbose_name = "секция"
        verbose_name_plural = "секции"
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["sport", "name"], name="section_sport_name_unique")
        ]
        indexes = [
            models.Index(fields=["is_published", "name"], name="section_visible_name_idx")
        ]

    def __str__(self):
        return self.name


class TrainingGroupQuerySet(models.QuerySet):
    def with_availability(self):
        from enrollments.models import Enrollment

        return self.annotate(
            approved_total=models.Count(
                "enrollments",
                filter=models.Q(enrollments__status=Enrollment.Status.APPROVED),
                distinct=True,
            )
        )


class TrainingGroup(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Начинающие"
        INTERMEDIATE = "intermediate", "Продолжающие"
        ADVANCED = "advanced", "Продвинутые"

    objects = TrainingGroupQuerySet.as_manager()

    section = models.ForeignKey(
        Section, on_delete=models.PROTECT, related_name="groups", verbose_name="Секция"
    )
    venue = models.ForeignKey(
        Venue, on_delete=models.PROTECT, related_name="groups", verbose_name="Площадка"
    )
    coach = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="training_groups",
        limit_choices_to={"groups__name": Role.COACH, "is_active": True},
        verbose_name="Тренер",
    )
    name = models.CharField("Название", max_length=120)
    level = models.CharField("Уровень", max_length=12, choices=Level.choices)
    capacity = models.PositiveIntegerField(
        "Вместимость", validators=[MinValueValidator(1)]
    )
    starts_on = models.DateField("Начало сезона")
    ends_on = models.DateField("Конец сезона")
    enrollment_deadline = models.DateTimeField("Срок набора")
    is_open = models.BooleanField("Набор открыт", default=False)

    class Meta:
        verbose_name = "тренировочная группа"
        verbose_name_plural = "тренировочные группы"
        ordering = ["starts_on", "name", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["section", "name", "starts_on"], name="group_section_name_start_unique"
            ),
            models.CheckConstraint(condition=models.Q(capacity__gt=0), name="group_capacity_positive"),
            models.CheckConstraint(
                condition=models.Q(ends_on__gte=models.F("starts_on")), name="group_season_dates_order"
            ),
        ]
        indexes = [models.Index(fields=["section", "level"], name="group_section_level_idx")]

    def confirmed_count(self):
        from enrollments.models import Enrollment

        return self.enrollments.filter(status=Enrollment.Status.APPROVED).count() if self.pk else 0

    @property
    def spots_available(self):
        approved = getattr(self, "approved_total", None)
        if approved is None:
            approved = self.confirmed_count()
        return max(0, self.capacity - approved)

    def clean(self):
        errors = {}
        if self.coach_id and not get_user_model().objects.filter(
            pk=self.coach_id, is_active=True, groups__name=Role.COACH
        ).exists():
            errors["coach"] = "Назначьте действующего пользователя с ролью тренера."
        if isinstance(self.starts_on, date) and isinstance(self.ends_on, date):
            if self.ends_on < self.starts_on:
                errors["ends_on"] = "Конец сезона не может предшествовать его началу."
        if isinstance(self.enrollment_deadline, datetime) and isinstance(self.starts_on, date):
            deadline = self.enrollment_deadline
            if timezone.is_naive(deadline):
                errors["enrollment_deadline"] = "Укажите время набора с часовым поясом."
            elif timezone.localdate(deadline, timezone.get_default_timezone()) >= self.starts_on:
                errors["enrollment_deadline"] = "Набор должен закончиться до даты начала сезона."
        if isinstance(self.capacity, int) and self.capacity > 0 and self.capacity < self.confirmed_count():
            errors["capacity"] = ValidationError(
                "Вместимость меньше числа подтверждённых заявок.", code="capacity_below_confirmed"
            )
        if errors:
            raise ValidationError(errors)

    def save(self, *, using=None, update_fields=None, **kwargs):
        using = using or router.db_for_write(type(self), instance=self)
        with transaction.atomic(using=using):
            self.full_clean(validate_unique=False, validate_constraints=False)
            super().save(using=using, update_fields=update_fields, **kwargs)

    def __str__(self):
        return f"{self.section} · {self.name} ({self.starts_on:%d.%m.%Y})"


class ScheduleSlot(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 1, "Понедельник"
        TUESDAY = 2, "Вторник"
        WEDNESDAY = 3, "Среда"
        THURSDAY = 4, "Четверг"
        FRIDAY = 5, "Пятница"
        SATURDAY = 6, "Суббота"
        SUNDAY = 7, "Воскресенье"

    group = models.ForeignKey(
        TrainingGroup, on_delete=models.CASCADE, related_name="slots", verbose_name="Группа"
    )
    weekday = models.PositiveSmallIntegerField("День недели", choices=Weekday.choices)
    starts_at = models.TimeField("Начало тренировки")
    ends_at = models.TimeField("Конец тренировки")

    class Meta:
        verbose_name = "тренировка в расписании"
        verbose_name_plural = "расписание тренировок"
        ordering = ["weekday", "starts_at", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["group", "weekday", "starts_at"], name="slot_group_day_start_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(weekday__range=(1, 7)), name="slot_weekday_in_range"
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="slot_time_order"
            ),
        ]

    def clean(self):
        if isinstance(self.starts_at, time) and isinstance(self.ends_at, time):
            if self.ends_at <= self.starts_at:
                raise ValidationError({"ends_at": "Окончание тренировки должно быть позже начала."})

    def __str__(self):
        return f"{self.get_weekday_display()} · {self.starts_at:%H:%M}–{self.ends_at:%H:%M}"
