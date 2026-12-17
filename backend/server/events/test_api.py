from datetime import timedelta

from django.utils import timezone

from server.api_test import ApiCase

from .models import Event, Venue


class CatalogTests(ApiCase):
    def setUp(self):
        self.payload = {
            "title": "Забег на 5 км", "format": "individual",
            "capacity": 10, "sport_id": self.event.sport_id, "venue_id": self.event.venue_id,
            "deadline": self.event.deadline.isoformat(), "starts_at": self.event.starts_at.isoformat(),
        }

    def test_upcoming_filter_excludes_drafts_and_past_events(self):
        self.request_api(self.owner, "post", "/api/events/", self.payload, 201)
        url = "/api/events/?upcoming=true&mine=true"
        data = self.request_api(self.owner, "get", url)
        self.assertEqual([row["id"] for row in data["results"]], [self.event.pk])
        self.event.starts_at = timezone.now() - timedelta(hours=1)
        self.event.deadline = self.event.starts_at - timedelta(days=1)
        self.event.save()
        self.assertEqual(self.request_api(None, "get", "/api/events/?upcoming=true")["count"], 0)
        self.assertEqual(self.request_api(None, "get", "/api/events/")["count"], 1)

    def test_sport_creation_and_duplicate(self):
        data = {"name": "Плавание"}
        self.request_api(self.owner, "post", "/api/sports/", data, 403)
        self.request_api(self.admin, "post", "/api/sports/", data, 201)
        self.request_api(self.admin, "post", "/api/sports/", data, 409)
        self.assertEqual(self.request_api(None, "get", "/api/sports/")["count"], 2)

    def test_venue_crud_and_duplicate(self):
        data = {"name": "Манеж", "address": "Мира, 1"}
        self.request_api(None, "post", "/api/venues/", data, 401)
        self.request_api(self.owner, "post", "/api/venues/", data, 403)
        venue = self.request_api(self.admin, "post", "/api/venues/", data, 201)
        self.request_api(self.admin, "post", "/api/venues/", data, 409)
        url = f"/api/venues/{venue['id']}/"
        self.assertEqual(self.request_api(None, "get", url), venue)
        self.request_api(self.admin, "put", url, {**data, "address": "Мира, 2"})
        self.request_api(self.admin, "patch", url, {"name": "Арена"})
        self.assertEqual(self.request_api(None, "get", "/api/venues/?search=арена")["count"], 1)
        self.request_api(self.admin, "delete", url, expected=204)
        self.request_api(None, "get", url, expected=404)

    def test_venue_in_use_returns_conflict(self):
        url = f"/api/venues/{self.event.venue_id}/"
        result = self.request_api(self.admin, "delete", url, expected=409)
        self.assertEqual(result["code"], "object_in_use")
        self.assertTrue(Venue.objects.filter(pk=self.event.venue_id).exists())

    def test_crud_and_hidden_draft(self):
        draft = self.request_api(self.owner, "post", "/api/events/", self.payload, 201)
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["organizer_id"], self.owner.pk)
        self.assertEqual(draft["venue"]["name"], self.event.venue.name)
        self.assertEqual(draft["sport"]["id"], self.event.sport_id)
        url = f"/api/events/{draft['id']}/"
        for user in (None, self.other_owner, self.anna):
            self.request_api(user, "get", url, expected=404)
        self.request_api(self.other_owner, "delete", url, expected=404)
        self.request_api(self.owner, "get", url)
        self.request_api(self.admin, "get", url)
        self.assertEqual(self.request_api(None, "get", "/api/events/")["count"], 1)
        self.assertEqual(self.request_api(self.owner, "get", "/api/events/?mine=true")["count"], 2)
        self.assertEqual(self.request_api(self.other_owner, "get", "/api/events/?mine=true")["count"], 0)
        self.request_api(self.owner, "put", url, {**self.payload, "title": "Новый забег"})
        updated = self.request_api(self.owner, "patch", url, {"capacity": 25})
        self.assertEqual((updated["title"], updated["available"]), ("Новый забег", 25))
        self.request_api(self.owner, "delete", url, expected=204)
        self.request_api(self.admin, "get", url, expected=404)

    def test_publish_only_once_and_freeze_event(self):
        draft = self.request_api(self.owner, "post", "/api/events/", self.payload, 201)
        url = f"/api/events/{draft['id']}/"
        self.request_api(self.anna, "post", url + "publish/", {}, 403)
        self.request_api(self.owner, "post", url + "publish/", {"status": "finished"}, 400)
        result = self.request_api(self.owner, "post", url + "publish/", {})
        self.assertEqual(result["status"], "published")
        self.request_api(None, "get", url)
        self.request_api(self.other_owner, "patch", url, {"capacity": 20}, 403)
        self.request_api(self.owner, "post", url + "publish/", {}, 409)
        self.request_api(self.owner, "patch", url, {"capacity": 20}, 409)
        self.request_api(self.owner, "delete", url, expected=409)

    def test_expired_draft_cannot_be_published(self):
        past = (timezone.now() - timedelta(hours=1)).isoformat()
        draft = self.request_api(self.owner, "post", "/api/events/", {**self.payload, "deadline": past}, 201)
        r = self.request_api(self.owner, "post", f"/api/events/{draft['id']}/publish/", {}, 409)
        self.assertEqual(r["code"], "registration_closed")

    def test_reject_invalid_values_and_private_fields(self):
        self.request_api(None, "post", "/api/events/", self.payload, 401)
        self.request_api(self.anna, "post", "/api/events/", self.payload, 403)
        for key, value in [
            ("capacity", 0), ("deadline", self.payload["starts_at"]), ("sport_id", 999),
            ("organizer_id", self.other_owner.pk), ("organizer", 1), ("status", "published"),
            ("id", 101), ("available", 999), ("venue_id", True),
        ]:
            with self.subTest(field=key):
                error = self.request_api(self.owner, "post", "/api/events/", {**self.payload, key: value}, 400)
                self.assertIn(key, error["fields"])
        self.assertEqual(Event.objects.count(), 1)

    def test_search_filters_sort_pagination_and_query_count(self):
        for index in range(12):
            self.event.pk = None
            self.event.title = f"Забег {index:02}"
            self.event.save()
        url = f"/api/events/?search=забег&sport={self.event.sport_id}&format=individual&ordering=-title"
        with self.assertNumQueries(2):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        page = response.json()
        self.assertEqual(page["count"], 12)
        self.assertEqual(len(page["results"]), 10)
        self.assertEqual(page["results"][0]["title"], "Забег 11")
        self.assertIn("page=2", page["next"])
        self.assertEqual(len(self.request_api(None, "get", url + "&page=2")["results"]), 2)
        self.assertEqual(self.request_api(None, "get", url.replace("individual", "team"))["count"], 0)
        self.request_api(None, "get", url + "&page=9", expected=404)

    def test_wrong_filter_values_and_missing_event(self):
        for param in ("sport=x", "format=something", "ordering=id", "mine=maybe"):
            self.request_api(None, "get", "/api/events/?" + param, expected=400)
        self.request_api(None, "get", "/api/events/?mine=true", expected=401)
        self.request_api(None, "get", "/api/events/999999/", expected=404)
