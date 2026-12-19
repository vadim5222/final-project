from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from sections.tests import GroupTestCase

from .roles import Role


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AuthenticationTests(APITestCase):
    registration = {"username": "anna", "password": "Cours3-Swim-r00m!"}

    def test_registration_login_refresh_and_profile(self):
        created = self.client.post(reverse("register"), self.registration, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["role"], Role.PARTICIPANT)
        self.assertNotIn("password", created.json())
        user = get_user_model().objects.get(username="anna")
        self.assertTrue(user.check_password(self.registration["password"]))

        credentials = self.client.post(reverse("login"), self.registration, format="json")
        self.assertEqual(credentials.status_code, 200)
        self.assertEqual(set(credentials.json()), {"access", "refresh"})
        tokens = credentials.json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get(reverse("me")).json(), created.json())

        refreshed = self.client.post(reverse("refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.json()['access']}")
        self.assertEqual(self.client.get(reverse("me")).status_code, 200)

    def test_registration_rejects_role_password_and_duplicate_username(self):
        forbidden = self.client.post(reverse("register"), self.registration | {"role": "admin"}, format="json")
        self.assertEqual(forbidden.status_code, 400)
        self.assertIn("role", forbidden.json()["fields"])
        weak = self.client.post(reverse("register"), self.registration | {"password": "123"}, format="json")
        self.assertEqual(weak.status_code, 400)
        self.assertIn("password", weak.json()["fields"])
        self.client.post(reverse("register"), self.registration, format="json")
        duplicate = self.client.post(reverse("register"), self.registration, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("username", duplicate.json()["fields"])

    def test_wrong_password_and_missing_credentials_return_expected_errors(self):
        self.client.post(reverse("register"), self.registration, format="json")
        refused = self.client.post(reverse("login"), self.registration | {"password": "incorrect"}, format="json")
        self.assertEqual((refused.status_code, refused.json()["code"]), (401, "invalid_credentials"))
        me = self.client.get(reverse("me"))
        self.assertEqual((me.status_code, me.json()["code"]), (401, "authentication_required"))
        self.assertIn("Bearer", me["WWW-Authenticate"])

    def test_expired_access_and_wrong_token_types_are_rejected(self):
        self.client.post(reverse("register"), self.registration, format="json")
        tokens = self.client.post(reverse("login"), self.registration, format="json").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['refresh']}")
        me = self.client.get(reverse("me"))
        self.assertEqual((me.status_code, me.json()["code"]), (401, "token_invalid"))
        refresh = self.client.post(reverse("refresh"), {"refresh": tokens["access"]}, format="json")
        self.assertEqual((refresh.status_code, refresh.json()["code"]), (401, "token_invalid"))
        expired = AccessToken(tokens["access"])
        expired.set_exp(lifetime=timedelta(seconds=-1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {expired}")
        self.assertEqual(self.client.get(reverse("me")).json()["code"], "token_invalid")

    def test_refresh_for_deleted_user_returns_401(self):
        self.client.post(reverse("register"), self.registration, format="json")
        tokens = self.client.post(reverse("login"), self.registration, format="json").json()
        get_user_model().objects.get(username="anna").delete()
        refreshed = self.client.post(reverse("refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual((refreshed.status_code, refreshed.json()["code"]), (401, "token_invalid"))

    def test_password_spaces_are_preserved_and_inactive_accounts_cannot_refresh(self):
        credentials = self.registration | {"password": "  Cours3-Swim-r00m!  "}
        self.assertEqual(self.client.post(reverse("register"), credentials, format="json").status_code, 201)
        login = self.client.post(reverse("login"), credentials, format="json")
        self.assertEqual(login.status_code, 200)
        get_user_model().objects.filter(username="anna").update(is_active=False)
        refresh = self.client.post(reverse("refresh"), {"refresh": login.json()["refresh"]}, format="json")
        self.assertEqual((refresh.status_code, refresh.json()["code"]), (401, "token_invalid"))


class UserRoleTests(GroupTestCase):
    client_class = APIClient

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = cls.make_user("api-admin", Role.ADMIN)

    def test_non_admin_cannot_list_or_assign_roles(self):
        self.client.force_authenticate(self.participant)
        self.assertEqual(self.client.get(reverse("user-list")).status_code, 403)
        self.assertEqual(self.client.patch(
            reverse("user-role", args=[self.participant.pk]), {"role": "admin"}, format="json",
        ).status_code, 403)

    def test_role_changes_are_applied_to_an_already_issued_access_token(self):
        token = AccessToken.for_user(self.participant)
        extra, _ = Group.objects.get_or_create(name="other-permission")
        self.participant.groups.add(extra)
        self.client.force_authenticate(self.admin)
        changed = self.client.patch(
            reverse("user-role", args=[self.participant.pk]), {"role": "coach"}, format="json"
        )
        self.assertEqual((changed.status_code, changed.json()["role"]), (200, Role.COACH))
        self.assertSetEqual(
            set(self.participant.groups.values_list("name", flat=True)), {Role.COACH, extra.name}
        )
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.get(reverse("me")).json()["role"], Role.COACH)
        self.assertEqual(self.client.get(reverse("coach-enrollments")).status_code, 200)

    def test_assigned_coach_and_superuser_roles_are_protected(self):
        self.client.force_authenticate(self.admin)
        coach = self.client.patch(
            reverse("user-role", args=[self.coach.pk]), {"role": "participant"}, format="json",
        )
        self.assertEqual((coach.status_code, coach.json()["code"]), (409, "coach_assigned"))
        root = get_user_model().objects.create_superuser(username="root")
        root_role = self.client.patch(
            reverse("user-role", args=[root.pk]), {"role": "participant"}, format="json",
        )
        self.assertEqual((root_role.status_code, root_role.json()["code"]), (409, "protected_account"))
