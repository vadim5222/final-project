import os
import secrets
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.roles import Role, has_role
from enrollments.models import Enrollment, EnrollmentLog
from sections.models import ScheduleSlot, Section, Sport, TrainingGroup, Venue


VENUES = [
    ("Бассейн «Волна»", "ул. Мира, 10"),
    ("Спортзал «Юность»", "ул. Ленина, 42"),
    ("Центр «Атлет»", "просп. Строителей, 18"),
    ("Корт «Сетка»", "ул. Гагарина, 7"),
]

# Вид спорта, площадка, название секции, описание
SECTIONS = [
    ("Плавание", 0, "Школа плавания", "Техника плавания и дыхания в бассейне."),
    ("Волейбол", 1, "Волейбол в зале", "Подача, приём и командная игра."),
    ("ОФП", 2, "Общая физическая подготовка", "Упражнения на силу, выносливость и координацию."),
    ("Теннис", 3, "Большой теннис", "Удары с отскока, подача и игра у сетки."),
    ("ОФП", 1, "Функциональные тренировки", "Тренировки с собственным весом и эспандерами."),
    ("Волейбол", 1, "Волейбольный практикум", "Черновик программы для продолжающих."),
]

ACCOUNTS = [
    ("admin", "Администратор", Role.ADMIN),
    ("elena", "Елена", Role.COACH),
    ("ilya", "Илья", Role.COACH),
    ("anna", "Анна", Role.PARTICIPANT),
    ("maksim", "Максим", Role.PARTICIPANT),
    ("daria", "Дарья", Role.PARTICIPANT),
    ("oleg", "Олег", Role.PARTICIPANT),
]

GROUPS = [
    ("Вечерняя", TrainingGroup.Level.BEGINNER, (2, 4), time(18), time(19)),
    ("Утренняя", TrainingGroup.Level.INTERMEDIATE, (1, 6), time(9), time(10)),
]

STATUS = Enrollment.Status
APPLICATIONS = {
    0: [("anna", STATUS.APPROVED), ("maksim", STATUS.PENDING)],
    1: [("daria", STATUS.PENDING), ("oleg", STATUS.PENDING)],
    2: [("maksim", STATUS.APPROVED), ("oleg", STATUS.REJECTED), ("daria", STATUS.CANCELLED)],
    3: [("anna", STATUS.PENDING), ("oleg", STATUS.APPROVED)],
    4: [("daria", STATUS.APPROVED), ("maksim", STATUS.PENDING)],
}


class Command(BaseCommand):
    help = "Наполняет каталог, расписание и заявки демонстрационными данными."

    def handle(self, *args, **options):
        created_users = []
        with transaction.atomic():
            users = {
                key: self.demo_user(key, name, role, created_users)
                for key, name, role in ACCOUNTS
            }
            venues = [Venue.objects.get_or_create(name=name, address=address)[0] for name, address in VENUES]
            today = timezone.localdate()
            season_start = today + timedelta(days=42)
            future_deadline = timezone.make_aware(datetime.combine(today + timedelta(days=28), time(20)))
            past_deadline = timezone.make_aware(datetime.combine(today - timedelta(days=1), time(20)))

            for section_number, (sport_name, venue_number, name, description) in enumerate(SECTIONS):
                sport, _ = Sport.objects.get_or_create(name=sport_name)
                section, _ = Section.objects.get_or_create(
                    sport=sport, name=name,
                    defaults={"description": description, "is_published": section_number != 5},
                )
                for slot_number, (group_name, level, weekdays, starts, ends) in enumerate(GROUPS):
                    group_number = section_number * len(GROUPS) + slot_number
                    group = section.groups.filter(name=group_name).first()
                    if group is not None:
                        continue

                    coach = users["elena" if section_number % 2 == 0 else "ilya"]
                    group = TrainingGroup.objects.create(
                        section=section, venue=venues[venue_number], coach=coach, name=group_name,
                        level=level, capacity=1 if group_number < 2 else 12,
                        starts_on=season_start, ends_on=season_start + timedelta(days=90),
                        enrollment_deadline=past_deadline if group_number == 7 else future_deadline,
                        is_open=group_number != 6,
                    )
                    ScheduleSlot.objects.bulk_create(
                        ScheduleSlot(group=group, weekday=day, starts_at=starts, ends_at=ends)
                        for day in weekdays
                    )
                    self.create_enrollments(group, coach, users, APPLICATIONS.get(group_number, ()))

        for username, generated_password in created_users:
            self.stdout.write(
                f"{username}: {generated_password}" if generated_password else f"{username}: пароль из окружения"
            )
        models = [Sport, Venue, Section, TrainingGroup, ScheduleSlot, Enrollment, EnrollmentLog]
        counts = ", ".join(f"{model.__name__}={model.objects.count()}" for model in models)
        self.stdout.write(self.style.SUCCESS(counts))

    def demo_user(self, key, name, role, created_users):
        username = f"forma_demo_{key}"
        group, _ = Group.objects.get_or_create(name=role)
        user_model = get_user_model()
        user = user_model.objects.filter(username=username).first()
        is_admin = role == Role.ADMIN
        if user is not None:
            if not has_role(user, role) or is_admin != user.is_superuser or is_admin != user.is_staff:
                raise CommandError(f"Имя {username} занято учётной записью с другими правами.")
            return user

        configured_password = os.getenv(f"SEED_{role.upper()}_PASSWORD")
        generated_password = None if configured_password else secrets.token_urlsafe(18)
        user = user_model.objects.create_user(
            username=username, first_name=name, password=configured_password or generated_password,
            is_staff=is_admin, is_superuser=is_admin,
        )
        user.groups.add(group)
        created_users.append((username, generated_password))
        return user

    def create_enrollments(self, group, coach, users, applications):
        enrollments = [
            (Enrollment.objects.create(group=group, participant=users[key]), status)
            for key, status in applications
        ]
        for enrollment, status in enrollments:
            if status == STATUS.PENDING:
                continue
            enrollment.status = status
            actor = enrollment.participant if status == STATUS.CANCELLED else coach
            reason = "Рекомендована группа для начинающих." if status == STATUS.REJECTED else ""
            enrollment.save(actor=actor, reason=reason, update_fields=["status"])
