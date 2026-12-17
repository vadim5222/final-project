from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.forms import model_to_dict
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from competitions.models import Match, PersonalResult
from entries.models import Entry, Team

from .models import Event


class AdminIntegrityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", stdout=StringIO())
        cls.admin = User.objects.get(username="demo_admin")
        cls.pending = Entry.objects.get(status=Entry.Status.PENDING)
        cls.cup = Match.objects.get().home_entry.event

    def setUp(self):
        self.client.force_login(self.admin)

    def post_change(self, obj, **changes):
        data = {k: v if v is not None else "" for k, v in model_to_dict(obj).items()}
        if isinstance(obj, Event):
            for name in ("deadline", "starts_at"):
                date = timezone.localtime(data.pop(name))
                data[name + "_0"] = date.strftime("%Y-%m-%d")
                data[name + "_1"] = date.strftime("%H:%M:%S")
        url = reverse(f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change", args=[obj.pk])
        response = self.client.post(url, {**data, **changes, "_save": "1"})
        obj.refresh_from_db()
        return response

    def assert_invalid(self, response, field):
        self.assertEqual(response.status_code, 200)
        self.assertIn(field, response.context["adminform"].form.errors)

    def test_cannot_approve_past_capacity(self):
        event = self.pending.event
        self.assertEqual(self.post_change(event, capacity=1).status_code, 302)
        response = self.post_change(self.pending, status=Entry.Status.APPROVED)
        self.assert_invalid(response, "status")
        self.assertEqual(self.pending.status, Entry.Status.PENDING)
        self.assertEqual(self.pending.logs.count(), 1)
        self.assertEqual(event.approved_count(), 1)

    def test_last_free_place_can_be_taken(self):
        response = self.post_change(self.pending, status=Entry.Status.APPROVED)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.pending.event.approved_count(), self.pending.event.capacity)
        self.assertEqual(self.pending.logs.last().new_status, Entry.Status.APPROVED)

    def test_cannot_reduce_capacity_below_approved_count(self):
        self.assert_invalid(self.post_change(self.cup, capacity=1), "capacity")
        self.assertEqual(self.cup.capacity, 2)

    def test_cannot_change_format_after_registration(self):
        self.assert_invalid(self.post_change(self.cup, format=Event.Format.INDIVIDUAL), "format")
        self.assertEqual(self.cup.format, Event.Format.TEAM)
        self.assertEqual(self.cup.entries.filter(team__isnull=False).count(), 2)

    def test_cannot_replace_captain_of_registered_team(self):
        team = Team.objects.get(name="Темп")
        captain = team.captain
        self.assert_invalid(self.post_change(team, captain=self.pending.applicant_id), "captain")
        self.assertEqual(team.captain, captain)

    def test_registration_closed_for_draft_finished_and_expired_events(self):
        event = self.pending.event
        event.deadline = timezone.now() - timedelta(minutes=1)
        event.save()
        for target in (Event.objects.get(status=Event.Status.DRAFT), self.cup, event):
            with self.subTest(event=target):
                captain = User.objects.create_user(username=f"captain{target.pk}")
                team = ""
                if target.format == Event.Format.TEAM:
                    team = Team.objects.create(name=f"Клуб {target.pk}", captain=captain).pk
                response = self.client.post(reverse("admin:entries_entry_add"), {
                    "event": target.pk, "applicant": captain.pk, "team": team,
                    "status": Entry.Status.PENDING,
                })
                self.assert_invalid(response, "event")
                self.assertFalse(target.entries.filter(applicant=captain).exists())

    def test_place_is_unique_within_one_event(self):
        self.post_change(self.pending, status=Entry.Status.APPROVED)
        event = self.pending.event
        first = event.entries.exclude(pk=self.pending.pk).get(status=Entry.Status.APPROVED)
        url = reverse("admin:competitions_personalresult_add")
        # У другого забега в seed уже есть первое место.
        data = {"entry": first.pk, "place": 1, "performance": "00:04:20"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assert_invalid(self.client.post(url, {**data, "entry": self.pending.pk}), "place")
        self.assertEqual(PersonalResult.objects.filter(entry__event=event).count(), 1)

    def test_published_results_are_read_only(self):
        for obj, change in (
            (PersonalResult.objects.get(place=1), {"performance": "00:00:01"}),
            (Match.objects.get(), {"away_score": 5}),
        ):
            with self.subTest(result=obj):
                before = model_to_dict(obj)
                self.assertEqual(self.post_change(obj, **change).status_code, 403)
                url = reverse(f"admin:competitions_{obj._meta.model_name}_delete", args=[obj.pk])
                self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
                obj.refresh_from_db()
                self.assertEqual(model_to_dict(obj), before)
                with self.assertRaises(ValidationError):
                    obj.save()
                with self.assertRaises(ValidationError):
                    type(obj).objects.filter(pk=obj.pk).delete()
        self.assert_invalid(self.post_change(self.cup, status=Event.Status.PUBLISHED), "status")

    def test_lists_load_all_related_names_in_one_query(self):
        for model in (PersonalResult, Match):
            with self.subTest(model=model):
                url = reverse(f"admin:competitions_{model._meta.model_name}_changelist")
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                queryset = response.context["cl"].queryset
                with self.assertNumQueries(1):
                    self.assertTrue([str(item) for item in queryset.all()])
