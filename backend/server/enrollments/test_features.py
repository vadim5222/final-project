from datetime import datetime, time, timedelta
from io import BytesIO
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

from django.utils import timezone
from rest_framework.test import APIClient

from accounts.roles import Role
from sections.models import ScheduleSlot
from sections.tests import GroupTestCase

from .models import FamilyMember, TrainingNotice


class FeatureTests(GroupTestCase):
    client_class = APIClient

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.other_coach = cls.make_user("another-coach", Role.COACH)
        cls.other_parent = cls.make_user("another-parent", Role.PARTICIPANT)
        cls.admin = cls.make_user("report-admin", Role.ADMIN)
        cls.slot = ScheduleSlot.objects.create(
            group=cls.group, weekday=cls.group.starts_on.isoweekday(), starts_at=time(18), ends_at=time(19),
        )

    def apply(self, body):
        return self.client.post(f"/api/groups/{self.group.pk}/apply/", body, format="json")

    def approve(self, enrollment_id):
        self.client.force_authenticate(self.coach)
        response = self.client.post(f"/api/enrollments/{enrollment_id}/decision/", {"action": "approve"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)

    def test_family_can_apply_for_two_children_and_cannot_use_another_parents_child(self):
        other = FamilyMember.objects.create(parent=self.other_parent, name="Другой ребёнок")
        self.client.force_authenticate(self.participant)
        first = self.client.post("/api/family/", {"name": "Аня"}, format="json").json()
        second = self.client.post("/api/family/", {"name": "Петя"}, format="json").json()
        self.assertEqual(self.apply({"family_member": other.pk}).status_code, 404)
        for child in (first, second):
            response = self.apply({"family_member": child["id"]})
            self.assertEqual(response.status_code, 201, response.data)
            self.assertEqual(response.json()["family_member"]["name"], child["name"])
        self.assertEqual(self.apply({"family_member": first["id"]}).status_code, 409)
        self.assertEqual(self.apply({}).status_code, 201)
        self.assertEqual(self.client.delete(f"/api/family/{first['id']}/").status_code, 409)
        self.client.force_authenticate(self.other_parent)
        self.assertEqual(self.client.patch(f"/api/family/{second['id']}/", {"name": "Чужой"}, format="json").status_code, 404)

    def test_favorite_comparison_is_private_and_contains_live_group_details(self):
        url = f"/api/favorites/{self.section.pk}/"
        self.client.force_authenticate(self.participant)
        self.assertEqual(self.client.put(url, {}, format="json").status_code, 204)
        self.assertEqual(self.client.put(url, {}, format="json").status_code, 204)
        favorites = self.client.get("/api/favorites/").json()
        self.assertEqual(len(favorites), 1)
        group = favorites[0]["groups"][0]
        self.assertEqual((group["spots"], group["address"]), (2, self.venue.address))
        self.assertEqual(group["slots"][0]["starts_at"], "18:00:00")
        self.client.force_authenticate(self.other_parent)
        self.assertEqual(self.client.get("/api/favorites/").json(), [])
        self.client.force_authenticate(self.participant)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get("/api/favorites/").json(), [])

    def test_move_cancel_attendance_and_exports_follow_the_same_session(self):
        self.client.force_authenticate(self.participant)
        enrollment_id = self.apply({}).json()["id"]
        self.approve(enrollment_id)
        original = self.group.starts_on
        moved = original + timedelta(days=1)
        path = f"/api/staff/groups/{self.group.pk}/calendar/{original}T18:00:00/"
        attendance = path + "attendance/"
        payload = {"action": "move", "date": moved.isoformat(), "starts_at": "20:00", "ends_at": "21:00"}
        self.client.force_authenticate(self.other_coach)
        self.assertEqual(self.client.put(path, payload, format="json").status_code, 404)
        self.client.force_authenticate(self.coach)
        self.assertEqual(self.client.put(path, payload, format="json").status_code, 200)
        self.assertEqual(self.client.put(path, payload, format="json").status_code, 200)
        self.assertEqual(TrainingNotice.objects.count(), 1)
        marks = {"marks": [{"enrollment": enrollment_id, "present": True}]}
        self.assertEqual(self.client.put(attendance, marks, format="json").status_code, 409)
        self.assertTrue(self.client.put(path, {"action": "cancel"}, format="json").json()["cancelled"])
        self.assertFalse(self.client.put(path, payload, format="json").json()["cancelled"])
        self.client.force_authenticate(self.participant)
        dates = {"start": original.isoformat(), "end": moved.isoformat()}
        calendar = self.client.get("/api/calendar/", dates).json()
        self.assertEqual([(item["date"], item["starts_at"]) for item in calendar], [(str(moved), "20:00:00")])
        self.assertEqual(len(self.client.get("/api/notifications/").json()), 4)
        self.assertEqual(self.client.get(attendance).status_code, 403)

        before = timezone.make_aware(datetime.combine(original, time(21)))
        with patch("django.utils.timezone.now", return_value=before):
            self.assertTrue(any(row["id"].startswith("first-") for row in self.client.get("/api/notifications/").json()))
        after = timezone.make_aware(datetime.combine(moved, time(21)))
        with patch("django.utils.timezone.now", return_value=after):
            self.client.force_authenticate(self.coach)
            response = self.client.put(attendance, marks, format="json")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertTrue(self.client.get(attendance).json()[0]["present"])

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/staff/reports/").json()["groups"][0]["occupancy"], 50)
        filtered = self.client.get("/api/staff/reports/", dates).json()
        self.assertEqual((filtered["requests"], filtered["groups"][0]["approved_requests"]), (0, 0))
        analytics = self.client.get("/api/staff/reports/", dates | {"analytics": "1"}).json()["analytics"]
        self.assertEqual((analytics["attendance"]["marked"], analytics["attendance"]["present"]), (1, 1))
        self.assertEqual(analytics["statuses"]["approved"], 0)
        self.assertEqual(analytics["trend"]["points"], [])
        response = self.client.get("/api/staff/export/", dates | {"kind": "attendance"})
        self.assertEqual(response.status_code, 200)
        with ZipFile(BytesIO(b"".join(response.streaming_content))) as archive:
            sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        self.assertIn("Присутствовал", list(sheet.itertext()))
        self.assertIn(str(moved), list(sheet.itertext()))
        self.client.force_authenticate(self.other_coach)
        self.assertEqual(self.client.get("/api/staff/reports/").json()["groups"], [])

    def test_application_trend_applies_period_and_group_filters_and_fills_empty_days(self):
        created_at = timezone.now()
        current_date = timezone.localdate(created_at)
        self.client.force_authenticate(self.participant)
        with patch("django.utils.timezone.now", return_value=created_at):
            enrollment = self.apply({}).json()
        self.approve(enrollment["id"])
        self.client.force_authenticate(self.admin)
        filters = {
            "start": str(current_date - timedelta(days=1)), "end": str(current_date + timedelta(days=1)),
            "group": self.group.pk, "analytics": "1",
        }
        response = self.client.get("/api/staff/reports/", filters)
        self.assertEqual(response.status_code, 200, response.data)
        analytics = response.json()["analytics"]
        self.assertEqual(analytics["statuses"], {"pending": 0, "approved": 1, "rejected": 0, "cancelled": 0})
        self.assertEqual([point["count"] for point in analytics["trend"]["points"]], [0, 1, 0])
        filters["start"] = str(current_date - timedelta(days=70))
        trend = self.client.get("/api/staff/reports/", filters).json()["analytics"]["trend"]
        self.assertEqual(trend["unit"], "month")
        self.assertEqual(sum(point["count"] for point in trend["points"]), 1)
        self.client.force_authenticate(self.other_coach)
        self.assertEqual(self.client.get("/api/staff/reports/", filters).json()["analytics"]["trend"]["points"], [])
