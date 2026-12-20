from django.conf import settings
from django.db import models

from sections.models import Section, TrainingGroup


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    section = models.ForeignKey(Section, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "section"], name="favorite_user_section_unique"),
        ]


class TrainingChange(models.Model):
    group = models.ForeignKey(TrainingGroup, related_name="training_changes", on_delete=models.CASCADE)
    original_date = models.DateField()
    original_start = models.TimeField()
    original_end = models.TimeField()
    date = models.DateField()
    starts_at = models.TimeField()
    ends_at = models.TimeField()
    cancelled = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["group", "original_date", "original_start"], name="training_original_time_unique",
            ),
        ]

    @property
    def key(self):
        return f"{self.original_date.isoformat()}T{self.original_start.isoformat()}"


class Attendance(models.Model):
    training = models.ForeignKey(TrainingChange, on_delete=models.CASCADE)
    enrollment = models.ForeignKey("enrollments.Enrollment", on_delete=models.CASCADE)
    present = models.BooleanField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["training", "enrollment"], name="attendance_training_enrollment_unique"),
        ]


class TrainingNotice(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.CharField(max_length=350)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["user", "-created_at"])]
