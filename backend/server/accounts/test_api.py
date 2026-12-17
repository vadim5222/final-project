from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import RefreshToken

from server.api_test import ApiCase


class AuthenticationTests(ApiCase):
    credentials = {"username": "runner", "password": "Test-only-Run!94720"}

    def test_registration_login_refresh_and_profile(self):
        profile = self.request_api(None, "post", "/api/auth/register/", self.credentials, 201)
        self.assertEqual(profile["role"], "participant")
        self.assertNotIn("password", profile)
        user = User.objects.get(pk=profile["id"])
        self.assertTrue(user.check_password(self.credentials["password"]))
        tokens = self.request_api(None, "post", "/api/auth/login/", self.credentials)
        renewed = self.request_api(None, "post", "/api/auth/refresh/", {"refresh": tokens["refresh"]})
        for token in [tokens["access"], renewed["access"]]:
            response = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION="Bearer " + token)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), profile)

    def test_no_registration_with_privileged_fields_or_weak_password(self):
        for extra in ({"role": "admin"}, {"is_superuser": True}, {"password": "123"}):
            self.request_api(None, "post", "/api/auth/register/", {**self.credentials, **extra}, 400)
        self.assertFalse(User.objects.filter(username="runner").exists())

    def test_duplicate_username(self):
        self.request_api(None, "post", "/api/auth/register/", {**self.credentials, "username": "anna"}, 409)

    def test_invalid_login_missing_token_and_wrong_token_type(self):
        self.request_api(None, "get", "/api/auth/me/", expected=401)
        self.request_api(None, "post", "/api/auth/login/", self.credentials, 401)
        token = RefreshToken.for_user(self.anna)
        for value in ["invalid", str(token.access_token)]:
            self.request_api(None, "post", "/api/auth/refresh/", {"refresh": value}, 401)
        response = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION="Bearer " + str(token))
        self.assertEqual(response.status_code, 401)

    def test_deleted_users_refresh_is_rejected(self):
        token = RefreshToken.for_user(self.anna)
        self.anna.delete()
        self.request_api(None, "post", "/api/auth/refresh/", {"refresh": str(token)}, 401)

    def test_role_changes_are_limited_to_admin_and_applied_to_existing_tokens(self):
        token = str(RefreshToken.for_user(self.anna).access_token)
        url = f"/api/users/{self.anna.pk}/role/"
        self.request_api(self.anna, "post", url, {"role": "organizer"}, 403)
        self.request_api(self.admin, "post", url, {"role": "admin"}, 400)
        self.request_api(self.admin, "post", f"/api/users/{self.admin.pk}/role/", {"role": "participant"}, 403)
        self.request_api(self.admin, "post", url, {"role": "organizer"})
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION="Bearer " + token)
        self.assertEqual(response.json()["role"], "organizer")

    def test_stats_and_user_directory_are_private(self):
        for url in ("/api/users/", "/api/stats/"):
            self.request_api(None, "get", url, expected=401)
            for user in [self.anna, self.owner]:
                self.request_api(user, "get", url, expected=403)
        users = self.request_api(self.admin, "get", "/api/users/?search=ANNA")
        self.assertEqual(users["count"], 1)
        self.assertNotIn("password", users["results"][0])
        entry = self.apply_for_event(self.anna)
        self.request_api(self.owner, "post", entry + "approve/", {})
        stats = self.request_api(self.admin, "get", "/api/stats/")
        self.assertEqual(stats["events"]["published"], 1)
        self.assertEqual(stats["entries"]["approved"], 1)
        self.assertEqual(stats["entries"]["pending"], 0)
