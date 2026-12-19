from datetime import datetime, time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.urls import reverse
from django.utils import timezone

from accounts.roles import Role
from sections.tests import GroupTestCase

from .models import Enrollment, EnrollmentLog


class EnrollmentModelTests(GroupTestCase):
    def apply(self, participant=None):
        return Enrollment.objects.create(group=self.group, participant=participant or self.participant)

    def test_application_records_initial_status_actor_and_timestamp(self):
        enrollment = self.apply()
        entry = enrollment.logs.get()
        self.assertEqual(enrollment.status, Enrollment.Status.PENDING)
        self.assertIsNone(entry.from_status)
        self.assertEqual((entry.to_status, entry.actor, entry.created_at), (
            Enrollment.Status.PENDING, self.participant, enrollment.created_at
        ))

    def test_repeat_application_violates_unique_key_even_after_cancellation(self):
        enrollment = self.apply()
        enrollment.status = Enrollment.Status.CANCELLED
        enrollment.save(actor=self.participant, update_fields=["status"])

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.apply()
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(EnrollmentLog.objects.count(), 2)

    def test_new_enrollment_requires_participant_role_and_pending_status(self):
        with self.assertRaises(ValidationError) as error:
            self.apply(self.coach)
        self.assertEqual(error.exception.code, "permission_denied")
        with self.assertRaises(ValidationError) as error:
            Enrollment.objects.create(
                group=self.group, participant=self.participant, status=Enrollment.Status.APPROVED
            )
        self.assertEqual(error.exception.code, "invalid_transition")
        self.assertFalse(EnrollmentLog.objects.exists())

    def test_closed_intake_and_unpublished_sections_are_rejected(self):
        self.group.is_open = False
        self.group.save()
        with self.assertRaises(ValidationError) as error:
            self.apply()
        self.assertEqual(error.exception.code, "intake_closed")

        self.group.is_open = True
        self.group.save()
        self.section.is_published = False
        self.section.save(update_fields=["is_published"])
        with self.assertRaises(ValidationError) as error:
            self.apply()
        self.assertEqual(error.exception.code, "intake_closed")

    def test_intake_ends_at_deadline_but_coach_can_decide_pending_application(self):
        enrollment = self.apply()
        another = self.make_user("another", Role.PARTICIPANT)
        with patch("enrollments.models.timezone.now", return_value=self.group.enrollment_deadline):
            with self.assertRaises(ValidationError) as error:
                self.apply(another)
            self.assertEqual(error.exception.code, "intake_closed")
            enrollment.status = Enrollment.Status.APPROVED
            enrollment.save(actor=self.coach, update_fields=["status"])
        self.assertEqual(enrollment.logs.last().to_status, Enrollment.Status.APPROVED)

    def test_start_of_season_disables_decision_and_cancellation(self):
        enrollment = self.apply()
        season_start = timezone.make_aware(datetime.combine(self.group.starts_on, time.min))
        with patch("enrollments.models.timezone.now", return_value=season_start):
            for status, actor in [
                (Enrollment.Status.APPROVED, self.coach), (Enrollment.Status.CANCELLED, self.participant)
            ]:
                with self.subTest(status=status), self.assertRaises(ValidationError) as error:
                    enrollment.status = status
                    enrollment.save(actor=actor, update_fields=["status"])
                self.assertEqual(error.exception.code, "season_started")
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, Enrollment.Status.PENDING)
        self.assertEqual(enrollment.logs.count(), 1)

    def test_only_assigned_coach_decides_and_owner_cancels(self):
        enrollment = self.apply()
        other_coach = self.make_user("other-coach", Role.COACH)
        other_participant = self.make_user("other-participant", Role.PARTICIPANT)
        for status, actor in [
            (Enrollment.Status.APPROVED, other_coach), (Enrollment.Status.CANCELLED, other_participant)
        ]:
            enrollment.status = status
            with self.subTest(status=status), self.assertRaises(ValidationError) as error:
                enrollment.save(actor=actor, update_fields=["status"])
            self.assertEqual(error.exception.code, "permission_denied")
        self.assertEqual(enrollment.logs.count(), 1)

    def test_rejection_requires_trimmed_reason_and_is_terminal(self):
        enrollment = self.apply()
        enrollment.status = Enrollment.Status.REJECTED
        with self.assertRaises(ValidationError) as error:
            enrollment.save(actor=self.coach, reason="  ", update_fields=["status"])
        self.assertIn("reason", error.exception.message_dict)

        enrollment.save(actor=self.coach, reason="  Не подходит уровень.  ", update_fields=["status"])
        self.assertEqual(enrollment.logs.last().reason, "Не подходит уровень.")
        enrollment.status = Enrollment.Status.CANCELLED
        with self.assertRaises(ValidationError) as error:
            enrollment.save(actor=self.participant, update_fields=["status"])
        self.assertEqual(error.exception.code, "invalid_transition")
        self.assertEqual(enrollment.logs.count(), 2)

    def test_approval_and_new_application_cannot_overbook_and_cancellation_releases_place(self):
        self.group.capacity = 1
        self.group.save()
        other = self.make_user("other", Role.PARTICIPANT)
        first = self.apply()
        second = self.apply(other)
        first.status = Enrollment.Status.APPROVED
        first.save(actor=self.coach, update_fields=["status"])
        self.assertEqual(self.group.spots_available, 0)

        second.status = Enrollment.Status.APPROVED
        with self.assertRaises(ValidationError) as error:
            second.save(actor=self.coach, update_fields=["status"])
        self.assertEqual(error.exception.code, "group_full")
        newcomer = self.make_user("newcomer", Role.PARTICIPANT)
        with self.assertRaises(ValidationError) as error:
            self.apply(newcomer)
        self.assertEqual(error.exception.code, "group_full")

        first.status = Enrollment.Status.CANCELLED
        first.save(actor=self.participant, update_fields=["status"])
        self.assertEqual(self.group.spots_available, 1)
        second.save(actor=self.coach, update_fields=["status"])
        self.assertEqual(self.group.spots_available, 0)
        self.assertEqual(self.group.confirmed_count(), 1)

    def test_capacity_cannot_drop_below_confirmed_enrollments(self):
        other = self.make_user("other", Role.PARTICIPANT)
        for participant in (self.participant, other):
            enrollment = self.apply(participant)
            enrollment.status = Enrollment.Status.APPROVED
            enrollment.save(actor=self.coach, update_fields=["status"])
        self.group.capacity = 1
        with self.assertRaises(ValidationError) as error:
            self.group.save(update_fields=["capacity"])
        self.assertEqual(error.exception.error_dict["capacity"][0].code, "capacity_below_confirmed")
        self.group.refresh_from_db()
        self.assertEqual(self.group.capacity, 2)

    def test_failure_to_write_history_rolls_back_status_change(self):
        enrollment = self.apply()
        enrollment.status = Enrollment.Status.APPROVED
        with patch.object(EnrollmentLog, "save", side_effect=IntegrityError("test failure")):
            with self.assertRaises(IntegrityError):
                enrollment.save(actor=self.coach, update_fields=["status"])
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, Enrollment.Status.PENDING)
        self.assertEqual(enrollment.logs.count(), 1)

    def test_linked_group_and_participant_remain_protected(self):
        self.apply()
        for record in [self.group, self.participant]:
            with self.subTest(model=type(record)), self.assertRaises(ProtectedError):
                record.delete()

    def test_no_status_change_does_not_duplicate_history(self):
        enrollment = self.apply()
        enrollment.save()
        self.assertEqual(enrollment.logs.count(), 1)
        with self.assertRaises(ValidationError):
            Enrollment.objects.filter(pk=enrollment.pk).update(status=Enrollment.Status.APPROVED)


class EnrollmentAdminTests(GroupTestCase):
    def test_application_and_history_are_visible_and_cannot_be_edited_by_admin(self):
        enrollment = Enrollment.objects.create(group=self.group, participant=self.participant)
        log = enrollment.logs.get()
        admin = get_user_model().objects.create_superuser(username="admin")
        self.client.force_login(admin)

        for model, record in [("enrollment", enrollment), ("enrollmentlog", log)]:
            with self.subTest(model=model):
                url = reverse(f"admin:enrollments_{model}_change", args=[record.pk])
                self.assertContains(self.client.get(url), "На рассмотрении")
                self.assertEqual(self.client.post(url, {"status": Enrollment.Status.APPROVED}).status_code, 403)

        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, Enrollment.Status.PENDING)
        self.assertEqual(enrollment.logs.count(), 1)
