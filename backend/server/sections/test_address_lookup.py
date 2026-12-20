from io import BytesIO
from unittest.mock import patch

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.roles import Role

from .tests import GroupTestCase


class AddressLookupTests(GroupTestCase):
    client_class = APIClient

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = cls.make_user("venue-admin", Role.ADMIN)

    def test_suggested_address_can_be_saved_through_venue_api(self):
        url = reverse("venue-address-suggestions")
        self.client.force_authenticate(self.participant)
        self.assertEqual(self.client.get(url, {"q": "Тверская"}).status_code, 403)

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(url, {"q": "Тв"}).status_code, 400)
        payload = (
            b'{"features":[{"properties":{"city":"Moscow","street":"Tverskaya Yamskaya","housenumber":"1"}},'
            b'{"properties":{"city":"Moscow","street":"Tverskaya","housenumber":"1"}}]}'
        )
        with patch("sections.address_lookup.urlopen", return_value=BytesIO(payload)) as upstream:
            response = self.client.get(url, {"q": "Moscow Tverskaya 1"})
        upstream.assert_called_once()
        self.assertEqual(response.status_code, 200)
        suggestion = response.json()["suggestions"][0]
        self.assertEqual(suggestion, "Moscow, Tverskaya, 1")
        created = self.client.post(reverse("venue-list"), {"name": "Спортзал", "address": suggestion}, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["address"], suggestion)

    def test_local_matches_still_work_when_geocoder_is_unavailable(self):
        self.client.force_authenticate(self.admin)
        with patch("sections.address_lookup.urlopen", side_effect=TimeoutError):
            response = self.client.get(reverse("venue-address-suggestions"), {"q": "мира 10"})
        self.assertEqual(response.json(), {"suggestions": [self.venue.address], "service_available": False})
