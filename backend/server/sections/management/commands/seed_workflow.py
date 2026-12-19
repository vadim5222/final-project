from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from enrollments.models import Enrollment
from sections.models import ScheduleSlot, Section, Sport, TrainingGroup, Venue


SECTION_NAME = "Плавание · демонстрационный набор"
GROUP_NAME = "Стартовая группа"


class Command(BaseCommand):
    help = "Добавляет открытую группу с одним местом и ожидающей заявкой для задания № 16."

    def handle(self, *args, **options):
        call_command("seed", stdout=self.stdout)
        now = timezone.now()
        starts_on = timezone.localdate(now) + timedelta(days=21)
        deadline = timezone.make_aware(datetime.combine(starts_on - timedelta(days=3), time(20)))
        users = get_user_model().objects

        with transaction.atomic():
            section, _ = Section.objects.get_or_create(
                sport=Sport.objects.get(name="Плавание"), name=SECTION_NAME,
                defaults={
                    "description": "Группа для начинающих с одним свободным местом.",
                    "is_published": True,
                },
            )
            group = section.groups.filter(name=GROUP_NAME, enrollment_deadline__gt=now).first()
            if group is None:
                group = section.groups.create(
                    name=GROUP_NAME, coach=users.get(username="forma_demo_elena"),
                    venue=Venue.objects.get(name="Бассейн «Волна»", address="ул. Мира, 10"),
                    level=TrainingGroup.Level.BEGINNER, capacity=1, starts_on=starts_on,
                    ends_on=starts_on + timedelta(days=60), enrollment_deadline=deadline, is_open=True,
                )
                ScheduleSlot.objects.bulk_create([
                    ScheduleSlot(group=group, weekday=2, starts_at=time(17), ends_at=time(18)),
                    ScheduleSlot(group=group, weekday=4, starts_at=time(17), ends_at=time(18)),
                ])
                Enrollment.objects.create(group=group, participant=users.get(username="forma_demo_maksim"))

        self.stdout.write(self.style.SUCCESS(f"{SECTION_NAME} — /sections/{section.pk}, группа № {group.pk}"))
