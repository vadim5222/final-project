from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from events.test_data import create_tournament

from .models import Entry, Team


class EntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.event = create_tournament()
        cls.captain = User.objects.create_user(username="anna")
        cls.other_user = User.objects.create_user(username="ilya")
        cls.team = Team.objects.create(name="Темп", captain=cls.captain)

    def test_team_has_captain(self):
        team = Team.objects.get(name="Темп")
        self.assertEqual(team.captain, self.captain)
        self.assertEqual(self.captain.teams.get(), team)

    def test_team_name_must_be_unique(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Team.objects.create(name=self.team.name, captain=self.other_user)

    def test_applicant_cannot_apply_twice_for_same_event(self):
        other_team = Team.objects.create(name="Волна", captain=self.captain)
        Entry.objects.create(event=self.event, applicant=self.captain, team=self.team)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Entry.objects.create(event=self.event, applicant=self.captain, team=other_team)

    def test_team_cannot_enter_same_event_twice(self):
        Entry.objects.create(event=self.event, applicant=self.captain, team=self.team)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Entry.objects.create(event=self.event, applicant=self.other_user, team=self.team)

    def test_only_captain_can_apply_for_team(self):
        entry = Entry(event=self.event, applicant=self.captain, team=self.team)
        entry.full_clean()
        entry.applicant = self.other_user
        with self.assertRaises(ValidationError) as error:
            entry.full_clean()
        self.assertIn("team", error.exception.message_dict)
