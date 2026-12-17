from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from events.test_data import create_tournament

from .models import Entry, EntryLog, Team
from .serializers import EntryLogSerializer, EntrySerializer


class EntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.event = create_tournament()
        cls.captain = User.objects.create_user(username="anna")
        cls.other_user = User.objects.create_user(username="ilya")
        cls.team = Team.objects.create(name="Темп", captain=cls.captain)

    def test_team_has_captain(self):
        team = Team.objects.get(name="Темп")
        self.assertEqual(team.captain, self.captain)
        self.assertEqual(self.captain.teams.get(), team)

    def test_team_name_must_be_unique(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Team.objects.create(name=self.team.name, captain=self.other_user)

    def test_applicant_cannot_apply_twice_for_same_event(self):
        other_team = Team.objects.create(name="Волна", captain=self.captain)
        Entry.objects.create(event=self.event, applicant=self.captain, team=self.team)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Entry.objects.create(event=self.event, applicant=self.captain, team=other_team)

    def test_team_cannot_enter_same_event_twice(self):
        Entry.objects.create(event=self.event, applicant=self.captain, team=self.team)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Entry.objects.create(event=self.event, applicant=self.other_user, team=self.team)

    def test_only_captain_can_apply_for_team(self):
        entry = Entry(event=self.event, applicant=self.captain, team=self.team)
        entry.full_clean()
        entry.applicant = self.other_user
        with self.assertRaises(ValidationError) as error:
            entry.full_clean()
        self.assertIn("team", error.exception.message_dict)

    def test_withdrawal_keeps_submission_history_and_records_the_actor(self):
        entry = Entry.objects.create(event=self.event, applicant=self.captain, team=self.team)
        entry.status = Entry.Status.WITHDRAWN
        entry.save(actor=self.captain, update_fields=["status"])
        self.assertEqual(
            list(entry.logs.values_list("old_status", "new_status", "actor_id")),
            [
                (None, Entry.Status.PENDING, self.captain.pk),
                (Entry.Status.PENDING, Entry.Status.WITHDRAWN, self.captain.pk),
            ],
        )

    def test_status_change_requires_an_actor(self):
        entry = Entry.objects.create(event=self.event, applicant=self.captain, team=self.team)
        entry.status = Entry.Status.APPROVED
        with self.assertRaises(ValidationError):
            entry.save()
        entry.refresh_from_db()
        self.assertEqual(entry.status, Entry.Status.PENDING)
        self.assertEqual(entry.logs.count(), 1)

    def test_failed_log_write_rolls_back_status_change(self):
        entry = Entry.objects.create(event=self.event, applicant=self.captain, team=self.team)
        entry.status = Entry.Status.APPROVED
        with patch.object(EntryLog, "save", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                entry.save(actor=self.event.organizer)
        entry.refresh_from_db()
        self.assertEqual(entry.status, Entry.Status.PENDING)
        self.assertEqual(entry.logs.get().new_status, Entry.Status.PENDING)


class EntryHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        captain = User.objects.create_user(username="captain")
        cls.entry = Entry.objects.create(
            event=create_tournament(),
            applicant=captain,
            team=Team.objects.create(name="Темп", captain=captain),
        )

    def test_rejection_requires_a_nonblank_reason_outside_admin(self):
        self.entry.status = Entry.Status.REJECTED
        for reason in ("", " \t\n "):
            with self.subTest(reason=reason), self.assertRaises(ValidationError) as error:
                self.entry.save(actor=self.entry.event.organizer, reason=reason)
            self.assertIn("reason", error.exception.message_dict)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, Entry.Status.PENDING)
        self.assertEqual(self.entry.logs.get().new_status, self.entry.status)

    def test_prefetched_history_is_current_immediately_after_save(self):
        entry = Entry.objects.prefetch_related("logs").get(pk=self.entry.pk)
        entry.status = Entry.Status.APPROVED
        entry.save(actor=entry.event.organizer)
        self.assertEqual(
            [log.new_status for log in entry.logs.all()],
            [Entry.Status.PENDING, Entry.Status.APPROVED],
        )

    def test_bulk_writes_cannot_bypass_history(self):
        self.entry.status = Entry.Status.APPROVED
        self.entry.save(actor=self.entry.event.organizer)
        self.entry.status = Entry.Status.REJECTED
        with self.assertRaises(ValidationError):
            Entry.objects.filter(pk=self.entry.pk).update(status=Entry.Status.REJECTED)
        with self.assertRaises(ValidationError), transaction.atomic():
            Entry.objects.bulk_update([self.entry], ["status"])
        with self.assertRaises(ValidationError):
            Entry.objects.bulk_create([Entry()])
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, Entry.Status.APPROVED)
        self.assertEqual(self.entry.logs.count(), 2)
        self.assertEqual(self.entry.logs.last().new_status, self.entry.status)

    def test_history_cannot_be_forged_edited_or_deleted(self):
        log = self.entry.logs.get()
        with self.assertRaises(ValidationError):
            self.entry.logs.create(actor=self.entry.applicant, new_status=Entry.Status.APPROVED)
        with self.assertRaises(ValidationError):
            EntryLog.objects.bulk_create([EntryLog()])
        log.new_status = Entry.Status.APPROVED
        with self.assertRaises(ValidationError):
            log.save()
        with self.assertRaises(ValidationError):
            self.entry.logs.update(new_status=Entry.Status.APPROVED)
        with self.assertRaises(ValidationError):
            log.delete()
        with self.assertRaises(ValidationError):
            self.entry.logs.all().delete()
        self.assertEqual(self.entry.logs.get().new_status, Entry.Status.PENDING)

    def test_serializers_reject_direct_changes_to_status_or_history(self):
        log = self.entry.logs.get()
        edit = EntrySerializer(self.entry, data={"status": "rejected"}, partial=True)
        self.assertFalse(edit.is_valid())
        self.assertIn("status", edit.errors)
        self.assertEqual(EntryLogSerializer(log).data["new_status"], "pending")
        for instance in (None, log):
            with self.subTest(instance=instance):
                serializer = EntryLogSerializer(instance, data={"reason": "Правка"}, partial=True)
                self.assertFalse(serializer.is_valid())
                self.assertIn("non_field_errors", serializer.errors)
