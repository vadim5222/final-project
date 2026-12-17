from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from entries.models import Entry, Team
from events.management.commands.seed import create_entry, create_event
from events.models import Event, Sport, Venue


class Command(BaseCommand):
    help = "Подготовить открытый старт и два протокола для демонстрации задания 16."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed", stdout=StringIO())
        owner = User.objects.get(username="demo_organizer")
        anna = User.objects.get(username="demo_anna")
        ilya = User.objects.get(username="demo_ilya")
        stadium = Venue.objects.get(name="Стадион «Юность»", address="ул. Мира, 1")
        hall = Venue.objects.get(name="Спортзал «Арена»", address="ул. Лесная, 4")
        running = Sport.objects.get(name="Бег")
        volleyball = Sport.objects.get(name="Волейбол")

        opened, _ = create_event(
            owner, "Весенний кросс", running, stadium, Event.Format.INDIVIDUAL,
            Event.Status.PUBLISHED, days=14, capacity=2,
        )
        race, new_race = create_event(
            owner, "Финал на 800 м", running, stadium, Event.Format.INDIVIDUAL,
            Event.Status.PUBLISHED, days=-2, capacity=2,
        )
        cup, new_cup = create_event(
            owner, "Финал лиги", volleyball, hall, Event.Format.TEAM,
            Event.Status.PUBLISHED, days=-1, capacity=2,
        )
        for user, team in [(anna, "Темп"), (ilya, "Волна")]:
            if new_race:
                create_entry(race, user, Entry.Status.APPROVED)
            if new_cup:
                create_entry(cup, user, Entry.Status.APPROVED, Team.objects.get(name=team))
        for event in (opened, race, cup):
            self.stdout.write(f"{event.title} — /events/{event.pk}")
