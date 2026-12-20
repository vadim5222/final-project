import json
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.utils import timezone

from entries.models import Entry
from server.api_test import ApiCase

from .models import Event


class AnalyticsTests(ApiCase):
    def test_period_permissions_and_attendance(self):
        entry = self.apply_for_event(self.anna)
        self.request_api(self.owner, "post", entry + "approve/", {})
        self.request_api(self.owner, "post", self.url + "check-in/", {"entry_id": Entry.objects.get().pk}, 201)
        self.apply_for_event(self.ilya)
        date = timezone.localdate(self.event.starts_at)
        self.event.pk = None
        self.event.organizer = self.other_owner
        self.event.save()
        self.event.pk = None
        self.event.status = Event.Status.DRAFT
        self.event.save()
        url = "/api/analytics/"
        self.request_api(self.anna, "get", url, expected=403)
        self.request_api(None, "get", url, expected=401)
        self.assertEqual(len(self.request_api(self.admin, "get", url)["events"]), 2)
        self.assertEqual(self.request_api(self.other_owner, "get", url)["totals"]["entries"], 0)
        report = self.request_api(self.owner, "get", url + f"?start={date}&end={date}")
        self.assertEqual(len(report["events"]), 1)
        self.assertEqual(report["totals"], {"entries": 2, "approved": 1, "attended": 1, "capacity": 1})
        self.assertEqual(report["sports"][0]["count"], 2)
        self.assertEqual(report["statuses"]["pending"], 1)
        self.assertEqual(sum(row["count"] for row in report["days"]), 2)
        after = date + timedelta(days=1)
        self.assertEqual(self.request_api(self.owner, "get", url + f"?start={after}")["events"], [])
        self.request_api(self.owner, "get", url + f"?start={after}&end={date}", expected=400)
        self.request_api(self.owner, "get", url + "?start=bad", expected=400)


class VenueTests(ApiCase):
    def setUp(self):
        cache.clear()
        self.url = "/api/venues/suggestions/"

    def test_coordinate_pair_and_address_change(self):
        payload = {"name": "Манеж", "address": "Москва, Тестовая, 1", "latitude": 55.8, "longitude": 37.2}
        for change in ({"latitude": 91}, {"longitude": -181}, {"latitude": None}):
            self.request_api(self.admin, "post", "/api/venues/", {**payload, **change}, 400)
        venue = self.request_api(self.admin, "post", "/api/venues/", payload, 201)
        url = f"/api/venues/{venue['id']}/"
        self.assertEqual(self.request_api(None, "get", url)["latitude"], 55.8)
        updated = self.request_api(self.admin, "patch", url, {"address": "Другая улица"})
        self.assertIsNone(updated["latitude"])
        self.assertIsNone(updated["longitude"])

    @patch("events.addresses.urlopen")
    def test_address_point_is_normalized_and_cached(self, lookup):
        sample = {"properties": {"city": "Химки", "street": "улица Мира", "housenumber": "1"},
                  "geometry": {"coordinates": [37.32, 55.95]}}
        lookup.return_value.__enter__.return_value.read.return_value = json.dumps({
            "features": [None, {}, sample, sample, {"geometry": {"coordinates": [1, 150]}, "properties": {}}],
        }).encode()
        query = {"q": "Химки Мира"}
        self.request_api(self.anna, "get", self.url, query, 403)
        self.request_api(self.admin, "get", self.url, {"q": "ми"}, 400)
        for _ in range(2):
            data = self.request_api(self.admin, "get", self.url, query)
            self.assertEqual(data["suggestions"], [
                {"address": "Химки, улица Мира, 1", "latitude": 55.95, "longitude": 37.32},
            ])
        self.assertEqual(lookup.call_count, 1)

    @patch("events.addresses.urlopen", side_effect=TimeoutError)
    def test_offline_address_search(self, lookup):
        result = self.request_api(self.admin, "get", self.url, {"q": "мира"})
        self.assertFalse(result["online"])
        self.assertEqual(result["suggestions"][0]["address"], self.event.venue.address)
