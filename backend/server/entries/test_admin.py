from io import StringIO

from django.contrib.auth.models import Permission, User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from competitions.models import Match, PersonalResult
from events.test_data import create_tournament

from .models import Entry, Team


class EntryAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(username="admin")
        captain = User.objects.create_user(username="captain")
        team = Team.objects.create(name="Темп", captain=captain)
        cls.data = {
            "event": create_tournament().pk,
            "applicant": captain.pk,
            "team": team.pk,
            "status": Entry.Status.PENDING,
        }

    def setUp(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("admin:entries_entry_add"), self.data)
        self.assertEqual(response.status_code, 302)
        self.entry = Entry.objects.get()
        self.url = reverse("admin:entries_entry_change", args=[self.entry.pk])

    def change_status(self, status, reason=""):
        response = self.client.post(self.url, {**self.data, "status": status, "reason": reason})
        self.entry.refresh_from_db()
        return response

    def test_creation_and_approval_are_logged_once(self):
        for _ in range(2):
            response = self.change_status(Entry.Status.APPROVED)
            self.assertEqual(response.status_code, 302)
        self.assertEqual(self.entry.status, Entry.Status.APPROVED)
        self.assertEqual(
            list(self.entry.logs.values_list("old_status", "new_status", "actor_id")),
            [
                (None, Entry.Status.PENDING, self.admin.pk),
                (Entry.Status.PENDING, Entry.Status.APPROVED, self.admin.pk),
            ],
        )

    def test_rejection_requires_a_reason_and_records_it(self):
        for reason in ("", "   "):
            with self.subTest(reason=reason):
                response = self.change_status(Entry.Status.REJECTED, reason)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.entry.status, Entry.Status.PENDING)
                self.assertEqual(self.entry.logs.count(), 1)

        reason = "Не подтверждён состав команды"
        response = self.change_status(Entry.Status.REJECTED, reason)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.entry.status, Entry.Status.REJECTED)
        self.assertEqual(self.entry.logs.count(), 2)
        log = self.entry.logs.last()
        self.assertEqual(log.old_status, Entry.Status.PENDING)
        self.assertEqual(log.new_status, Entry.Status.REJECTED)
        self.assertEqual(log.actor, self.admin)
        self.assertEqual(log.reason, reason)

    def test_approval_cannot_be_reversed(self):
        self.change_status(Entry.Status.APPROVED)
        self.change_status(Entry.Status.REJECTED, "Повторное решение")
        self.assertEqual(self.entry.status, Entry.Status.APPROVED)
        self.assertEqual(self.entry.logs.count(), 2)
        self.assertEqual(self.entry.logs.last().new_status, Entry.Status.APPROVED)

    def test_decision_cannot_transfer_history_to_another_team(self):
        team = Team.objects.create(name="Волна", captain=self.entry.applicant)
        response = self.client.post(self.url, {"team": team.pk, "status": Entry.Status.APPROVED})
        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.team_id, self.data["team"])
        self.assertEqual(self.entry.logs.last().new_status, Entry.Status.APPROVED)

    def test_staff_with_view_permission_can_open_an_entry(self):
        viewer = User.objects.create_user(username="viewer", is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(codename="view_entry"))
        self.client.force_login(viewer)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_history_is_read_only_even_for_admin(self):
        log = self.entry.logs.get()
        detail = reverse("admin:entries_entrylog_change", args=[log.pk])
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.assertEqual(self.client.post(detail, {"reason": "Правка"}).status_code, 403)
        add = reverse("admin:entries_entrylog_add")
        self.assertEqual(self.client.post(add, {}).status_code, 403)
        delete = reverse("admin:entries_entrylog_delete", args=[log.pk])
        self.assertEqual(self.client.post(delete, {"post": "yes"}).status_code, 403)
        self.assertEqual(self.entry.logs.get().reason, "")


class EntryWithResultAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", stdout=StringIO())
        cls.admin = User.objects.get(username="demo_admin")

    def assert_rejection_blocked(self, entry):
        self.client.force_login(self.admin)
        history = list(entry.logs.values())
        response = self.client.post(
            reverse("admin:entries_entry_change", args=[entry.pk]),
            {"status": Entry.Status.REJECTED, "reason": "Повторное решение"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("status", response.context["adminform"].form.errors)
        entry.refresh_from_db()
        self.assertEqual(entry.status, Entry.Status.APPROVED)
        self.assertEqual(list(entry.logs.values()), history)

    def test_cannot_reject_entry_with_personal_result(self):
        result = PersonalResult.objects.values().get(place=1)
        self.assert_rejection_blocked(Entry.objects.get(pk=result["entry_id"]))
        self.assertEqual(PersonalResult.objects.values().get(pk=result["id"]), result)

    def test_cannot_reject_entry_with_match(self):
        match = Match.objects.values().get()
        for side in ("home_entry_id", "away_entry_id"):
            with self.subTest(side=side):
                self.assert_rejection_blocked(Entry.objects.get(pk=match[side]))
                self.assertEqual(Match.objects.values().get(pk=match["id"]), match)
