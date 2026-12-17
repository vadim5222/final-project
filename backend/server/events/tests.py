from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from competitions.models import Match, PersonalResult
from entries.models import Entry, EntryLog, Team
from events.models import Event, Sport, Venue
from events.test_data import create_tournament


class EventTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.event = create_tournament()

    def test_event_has_organizer_sport_and_venue(self):
        event = Event.objects.get(pk=self.event.pk)
        self.assertEqual(event.organizer.username, "organizer")
        self.assertEqual(event.sport.name, "Волейбол")
        self.assertEqual(event.venue.name, "Спортзал")

    def test_zero_capacity_is_rejected(self):
        self.event.capacity = 0
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.event.save()

    def test_deadline_must_be_before_start(self):
        for delay in [timedelta(0), timedelta(hours=1)]:
            with self.subTest(delay=delay):
                self.event.deadline = self.event.starts_at + delay
                with self.assertRaises(IntegrityError), transaction.atomic():
                    self.event.save()

    def test_cannot_delete_venue_with_event(self):
        venue = self.event.venue
        with self.assertRaises(ProtectedError):
            venue.delete()
        self.assertTrue(Venue.objects.filter(pk=venue.pk).exists())


class SeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", stdout=StringIO())

    def test_seed_creates_40_records_and_three_roles(self):
        models = [Sport, Venue, Event, Team, Entry, EntryLog, PersonalResult, Match]
        self.assertEqual(sum(model.objects.count() for model in models), 40)
        self.assertEqual(User.objects.filter(groups__name="admin", is_superuser=True).count(), 1)
        self.assertEqual(User.objects.filter(groups__name="organizer").count(), 1)
        self.assertEqual(User.objects.filter(groups__name="participant").count(), 4)

    def test_seed_entry_history(self):
        for entry in Entry.objects.all():
            self.assertLess(entry.created_at, entry.event.deadline)
            self.assertEqual(entry.logs.first().new_status, Entry.Status.PENDING)
            self.assertEqual(entry.logs.last().new_status, entry.status)
            if entry.status == Entry.Status.REJECTED:
                self.assertTrue(entry.logs.last().reason)

    def test_repeat_seed_preserves_data(self):
        event = Event.objects.get(status=Event.Status.DRAFT)
        event.capacity = 12
        event.save()
        output = StringIO()
        call_command("seed", stdout=output)
        self.assertIn("Добавлено предметных записей: 0.", output.getvalue())
        event.refresh_from_db()
        self.assertEqual(event.capacity, 12)
        self.assertEqual(User.objects.count(), 6)
