from django.test import SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(CORS_ALLOWED_ORIGINS=["http://127.0.0.1:5173"])
class HealthTests(SimpleTestCase):
    def test_public_health_check(self):
        origin = "http://127.0.0.1:5173"
        response = self.client.get(reverse("health"), HTTP_ORIGIN=origin)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response["Access-Control-Allow-Origin"], origin)

    def test_untrusted_origin_gets_no_cors_permission(self):
        response = self.client.get(reverse("health"), HTTP_ORIGIN="https://example.org")
        self.assertNotIn("Access-Control-Allow-Origin", response)

    def test_health_is_read_only(self):
        self.assertEqual(self.client.post(reverse("health")).status_code, 405)
