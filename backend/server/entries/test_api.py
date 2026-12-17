from datetime import timedelta

from django.utils import timezone

from events.models import Event
from server.api_test import ApiCase

from .models import Entry, Team


class EntryApiTests(ApiCase):
    def test_submit_once_and_reject_service_fields(self):
        url = self.url + "entries/"
        self.request_api(None, "post", url, {}, 401)
        self.request_api(self.owner, "post", url, {}, 403)
        for key in ("applicant", "applicant_id", "event", "team", "status", "created_at"):
            self.request_api(self.anna, "post", url, {key: 1}, 400)
        self.apply_for_event(self.anna)
        result = self.request_api(self.anna, "post", url, {}, 409)
        self.assertEqual(result["code"], "duplicate_entry")
        entry = Entry.objects.get()
        self.assertEqual(entry.applicant, self.anna)
        self.assertEqual(entry.logs.get().actor, self.anna)

    def test_own_entries_and_filtered_organizer_queue(self):
        url = self.apply_for_event(self.anna)
        self.apply_for_event(self.ilya)
        self.request_api(self.owner, "post", url + "approve/", {})
        queue = self.url + "entries/"
        self.request_api(self.anna, "get", queue, expected=403)
        self.request_api(self.other_owner, "get", queue, expected=403)
        self.request_api(self.owner, "get", queue + "?status=invalid", expected=400)
        result = self.request_api(self.owner, "get", queue + "?status=pending")
        self.assertEqual([item["applicant"] for item in result["results"]], ["ilya"])
        self.assertEqual(self.request_api(self.admin, "get", queue)["count"], 2)
        mine = self.request_api(self.anna, "get", "/api/entries/")
        self.assertEqual(mine["count"], 1)
        self.assertEqual(mine["results"][0]["status"], "approved")

    def test_approval_owner_limit_and_no_double_decision(self):
        url = self.apply_for_event(self.anna)
        second = self.apply_for_event(self.ilya)
        for user in [self.anna, self.other_owner]:
            self.request_api(user, "post", url + "approve/", {}, 403)
        self.request_api(self.owner, "post", url + "approve/", {"actor": self.admin.pk}, 400)
        approved = self.request_api(self.owner, "post", url + "approve/", {})
        self.assertEqual(approved["available"], 0)
        again = self.request_api(self.owner, "post", url + "approve/", {}, 409)
        self.assertEqual(again["code"], "invalid_transition")
        result = self.request_api(self.admin, "post", second + "approve/", {}, 409)
        self.assertEqual(result["code"], "capacity_reached")
        self.assertEqual(Entry.objects.get(applicant=self.ilya).logs.count(), 1)
        self.assertEqual(Entry.objects.get(applicant=self.anna).logs.count(), 2)

    def test_rejection_reason_and_private_history(self):
        url = self.apply_for_event(self.anna)
        for data in ({}, {"reason": "  "}, {"reason": "test", "status": "approved"}):
            self.request_api(self.owner, "post", url + "reject/", data, 400)
        self.request_api(self.owner, "post", url + "reject/", {"reason": "  Неверный состав  "})
        for user in (self.ilya, self.other_owner):
            self.request_api(user, "get", url + "history/", expected=403)
        for user in (self.anna, self.owner, self.admin):
            logs = self.request_api(user, "get", url + "history/")["results"]
            self.assertEqual([log["new_status"] for log in logs], ["pending", "rejected"])
            self.assertEqual(logs[-1]["reason"], "Неверный состав")
            self.assertEqual(logs[-1]["actor"]["id"], self.owner.pk)

    def test_withdrawal_only_by_author_and_no_resubmission(self):
        url = self.apply_for_event(self.anna)
        self.request_api(self.ilya, "post", url + "withdraw/", {}, 403)
        result = self.request_api(self.anna, "post", url + "withdraw/", {})
        self.assertEqual(result["status"], "withdrawn")
        self.request_api(self.anna, "post", self.url + "entries/", {}, 409)
        self.request_api(self.owner, "post", url + "approve/", {}, 409)

    def test_registration_closed_and_expired_is_computed(self):
        url = self.apply_for_event(self.anna)
        self.event.deadline = timezone.now() - timedelta(days=2)
        self.event.starts_at = timezone.now() - timedelta(days=1)
        self.event.save()
        self.request_api(self.anna, "post", url + "withdraw/", {}, 409)
        self.request_api(self.owner, "post", url + "approve/", {}, 409)
        error = self.request_api(self.ilya, "post", self.url + "entries/", {}, 409)
        self.assertEqual(error["code"], "registration_closed")
        expired = self.request_api(self.anna, "get", "/api/entries/?status=expired")
        self.assertEqual(expired["results"][0]["status"], "expired")
        self.assertEqual(Entry.objects.get().status, "pending")
        self.assertEqual(self.request_api(self.owner, "get", self.url + "entries/?status=pending")["count"], 0)

    def test_team_creation_and_captain_check(self):
        self.request_api(self.anna, "post", "/api/teams/", {"name": "Темп", "captain_id": 5}, 400)
        team = self.request_api(self.anna, "post", "/api/teams/", {"name": "Темп"}, 201)
        self.assertEqual(team["captain_id"], self.anna.pk)
        self.request_api(self.ilya, "post", "/api/teams/", {"name": "Темп"}, 409)
        self.assertEqual(self.request_api(self.ilya, "get", "/api/teams/")["count"], 0)
        url = self.url + "entries/"
        payload = {"team_id": team["id"]}
        err = self.request_api(self.anna, "post", url, payload, 400)
        self.assertEqual(err["code"], "invalid_format")
        self.event.format = Event.Format.TEAM
        self.event.save()
        self.request_api(self.anna, "post", url, {}, 400)
        self.request_api(self.ilya, "post", url, payload, 403)
        self.request_api(self.anna, "post", url, {"team_id": 999}, 404)
        self.apply_for_event(self.anna, **payload)
        self.assertEqual(Entry.objects.get().team, Team.objects.get())
