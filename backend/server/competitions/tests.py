from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase

from entries.models import Entry, Team
from events.test_data import create_tournament

from .models import Match


class MatchTests(TestCase):
    def test_team_cannot_play_against_itself(self):
        captain = User.objects.create_user(username="anna")
        team = Team.objects.create(name="Темп", captain=captain)
        entry = Entry.objects.create(
            event=create_tournament(),
            applicant=captain,
            team=team,
            status=Entry.Status.APPROVED,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Match.objects.create(
                home_entry=entry,
                away_entry=entry,
                home_score=2,
                away_score=0,
            )
