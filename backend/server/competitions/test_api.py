from datetime import timedelta

from django.utils import timezone

from entries.models import Entry, Team
from events.models import Event
from server.api_test import ApiCase

from .models import Match, PersonalResult


class ProtocolTests(ApiCase):
    def prepare(self, team=False):
        self.event.format = Event.Format.TEAM if team else Event.Format.INDIVIDUAL
        self.event.capacity = 2
        self.event.save()
        for user in [self.anna, self.ilya]:
            data = {}
            if team:
                data["team_id"] = Team.objects.create(name=user.username, captain=user).pk
            entry_url = self.apply_for_event(user, **data)
            self.request_api(self.owner, "post", entry_url + "approve/", {})
        self.first, self.second = Entry.objects.order_by("pk")
        self.result = f"/api/entries/{self.first.pk}/result/"
        self.other_result = f"/api/entries/{self.second.pk}/result/"
        self.performance = {"place": 1, "performance": "00:21:05"}

    def start(self):
        self.event.starts_at = timezone.now() - timedelta(hours=1)
        self.event.deadline = self.event.starts_at - timedelta(days=1)
        self.event.save()

    def test_personal_results_visibility_completion_and_freeze(self):
        self.prepare()
        self.request_api(self.owner, "put", self.result, self.performance, 409)
        self.start()
        self.request_api(self.other_owner, "put", self.result, self.performance, 403)
        self.request_api(self.anna, "put", self.result, self.performance, 403)
        self.request_api(self.owner, "put", self.result, {**self.performance, "place": 0}, 400)
        self.request_api(self.owner, "put", self.result, self.performance, 201)
        self.request_api(self.owner, "put", self.result, self.performance)
        self.assertEqual(PersonalResult.objects.count(), 1)
        conflict = self.request_api(self.owner, "put", self.other_result, self.performance, 409)
        self.assertEqual(conflict["code"], "place_taken")
        self.request_api(self.other_owner, "post", self.url + "finish/", {}, 403)
        failure = self.request_api(self.owner, "post", self.url + "finish/", {}, 409)
        self.assertEqual(failure["code"], "incomplete_protocol")
        self.request_api(self.owner, "get", self.url + "results/")
        self.request_api(None, "get", self.url + "results/", expected=404)
        self.request_api(self.other_owner, "get", self.url + "results/", expected=404)
        self.request_api(self.admin, "put", self.other_result, {"place": 2, "performance": "00:22:40"}, 201)
        self.request_api(self.owner, "post", self.url + "finish/", {})
        result = self.request_api(None, "get", self.url + "results/")
        self.assertEqual([row["name"] for row in result["results"]], ["anna", "ilya"])
        self.request_api(self.owner, "put", self.result, self.performance, 409)
        self.request_api(self.owner, "post", self.url + "finish/", {}, 409)

    def test_rejected_competitor_has_no_result(self):
        url = self.apply_for_event(self.anna)
        self.request_api(self.owner, "post", url + "reject/", {"reason": "Нет допуска"})
        self.start()
        result = self.request_api(self.owner, "put", url + "result/", {"place": 1, "performance": "5"}, 409)
        self.assertEqual(result["code"], "not_approved")
        self.request_api(self.owner, "post", self.url + "finish/", {}, 409)
        self.assertFalse(PersonalResult.objects.exists())

    def test_team_match_pair_scoring_and_publication(self):
        self.prepare(team=True)
        self.start()
        self.request_api(self.owner, "put", self.result, self.performance, 400)
        match = {
            "home_entry_id": self.first.pk, "away_entry_id": self.second.pk,
            "home_score": 2, "away_score": 1,
        }
        url = self.url + "matches/"
        for change in ({"home_score": -1}, {"away_entry_id": self.first.pk}, {"away_entry_id": 999}):
            self.request_api(self.owner, "post", url, {**match, **change}, 400)
        self.request_api(self.other_owner, "post", url, match, 403)
        self.request_api(self.owner, "post", self.url + "finish/", {}, 409)
        result = self.request_api(self.owner, "post", url, match, 201)
        detail = f"/api/matches/{result['id']}/"
        self.request_api(self.owner, "patch", detail, {"home_entry_id": self.second.pk}, 400)
        self.request_api(self.other_owner, "patch", detail, {"away_score": 0}, 403)
        self.request_api(self.owner, "patch", detail, {"away_score": 0})
        self.request_api(self.admin, "post", self.url + "finish/", {})
        protocol = self.request_api(None, "get", self.url + "results/")
        self.assertEqual(protocol["results"][0]["home"], "anna")
        self.assertEqual(protocol["results"][0]["away_score"], 0)
        self.request_api(self.admin, "patch", detail, {"away_score": 2}, 409)
        self.assertEqual(Match.objects.get().away_score, 0)
