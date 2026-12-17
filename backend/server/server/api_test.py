from django.contrib.auth.models import Group, User
from rest_framework.test import APITestCase

from events.models import Event
from events.test_data import create_tournament


class ApiCase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.event = create_tournament()
        cls.event.format = Event.Format.INDIVIDUAL
        cls.event.capacity = 1
        cls.event.save()
        cls.owner = cls.event.organizer
        cls.other_owner = User.objects.create_user(username="second_organizer")
        cls.admin = User.objects.create_superuser(username="admin")
        cls.anna = User.objects.create_user(username="anna")
        cls.ilya = User.objects.create_user(username="ilya")
        Group.objects.create(name="organizer").user_set.add(cls.owner, cls.other_owner)
        Group.objects.create(name="participant").user_set.add(cls.anna, cls.ilya)
        cls.url = f"/api/events/{cls.event.pk}/"

    def request_api(self, user, method, url, data=None, expected=200):
        self.client.force_authenticate(user=user)
        response = getattr(self.client, method)(url, data=data, format="json")
        self.assertEqual(response.status_code, expected, response.content[:600])
        return response.json() if response.content else None

    def apply_for_event(self, user, **data):
        result = self.request_api(user, "post", self.url + "entries/", data, 201)
        return f"/api/entries/{result['id']}/"
