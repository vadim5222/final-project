from datetime import timedelta

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.roles import Role
from enrollments.models import Enrollment

from .models import ScheduleSlot, Section, Sport, TrainingGroup
from .tests import GroupTestCase


class CatalogAPITests(GroupTestCase):
    client_class = APIClient

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = cls.make_user("catalog-admin", Role.ADMIN)

    def test_section_crud_returns_nested_sport_and_deletes_unused_section(self):
        self.client.force_authenticate(self.admin)
        url = reverse("section-list")
        payload = {"name": "Кроль", "sport": self.sport.pk, "description": "Практика", "is_published": True}
        created = self.client.post(url, payload, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["sport"], {"id": self.sport.pk, "name": self.sport.name})
        detail = reverse("section-detail", args=[created.json()["id"]])
        self.assertEqual(self.client.get(detail).json()["name"], "Кроль")
        changed = self.client.patch(detail, {"name": "Кроль для начинающих"}, format="json")
        self.assertEqual((changed.status_code, changed.json()["name"]), (200, "Кроль для начинающих"))
        self.assertEqual(self.client.delete(detail).status_code, 204)
        self.assertEqual(self.client.get(detail).status_code, 404)

    def test_group_crud_and_derived_fields(self):
        self.client.force_authenticate(self.admin)
        payload = {
            "section": self.section.pk, "venue": self.venue.pk, "coach": self.coach.pk,
            "name": "Дневная", "level": "intermediate", "capacity": 10, "is_open": True,
            "starts_on": self.group.starts_on.isoformat(), "ends_on": self.group.ends_on.isoformat(),
            "enrollment_deadline": self.group.enrollment_deadline.isoformat(),
        }
        created = self.client.post(reverse("training-group-list"), payload, format="json")
        self.assertEqual(created.status_code, 201, created.json())
        group = created.json()
        self.assertEqual(group["section"]["name"], self.section.name)
        self.assertEqual(group["coach"]["username"], self.coach.username)
        self.assertEqual(group["venue"]["address"], self.venue.address)
        self.assertEqual(group["spots_available"], 10)
        detail = reverse("training-group-detail", args=[group["id"]])
        self.assertEqual(self.client.get(detail).json(), group)
        changed = self.client.put(detail, payload | {"capacity": 12}, format="json")
        self.assertEqual((changed.status_code, changed.json()["spots_available"]), (200, 12))
        invalid = self.client.patch(detail, {"spots_available": 99}, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("spots_available", invalid.json()["fields"])
        self.assertEqual(self.client.delete(detail).status_code, 204)

    def test_public_can_read_but_only_admin_can_write_and_see_drafts(self):
        draft = Section.objects.create(sport=self.sport, name="Черновик")
        detail = reverse("section-detail", args=[draft.pk])
        listing = reverse("section-list")
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(listing, {"visibility": "all"}).json()["count"], 1)
        self.assertEqual(self.client.post(listing, {}, format="json").status_code, 401)
        self.client.force_authenticate(self.participant)
        self.assertEqual(self.client.post(listing, {}, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.assertEqual(self.client.get(listing, {"visibility": "all"}).json()["count"], 2)

    def test_catalog_combines_unicode_search_and_two_filters(self):
        volleyball = Sport.objects.create(name="Волейбол")
        other_sport = Section.objects.create(sport=volleyball, name="ШКОЛА игры", is_published=True)
        other_level = Section.objects.create(sport=self.sport, name="Школа [ветераны]", is_published=True)
        self.make_group(section=other_sport)
        self.make_group(section=other_level, level=TrainingGroup.Level.ADVANCED)
        listing = reverse("section-list")
        self.assertEqual(self.client.get(listing, {"search": "шКоЛа"}).json()["count"], 3)
        response = self.client.get(listing, {"search": "ШКОЛА", "sport": self.sport.pk, "level": "beginner"})
        self.assertEqual([row["id"] for row in response.json()["results"]], [self.section.pk])
        self.assertEqual(self.client.get(listing, {"search": "["}).json()["count"], 1)

    def test_catalog_paginates_and_orders_by_name_or_next_season(self):
        earlier = Section.objects.create(sport=self.sport, name="Янтарь", is_published=True)
        self.make_group(section=earlier, starts_on=self.group.starts_on - timedelta(days=2))
        for index in range(10):
            Section.objects.create(sport=self.sport, name=f"Атлет {index}", is_published=True)
        listing = reverse("section-list")
        first = self.client.get(listing, {"ordering": "starts_on"}).json()
        self.assertEqual(first["results"][0]["id"], earlier.pk)
        self.assertEqual(first["count"], 12)
        self.assertEqual(len(first["results"]), 10)
        self.assertIn("ordering=starts_on", first["next"])
        second = self.client.get(listing, {"ordering": "name", "page": 2}).json()
        self.assertEqual([row["name"] for row in second["results"]], ["Школа плавания", "Янтарь"])
        descending = self.client.get(listing, {"ordering": "-starts_on"}).json()
        self.assertEqual(descending["results"][0]["id"], self.section.pk)

    def test_group_list_has_constant_query_count(self):
        self.make_group(name="Другая группа")
        with self.assertNumQueries(2):
            response = self.client.get(reverse("training-group-list"), {"section": self.section.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 2)

    def test_invalid_queries_dates_and_protected_delete_return_json_errors(self):
        invalid_query = self.client.get(reverse("section-list"), {"sport": "not-an-id", "level": "unknown"})
        self.assertEqual((invalid_query.status_code, invalid_query.json()["code"]), (400, "validation_error"))
        self.client.force_authenticate(self.admin)
        group = reverse("training-group-detail", args=[self.group.pk])
        dates = self.client.patch(group, {"ends_on": "2000-01-01"}, format="json")
        self.assertEqual(dates.status_code, 400)
        self.assertIn("ends_on", dates.json()["fields"])
        result = self.client.delete(reverse("section-detail", args=[self.section.pk]))
        self.assertEqual((result.status_code, result.json()["code"]), (409, "protected_reference"))
        missing = self.client.get(reverse("training-group-detail", args=[90000]))
        self.assertEqual((missing.status_code, missing.json()["code"]), (404, "not_found"))

    def test_schedule_replacement_is_validated_and_publicly_readable(self):
        self.client.force_authenticate(self.admin)
        url = reverse("training-group-schedule", args=[self.group.pk])
        slot = {"weekday": 2, "starts_at": "18:00", "ends_at": "19:00"}
        self.assertEqual(self.client.put(url, {"slots": [slot]}, format="json").status_code, 200)
        duplicate = self.client.put(url, {"slots": [slot, slot]}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        invalid = self.client.put(url, {"slots": [slot | {"ends_at": "17:59"}]}, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(ScheduleSlot.objects.filter(group=self.group).count(), 1)
        self.client.force_authenticate(None)
        response = self.client.get(url)
        self.assertEqual(response.json()["slots"][0]["starts_at"], "18:00")
        self.assertEqual(self.client.put(url, {"slots": []}, format="json").status_code, 401)

    def test_reducing_capacity_below_confirmed_returns_conflict(self):
        second = self.make_user("second-applicant", Role.PARTICIPANT)
        for participant in (self.participant, second):
            enrollment = Enrollment.objects.create(group=self.group, participant=participant)
            enrollment.status = Enrollment.Status.APPROVED
            enrollment.save(actor=self.coach, update_fields=["status"])
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            reverse("training-group-detail", args=[self.group.pk]), {"capacity": 1}, format="json"
        )
        self.assertEqual((response.status_code, response.json()["code"]), (409, "capacity_below_confirmed"))
        self.group.refresh_from_db()
        self.assertEqual(self.group.capacity, 2)
