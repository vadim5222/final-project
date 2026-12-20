from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models, router, transaction
from django.utils import timezone

from accounts.roles import Role, has_role
from sections.models import TrainingGroup

from .feature_models import Attendance, Favorite, TrainingChange, TrainingNotice  # noqa: F401


class FamilyMember(models.Model):
    parent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["name", "pk"]


class EnrollmentStatus(models.TextChoices):
    PENDING = "pending", "На рассмотрении"
    APPROVED = "approved", "Подтверждена"
    REJECTED = "rejected", "Отклонена"
    CANCELLED = "cancelled", "Отменена"


class EnrollmentQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Изменяйте заявку через Enrollment.save() для записи истории.")

    def bulk_create(self, objs, *args, **kwargs):
        raise ValidationError("Создавайте заявки по одной для записи истории.")


class Enrollment(models.Model):
    Status = EnrollmentStatus
    objects = EnrollmentQuerySet.as_manager()

    group = models.ForeignKey(
        TrainingGroup, on_delete=models.PROTECT, related_name="enrollments", verbose_name="Группа"
    )
    participant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="enrollments",
        verbose_name="Участник",
    )
    family_member = models.ForeignKey(FamilyMember, null=True, blank=True, on_delete=models.PROTECT)
    status = models.CharField(
        "Статус", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField("Дата подачи", auto_now_add=True)

    class Meta:
        verbose_name = "заявка"
        verbose_name_plural = "заявки"
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["group", "participant"], condition=models.Q(family_member__isnull=True),
                name="enrollment_group_self_unique",
            ),
            models.UniqueConstraint(fields=["group", "family_member"], name="enrollment_group_child_unique"),
            models.CheckConstraint(
                condition=models.Q(status__in=EnrollmentStatus.values), name="enrollment_status_valid"
            ),
        ]
        indexes = [models.Index(fields=["group", "status"], name="enrollment_group_status_idx")]

    def __str__(self):
        return f"{self.participant} · {self.group}"

    def _validate_transition(self, group, previous_status, actor, reason, now):
        status = self.Status
        allowed = {
            None: {status.PENDING},
            status.PENDING: {status.APPROVED, status.REJECTED, status.CANCELLED},
            status.APPROVED: {status.CANCELLED},
        }
        if self.status not in allowed.get(previous_status, ()):
            raise ValidationError("Этот переход статуса недопустим.", code="invalid_transition")

        if self.status == status.REJECTED and not reason:
            raise ValidationError({"reason": "Укажите причину отказа."})
        if self.status != status.REJECTED and reason:
            raise ValidationError({"reason": "Причина указывается при отклонении заявки."})

        if previous_status is None or self.status == status.CANCELLED:
            permitted = getattr(actor, "pk", None) == self.participant_id and has_role(actor, Role.PARTICIPANT)
        else:
            permitted = getattr(actor, "pk", None) == group.coach_id and has_role(actor, Role.COACH)
        if not permitted:
            raise ValidationError("У пользователя нет права выполнить это действие.", code="permission_denied")

        if previous_status is None:
            if self.family_member_id and self.family_member.parent_id != self.participant_id:
                raise ValidationError({"family_member": "Выберите ребёнка из своего кабинета."})
            if not group.section.is_published or not group.is_open or now >= group.enrollment_deadline:
                raise ValidationError("Приём заявок в эту группу закрыт.", code="intake_closed")
        elif timezone.localdate(now, timezone.get_default_timezone()) >= group.starts_on:
            raise ValidationError("Сезон уже начался.", code="season_started")

        if self.status in {status.PENDING, status.APPROVED} and group.spots_available == 0:
            raise ValidationError("В группе больше нет свободных мест.", code="group_full")

    def save(self, *, actor=None, reason="", using=None, update_fields=None, **kwargs):
        """Изменить заявку и записать переход в одной транзакции."""
        using = using or router.db_for_write(type(self), instance=self)
        if update_fields is not None:
            update_fields = frozenset(update_fields)
            if not update_fields:
                return

        with transaction.atomic(using=using):
            previous = None
            if self.pk is not None:
                previous = type(self).objects.using(using).select_for_update().filter(pk=self.pk).first()
            if previous is not None:
                if (self.group_id, self.participant_id, self.family_member_id, self.created_at) != (
                    previous.group_id, previous.participant_id, previous.family_member_id, previous.created_at
                ):
                    raise ValidationError("Группа, участник и дата подачи зафиксированы в заявке.")
                if update_fields is not None and "status" not in update_fields:
                    return super().save(using=using, update_fields=update_fields, **kwargs)

            old_status = previous.status if previous is not None else None
            reason = reason.strip()
            if old_status == self.status:
                if reason:
                    raise ValidationError({"reason": "Причина указывается при отклонении заявки."})
                return super().save(using=using, update_fields=update_fields, **kwargs)

            group = (
                TrainingGroup.objects.using(using).select_for_update().select_related("section")
                .filter(pk=self.group_id).first()
            )
            if group is None:
                raise ValidationError({"group": "Укажите существующую группу."})
            if previous is None and actor is None:
                try:
                    actor = self.participant
                except ObjectDoesNotExist as error:
                    raise ValidationError({"participant": "Укажите участника."}) from error

            now = timezone.now()
            self._validate_transition(group, old_status, actor, reason, now)
            super().save(using=using, update_fields=update_fields, **kwargs)
            EnrollmentLog.objects.using(using).create(
                enrollment=self, actor=actor, from_status=old_status, to_status=self.status,
                reason=reason, created_at=self.created_at if previous is None else now,
            )
            getattr(self, "_prefetched_objects_cache", {}).pop("logs", None)


class EnrollmentLog(models.Model):
    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="logs", verbose_name="Заявка"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="enrollment_changes",
        null=True,
        blank=True,
        verbose_name="Автор изменения",
    )
    from_status = models.CharField(
        "Предыдущий статус", max_length=10, choices=EnrollmentStatus.choices, null=True, blank=True
    )
    to_status = models.CharField("Новый статус", max_length=10, choices=EnrollmentStatus.choices)
    reason = models.TextField("Причина отказа", blank=True)
    created_at = models.DateTimeField("Дата изменения", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "изменение статуса заявки"
        verbose_name_plural = "история заявок"
        ordering = ["created_at", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment"], condition=models.Q(from_status__isnull=True),
                name="enrollment_log_initial_unique",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(to_status=EnrollmentStatus.REJECTED) & ~models.Q(reason="")
                    | ~models.Q(to_status=EnrollmentStatus.REJECTED) & models.Q(reason="")
                ),
                name="enrollment_log_reason_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(from_status__isnull=True, to_status=EnrollmentStatus.PENDING)
                    | models.Q(from_status=EnrollmentStatus.PENDING, to_status__in=[
                        EnrollmentStatus.APPROVED, EnrollmentStatus.REJECTED, EnrollmentStatus.CANCELLED
                    ], from_status__isnull=False)
                    | models.Q(
                        from_status=EnrollmentStatus.APPROVED, to_status=EnrollmentStatus.CANCELLED,
                        from_status__isnull=False,
                    )
                ),
                name="enrollment_log_transition_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["enrollment", "created_at"], name="enrollment_log_time_idx")
        ]

    def __str__(self):
        return f"Заявка №{self.enrollment_id} · {self.get_to_status_display()}"
