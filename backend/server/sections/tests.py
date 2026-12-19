from datetime import datetime, time, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.roles import Role, has_role
from enrollments.models import Enrollment, EnrollmentLog

from .models import ScheduleSlot, Section, Sport, TrainingGroup, Venue
from .serializers import TrainingGroupSerializer


class GroupTestCase(TestCase):
    @classmethod
    def make_user(cls, username, role):
        user = get_user_model().objects.create_user(username=username)
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)
        return user

    @classmethod
    def setUpTestData(cls):
        cls.coach = cls.make_user("coach", Role.COACH)
        cls.participant = cls.make_user("participant", Role.PARTICIPANT)
        cls.sport = Sport.objects.create(name="Плавание")
        cls.venue = Venue.objects.create(name="Волна", address="ул. Мира, 10")
        cls.section = Section.objects.create(sport=cls.sport, name="Школа плавания", is_published=True)
        cls.group = cls.make_group()

    @classmethod
    def make_group(cls, **overrides):
        today = timezone.localdate()
        fields = {
            "section": cls.section,
            "venue": cls.venue,
            "coach": cls.coach,
            "name": "Вечерняя",
            "level": TrainingGroup.Level.BEGINNER,
            "capacity": 2,
            "starts_on": today + timedelta(days=14),
            "ends_on": today + timedelta(days=90),
            "enrollment_deadline": timezone.make_aware(datetime.combine(today + timedelta(days=7), time(20))),
            "is_open": True,
        }
        fields.update(overrides)
        return TrainingGroup.objects.create(**fields)


class CatalogModelTests(GroupTestCase):
    def test_reverse_relationships_connect_group_to_catalog_and_coach(self):
        self.assertEqual(self.sport.sections.get(), self.section)
        self.assertEqual(self.section.groups.get(), self.group)
        self.assertEqual(self.venue.groups.get(), self.group)
        self.assertEqual(self.coach.training_groups.get(), self.group)

    def test_duplicate_section_for_same_sport_is_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Section.objects.create(sport=self.sport, name=self.section.name)

    def test_group_name_can_repeat_in_another_season_only(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_group()
        next_group = self.make_group(
            starts_on=self.group.starts_on + timedelta(days=120),
            ends_on=self.group.ends_on + timedelta(days=120),
        )
        self.assertNotEqual(next_group.pk, self.group.pk)

    def test_participant_cannot_be_assigned_as_coach(self):
        self.group.coach = self.participant
        with self.assertRaises(ValidationError) as error:
            self.group.save()
        self.assertIn("coach", error.exception.message_dict)

    def test_zero_capacity_is_rejected_by_validation_and_database(self):
        self.group.capacity = 0
        with self.assertRaises(ValidationError) as error:
            self.group.save()
        self.assertIn("capacity", error.exception.message_dict)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TrainingGroup.objects.filter(pk=self.group.pk).update(capacity=0)

    def test_end_date_cannot_precede_start_date(self):
        self.group.ends_on = self.group.starts_on - timedelta(days=1)
        with self.assertRaises(ValidationError) as error:
            self.group.save()
        self.assertIn("ends_on", error.exception.message_dict)

    def test_intake_deadline_is_compared_to_season_start_in_moscow(self):
        midnight = timezone.make_aware(datetime.combine(self.group.starts_on, time.min))
        self.group.enrollment_deadline = midnight - timedelta(minutes=1)
        self.group.save()
        self.group.enrollment_deadline = midnight
        with self.assertRaises(ValidationError) as error:
            self.group.save()
        self.assertIn("enrollment_deadline", error.exception.message_dict)

    def test_schedule_composite_unique_is_enforced_by_database(self):
        slot = {"group": self.group, "weekday": 2, "starts_at": time(18)}
        ScheduleSlot.objects.create(**slot, ends_at=time(19))
        with self.assertRaises(IntegrityError), transaction.atomic():
            ScheduleSlot.objects.create(**slot, ends_at=time(20))
        ScheduleSlot.objects.create(**(slot | {"weekday": 4}), ends_at=time(20))
        self.assertEqual(self.group.slots.count(), 2)

    def test_schedule_rejects_invalid_weekday_and_interval_at_database_level(self):
        for day, ends in [(8, time(19)), (2, time(18)), (2, time(17))]:
            with self.subTest(day=day, ends=ends):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    ScheduleSlot.objects.create(group=self.group, weekday=day, starts_at=time(18), ends_at=ends)

    def test_referenced_records_are_protected_and_unused_group_removes_its_slots(self):
        slot = ScheduleSlot.objects.create(
            group=self.group, weekday=6, starts_at=time(9), ends_at=time(10)
        )
        for record in [self.sport, self.venue, self.section, self.coach]:
            with self.subTest(model=type(record)), self.assertRaises(ProtectedError):
                record.delete()
        self.group.delete()
        self.assertFalse(ScheduleSlot.objects.filter(pk=slot.pk).exists())
        self.assertTrue(Section.objects.filter(pk=self.section.pk).exists())

    def test_group_serialization_reads_list_and_availability_in_one_query(self):
        self.make_group(name="Дневная")
        enrollment = Enrollment.objects.create(group=self.group, participant=self.participant)
        enrollment.status = Enrollment.Status.APPROVED
        enrollment.save(actor=self.coach, update_fields=["status"])

        groups = TrainingGroup.objects.select_related("section", "venue", "coach").with_availability()
        with self.assertNumQueries(1):
            payload = TrainingGroupSerializer(groups, many=True).data

        availability = {group["name"]: group["spots_available"] for group in payload}
        self.assertEqual(availability, {"Вечерняя": 1, "Дневная": 2})


class CatalogAdminTests(GroupTestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="admin")
        self.client.force_login(self.admin)

    def test_valid_schedule_is_saved_and_invalid_time_range_remains_unsaved(self):
        url = reverse("admin:sections_scheduleslot_add")
        data = {"group": self.group.pk, "weekday": 2, "starts_at": "18:00", "ends_at": "17:00"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("ends_at", response.context["adminform"].form.errors)
        self.assertEqual(self.group.slots.count(), 0)

        response = self.client.post(url, data | {"ends_at": "19:00"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.group.slots.get().ends_at, time(19))

    def test_direct_group_edit_rejects_participant_as_coach_and_zero_capacity(self):
        group = self.group
        deadline = timezone.localtime(group.enrollment_deadline)
        response = self.client.post(reverse("admin:sections_traininggroup_change", args=[group.pk]), {
            "section": group.section_id, "venue": group.venue_id, "coach": self.participant.pk,
            "name": group.name, "level": group.level, "capacity": 0, "is_open": "on",
            "starts_on": group.starts_on.isoformat(), "ends_on": group.ends_on.isoformat(),
            "enrollment_deadline_0": deadline.date().isoformat(),
            "enrollment_deadline_1": deadline.strftime("%H:%M:%S"),
            "slots-TOTAL_FORMS": 0, "slots-INITIAL_FORMS": 0,
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue({"coach", "capacity"}.issubset(response.context["adminform"].form.errors))
        group.refresh_from_db()
        self.assertEqual(group.coach, self.coach)
        self.assertEqual(group.capacity, 2)

    def test_admin_displays_protected_section_instead_of_deleting_it(self):
        url = reverse("admin:sections_section_delete", args=[self.section.pk])
        response = self.client.post(url, {"post": "yes"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["protected"])
        self.assertTrue(Section.objects.filter(pk=self.section.pk).exists())
        self.assertTrue(TrainingGroup.objects.filter(pk=self.group.pk).exists())


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SeedTests(TestCase):
    def test_seed_workflow_reuses_active_season_and_keeps_confirmed_application(self):
        from .management.commands.seed_workflow import GROUP_NAME, SECTION_NAME

        call_command("seed_workflow", stdout=StringIO())
        group = TrainingGroup.objects.get(section__name=SECTION_NAME, name=GROUP_NAME)
        self.assertEqual(group.spots_available, 1)
        self.assertEqual(group.slots.count(), 2)
        enrollment = group.enrollments.get()
        self.assertEqual(enrollment.participant.username, "forma_demo_maksim")
        self.assertEqual(enrollment.status, Enrollment.Status.PENDING)
        enrollment.status = Enrollment.Status.APPROVED
        enrollment.save(actor=group.coach, update_fields=["status"])

        call_command("seed_workflow", stdout=StringIO())
        self.assertEqual(TrainingGroup.objects.filter(section=group.section).count(), 1)
        self.assertEqual(group.spots_available, 0)
        self.assertEqual(group.enrollments.get().logs.count(), 2)

    def test_seed_creates_demo_roles_and_keeps_existing_data_on_retry(self):
        call_command("seed", stdout=StringIO())
        models = [Sport, Venue, Section, TrainingGroup, ScheduleSlot, Enrollment, EnrollmentLog]
        counts = [model.objects.count() for model in models]
        self.assertGreaterEqual(sum(counts[:-1]), 40)
        users = get_user_model().objects
        for suffix, role in [("admin", Role.ADMIN), ("elena", Role.COACH), ("anna", Role.PARTICIPANT)]:
            account = users.get(username=f"forma_demo_{suffix}")
            self.assertTrue(has_role(account, role))
            self.assertTrue(account.has_usable_password())
        self.assertFalse(users.get(username="forma_demo_elena").is_staff)
        group = TrainingGroup.objects.get(section__name="Школа плавания", name="Вечерняя")
        self.assertEqual(group.spots_available, 0)
        self.assertTrue(TrainingGroup.objects.filter(is_open=False).exists())
        self.assertTrue(TrainingGroup.objects.filter(enrollment_deadline__lt=timezone.now()).exists())

        group.is_open = False
        group.save(update_fields=["is_open"])
        call_command("seed", stdout=StringIO())
        self.assertEqual([model.objects.count() for model in models], counts)
        group.refresh_from_db()
        self.assertFalse(group.is_open)
