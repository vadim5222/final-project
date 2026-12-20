from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone

from entries.models import Team
from events.models import Event
from server.api_test import ApiCase

from .models import Match


class BracketTests(ApiCase):
    def setUp(self):
        self.draw = self.url + "bracket/"

    def prepare(self, count):
        self.event.format = Event.Format.TEAM
        self.event.capacity = count
        self.event.save()
        for i in range(count):
            user = User.objects.create_user(username=f"user_{i}")
            team = Team.objects.create(name=f"Клуб {i}", captain=user)
            entry = self.apply_for_event(user, team_id=team.pk)
            self.request_api(self.owner, "post", entry + "approve/", {})
        self.request_api(self.owner, "post", self.draw, {}, 409)
        self.event.starts_at = timezone.now() - timedelta(hours=1)
        self.event.deadline = self.event.starts_at - timedelta(days=1)
        self.event.save()

    def score(self, game, home, away, expected=200, actor=None):
        return self.request_api(actor or self.owner, "put", self.draw + str(game["id"]) + "/", {
            "home_score": home, "away_score": away,
        }, expected)

    def test_unavailable_draw(self):
        self.request_api(self.owner, "post", self.draw, {}, 400)
        self.prepare(1)
        self.request_api(self.owner, "post", self.draw, {}, 409)

    def test_odd_draw_byes_and_freeze(self):
        self.prepare(5)
        for other in (self.anna, self.other_owner):
            self.request_api(other, "post", self.draw, {}, 403)
        rounds = self.request_api(self.owner, "post", self.draw, {}, 201)
        self.assertEqual([len(games) for games in rounds], [4, 2, 1])
        self.assertEqual(sum(g["bye"] for g in rounds[0]), 3)
        self.assertEqual(rounds[0][1]["winner"], rounds[1][0]["away"])
        self.request_api(self.owner, "post", self.draw, {}, 409)
        self.request_api(None, "get", self.url + "results/", expected=404)
        self.request_api(self.owner, "post", self.url + "matches/", {}, 409)
        self.score(rounds[0][1], 1, 0, 409)
        self.score(rounds[1][0], 1, 0, 409)
        self.score(rounds[0][0], 1, 1, 400)
        self.score(rounds[0][0], 1, 0, 403, self.other_owner)
        rounds = self.score(rounds[0][0], 1, 0)
        self.assertEqual(rounds[1][0]["home"], rounds[0][0]["home"])
        rounds = self.score(rounds[0][0], 0, 1)
        self.assertEqual(rounds[1][0]["home"], rounds[0][0]["away"])
        self.request_api(self.owner, "patch", f"/api/matches/{Match.objects.get().pk}/", {"home_score": 2}, 409)
        rounds = self.score(rounds[1][0], 1, 0)
        self.score(rounds[0][0], 3, 0, 409)
        rounds = self.score(rounds[1][1], 0, 1)
        self.request_api(self.owner, "post", self.url + "finish/", {}, 409)
        rounds = self.score(rounds[2][0], 3, 2, actor=self.admin)
        self.assertEqual(rounds[2][0]["winner"], rounds[1][0]["winner"])
        self.assertEqual(Match.objects.count(), 4)
        self.request_api(self.owner, "post", self.url + "finish/", {})
        self.assertEqual(self.request_api(None, "get", self.url + "results/")["bracket"], rounds)
        self.score(rounds[2][0], 3, 4, 409)

    def test_direct_final_and_manual_mode(self):
        self.prepare(2)
        home, away = self.event.entries.all()
        self.request_api(self.owner, "post", self.url + "matches/", {
            "home_entry_id": home.pk, "away_entry_id": away.pk, "home_score": 2, "away_score": 1,
        }, 201)
        self.request_api(self.owner, "post", self.draw, {}, 409)
        self.assertFalse(self.event.bracket.exists())
