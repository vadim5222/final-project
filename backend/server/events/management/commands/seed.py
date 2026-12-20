import os
from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from competitions.models import Match, PersonalResult
from entries.models import Entry, EntryLog, Team
from events.models import Event, Sport, Venue


def create_user(username, role):
    group, _ = Group.objects.get_or_create(name=role)
    user, created = User.objects.get_or_create(
        username=username,
        defaults={"date_joined": timezone.now() - timedelta(days=30)},
    )
    if created:
        user.is_staff = user.is_superuser = role == "admin"
        user.set_password(os.getenv(f"SEED_{role.upper()}_PASSWORD") or None)
        user.save()
        user.groups.add(group)
    elif not user.groups.filter(pk=group.pk).exists():
        raise CommandError(f"Имя {username} уже занято пользователем с другой ролью.")
    return user


def create_team(name, captain):
    team, _ = Team.objects.get_or_create(name=name, defaults={"captain": captain})
    if team.captain_id != captain.pk:
        raise CommandError(f"У команды «{name}» уже есть другой капитан.")
    return team


def create_event(organizer, title, sport, venue, event_format, status, days, capacity):
    starts_at = timezone.localtime().replace(hour=10, minute=0, second=0, microsecond=0)
    starts_at += timedelta(days=days)
    event, created = Event.objects.get_or_create(
        organizer=organizer,
        title=title,
        defaults={
            "sport": sport,
            "venue": venue,
            "format": event_format,
            "status": status,
            "capacity": capacity,
            "starts_at": starts_at,
            "deadline": starts_at - timedelta(days=1),
        },
    )
    return event, created


def create_entry(event, applicant, status, team=None, reason=""):
    submitted = min(event.deadline, timezone.now()) - timedelta(days=2)
    entry, created = Entry.objects.get_or_create(
        event=event,
        applicant=applicant,
        defaults={"team": team, "created_at": submitted},
    )
    if not created:
        return entry

    entry.full_clean()
    if status != Entry.Status.PENDING:
        entry.status = status
        actor = applicant if status == Entry.Status.WITHDRAWN else event.organizer
        entry.save(
            actor=actor,
            reason=reason,
            changed_at=submitted + timedelta(hours=2),
            update_fields=["status"],
        )
    return entry


class Command(BaseCommand):
    help = "Добавить 40 тестовых записей и пользователей трёх ролей."

    @transaction.atomic
    def handle(self, *args, **options):
        models = (Sport, Venue, Event, Team, Entry, EntryLog, PersonalResult, Match)
        before = sum(model.objects.count() for model in models)

        create_user("demo_admin", "admin")
        organizer = create_user("demo_organizer", "organizer")
        anna = create_user("demo_anna", "participant")
        ilya = create_user("demo_ilya", "participant")
        oleg = create_user("demo_oleg", "participant")
        maria = create_user("demo_maria", "participant")

        running, _ = Sport.objects.get_or_create(name="Бег")
        volleyball, _ = Sport.objects.get_or_create(name="Волейбол")
        # Условные точки демонстрационных площадок в Химках и Москве.
        stadium, _ = Venue.objects.get_or_create(
            name="Стадион «Юность»", address="ул. Мира, 1",
            defaults={"latitude": 55.9520923, "longitude": 37.3273799},
        )
        hall, _ = Venue.objects.get_or_create(
            name="Спортзал «Арена»", address="ул. Лесная, 4",
            defaults={"latitude": 55.5430422, "longitude": 37.2021108},
        )
        temp = create_team("Темп", anna)
        volna = create_team("Волна", ilya)

        race, new_race = create_event(
            organizer, "Забег на 5 км", running, stadium,
            Event.Format.INDIVIDUAL, Event.Status.PUBLISHED, days=-10, capacity=30,
        )
        first = create_entry(race, anna, Entry.Status.APPROVED)
        second = create_entry(race, ilya, Entry.Status.APPROVED)
        PersonalResult.objects.get_or_create(
            entry=first, defaults={"place": 1, "performance": "00:21:05"}
        )
        PersonalResult.objects.get_or_create(
            entry=second, defaults={"place": 2, "performance": "00:22:40"}
        )
        if new_race:
            race.status = Event.Status.FINISHED
            race.save(update_fields=["status"])

        cup, new_cup = create_event(
            organizer, "Кубок техникума по волейболу", volleyball, hall,
            Event.Format.TEAM, Event.Status.PUBLISHED, days=-5, capacity=2,
        )
        home = create_entry(cup, anna, Entry.Status.APPROVED, team=temp)
        away = create_entry(cup, ilya, Entry.Status.APPROVED, team=volna)
        Match.objects.get_or_create(
            home_entry=home, away_entry=away, defaults={"home_score": 2, "away_score": 0}
        )
        if new_cup:
            cup.status = Event.Status.FINISHED
            cup.save(update_fields=["status"])

        qualifier, _ = create_event(
            organizer, "Отборочный забег на 1000 м", running, stadium,
            Event.Format.INDIVIDUAL, Event.Status.PUBLISHED, days=5, capacity=2,
        )
        create_entry(qualifier, anna, Entry.Status.APPROVED)
        create_entry(qualifier, ilya, Entry.Status.PENDING)
        create_entry(qualifier, oleg, Entry.Status.REJECTED, reason="Не подтверждён статус студента.")
        create_entry(qualifier, maria, Entry.Status.WITHDRAWN)

        tournament, _ = create_event(
            organizer, "Турнир первокурсников по волейболу", volleyball, hall,
            Event.Format.TEAM, Event.Status.PUBLISHED, days=10, capacity=4,
        )
        create_entry(tournament, ilya, Entry.Status.APPROVED, team=volna)
        create_event(
            organizer, "Эстафета 4 × 100 м", running, stadium,
            Event.Format.TEAM, Event.Status.DRAFT, days=20, capacity=8,
        )

        added = sum(model.objects.count() for model in models) - before
        self.stdout.write(self.style.SUCCESS(f"Добавлено предметных записей: {added}."))
