from entries.models import Attendance, Entry
from events.models import Event
from server.api_test import ApiCase


class TicketTests(ApiCase):
    def setUp(self):
        self.entry_url = self.apply_for_event(self.anna)
        self.ticket = self.entry_url + "ticket/"
        self.check = self.url + "check-in/"
        self.manual = {"entry_id": Entry.objects.get().pk}

    def approve(self):
        self.request_api(self.owner, "post", self.entry_url + "approve/", {})
        return self.request_api(self.anna, "get", self.ticket)["code"]

    def test_only_approved_participant_gets_code(self):
        self.request_api(self.anna, "get", self.ticket, expected=409)
        self.request_api(self.owner, "post", self.check, self.manual, 409)
        self.approve()
        for other in (self.ilya, self.owner, self.admin):
            self.request_api(other, "get", self.ticket, expected=403)
        self.request_api(None, "get", self.ticket, expected=401)
        self.assertNotIn("code", self.request_api(self.owner, "get", self.url + "entries/")["results"][0])

    def test_signature_event_and_access(self):
        code = self.approve()
        for other in (self.anna, self.other_owner):
            self.request_api(other, "post", self.check, {"code": code}, 403)
        for data in ({}, {"code": "invalid"}, {"code": code + "a"}, {"code": code, **self.manual}):
            self.request_api(self.owner, "post", self.check, data, 400)
        self.event.pk = None
        self.event.save()
        check = f"/api/events/{self.event.pk}/check-in/"
        error = self.request_api(self.owner, "post", check, {"code": code}, 400)
        self.assertEqual(error["code"], "wrong_event")
        self.request_api(self.owner, "post", check, self.manual, 404)
        self.assertFalse(Attendance.objects.exists())

    def test_scan_once_and_consistent_status(self):
        code = self.approve()
        mark = self.request_api(self.owner, "post", self.check, {"code": code}, 201)
        self.assertIsNotNone(mark["checked_in_at"])
        self.assertEqual(Attendance.objects.get().checked_by, self.owner)
        for data in ({"code": code}, self.manual):
            result = self.request_api(self.admin, "post", self.check, data, 409)
            self.assertEqual(result["code"], "already_checked_in")
        self.assertIsNone(self.request_api(self.anna, "get", self.ticket)["code"])
        self.assertEqual(Attendance.objects.count(), 1)
        self.assertEqual(self.request_api(self.anna, "get", "/api/entries/")["results"][0]["checked_in_at"],
                         mark["checked_in_at"])

    def test_manual_check_and_finished(self):
        self.approve()
        self.request_api(self.admin, "post", self.check, self.manual, 201)
        self.event.status = Event.Status.FINISHED
        self.event.save()
        self.request_api(self.admin, "post", self.check, self.manual, 409)
        self.request_api(self.anna, "get", self.ticket, expected=409)
