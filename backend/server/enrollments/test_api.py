from django.urls import reverse
from rest_framework.test import APIClient

from accounts.roles import Role
from sections.tests import GroupTestCase

from .models import Enrollment


class EnrollmentAPITests(GroupTestCase):
    client_class = APIClient

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.other_participant = cls.make_user("another-participant", Role.PARTICIPANT)
        cls.other_coach = cls.make_user("another-coach", Role.COACH)
        cls.admin = cls.make_user("api-admin", Role.ADMIN)

    def apply(self, user=None):
        if user is not None:
            self.client.force_authenticate(user)
        return self.client.post(reverse("enrollment-apply", args=[self.group.pk]), {}, format="json")

    def test_application_requires_authentication_and_participant_role(self):
        anonymous = self.apply()
        self.assertEqual((anonymous.status_code, anonymous.json()["code"]), (401, "authentication_required"))
        for user in [self.coach, self.admin]:
            with self.subTest(user=user.username):
                refused = self.apply(user)
                self.assertEqual((refused.status_code, refused.json()["code"]), (403, "permission_denied"))

    def test_application_rejects_spoofed_owner_status_and_group(self):
        self.client.force_authenticate(self.participant)
        response = self.client.post(reverse("enrollment-apply", args=[self.group.pk]), {
            "participant": self.other_participant.pk, "status": "approved",
            "group": self.group.pk, "created_at": "2027-01-01",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertSetEqual(set(response.json()["fields"]), {"participant", "status", "group", "created_at"})
        self.assertFalse(Enrollment.objects.exists())

    def test_owner_applies_coach_confirms_and_owner_can_cancel(self):
        created = self.apply(self.participant)
        self.assertEqual(created.status_code, 201)
        row = created.json()
        self.assertEqual(row["participant"]["id"], self.participant.pk)
        self.assertEqual(row["status"], "pending")
        self.assertEqual(row["group"]["starts_on"], self.group.starts_on.isoformat())
        pk = row["id"]
        decision = reverse("enrollment-decision", args=[pk])
        self.assertEqual(self.client.post(decision, {"action": "approve"}, format="json").status_code, 403)
        self.client.force_authenticate(self.coach)
        queue = self.client.get(reverse("coach-enrollments"), {"group": self.group.pk, "status": "pending"})
        self.assertEqual([item["id"] for item in queue.json()["results"]], [pk])
        approved = self.client.post(decision, {"action": "approve"}, format="json")
        self.assertEqual((approved.status_code, approved.json()["status"]), (200, "approved"))

        self.client.force_authenticate(self.participant)
        own = self.client.get(reverse("enrollment-list"))
        self.assertEqual([item["id"] for item in own.json()["results"]], [pk])
        cancelled = self.client.post(reverse("enrollment-cancel", args=[pk]), {}, format="json")
        self.assertEqual((cancelled.status_code, cancelled.json()["status"]), (200, "cancelled"))
        history = self.client.get(reverse("enrollment-history", args=[pk])).json()["results"]
        self.assertEqual([item["to_status"] for item in history], ["pending", "approved", "cancelled"])
        self.assertEqual([item["actor"] for item in history], [self.participant.pk, self.coach.pk, self.participant.pk])

    def test_other_participant_or_coach_cannot_access_enrollment_or_history(self):
        pk = self.apply(self.participant).json()["id"]
        for user in [self.other_participant, self.other_coach]:
            self.client.force_authenticate(user)
            for name in ["enrollment-detail", "enrollment-history"]:
                with self.subTest(user=user.username, route=name):
                    response = self.client.get(reverse(name, args=[pk]))
                    self.assertEqual((response.status_code, response.json()["code"]), (404, "not_found"))
        refused = self.client.post(reverse("enrollment-decision", args=[pk]), {"action": "approve"}, format="json")
        self.assertEqual(refused.status_code, 404)
        self.assertEqual(self.client.get(reverse("coach-enrollments")).json()["count"], 0)
        self.client.force_authenticate(self.other_participant)
        refused = self.client.post(reverse("enrollment-cancel", args=[pk]), {}, format="json")
        self.assertEqual(refused.status_code, 404)
        self.assertEqual(self.client.get(reverse("enrollment-list")).json()["count"], 0)

    def test_duplicate_application_is_rejected_even_after_cancellation(self):
        pk = self.apply(self.participant).json()["id"]
        repeated = self.apply()
        self.assertEqual((repeated.status_code, repeated.json()["code"]), (409, "enrollment_exists"))
        self.client.post(reverse("enrollment-cancel", args=[pk]), {}, format="json")
        repeated = self.apply()
        self.assertEqual(repeated.json()["code"], "enrollment_exists")
        self.assertEqual(Enrollment.objects.count(), 1)

    def test_closed_intake_draft_and_missing_groups_return_expected_errors(self):
        self.group.is_open = False
        self.group.save()
        closed = self.apply(self.participant)
        self.assertEqual((closed.status_code, closed.json()["code"]), (409, "intake_closed"))
        self.section.is_published = False
        self.section.save(update_fields=["is_published"])
        hidden = self.apply()
        self.assertEqual((hidden.status_code, hidden.json()["code"]), (404, "not_found"))
        missing = self.client.post(reverse("enrollment-apply", args=[99999]), {}, format="json")
        self.assertEqual(missing.status_code, 404)

    def test_rejection_requires_reason_and_cannot_be_repeated_or_approved(self):
        pk = self.apply(self.participant).json()["id"]
        self.client.force_authenticate(self.coach)
        endpoint = reverse("enrollment-decision", args=[pk])
        wrong = self.client.post(endpoint, {"action": "reject", "reason": "  "}, format="json")
        self.assertEqual(wrong.status_code, 400)
        self.assertIn("reason", wrong.json()["fields"])
        payload = {"action": "reject", "reason": " Рекомендована другая группа. "}
        rejected = self.client.post(endpoint, payload, format="json")
        self.assertEqual((rejected.status_code, rejected.json()["status"]), (200, "rejected"))
        for data in [payload, {"action": "approve"}]:
            repeated = self.client.post(endpoint, data, format="json")
            self.assertEqual((repeated.status_code, repeated.json()["code"]), (409, "invalid_transition"))
        self.assertEqual(Enrollment.objects.get(pk=pk).logs.last().reason, payload["reason"].strip())

    def test_last_spot_conflict_preserves_losing_application(self):
        self.group.capacity = 1
        self.group.save()
        first = self.apply(self.participant).json()["id"]
        second = self.apply(self.other_participant).json()["id"]
        self.client.force_authenticate(self.coach)
        accepted = self.client.post(
            reverse("enrollment-decision", args=[first]), {"action": "approve"}, format="json"
        )
        self.assertEqual(accepted.status_code, 200)
        losing = self.client.post(
            reverse("enrollment-decision", args=[second]), {"action": "approve"}, format="json"
        )
        self.assertEqual((losing.status_code, losing.json()["code"]), (409, "group_full"))
        self.assertEqual(Enrollment.objects.get(pk=second).status, Enrollment.Status.PENDING)

    def test_statistics_are_admin_only_and_aggregate_statuses(self):
        pk = self.apply(self.participant).json()["id"]
        url = reverse("statistics")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(self.coach)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.post(reverse("enrollment-decision", args=[pk]), {"action": "approve"}, format="json")
        self.client.force_authenticate(self.admin)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sections"], {"total": 1, "published": 1})
        self.assertEqual(response.json()["enrollments"], {
            "total": 1, "pending": 0, "approved": 1, "rejected": 0, "cancelled": 0,
        })
