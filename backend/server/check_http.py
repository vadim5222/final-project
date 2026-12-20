"""Повторить три HTTP-сценария на временной базе и вывести протокол Markdown."""

import json
import os
import secrets
from datetime import timedelta
from http.client import HTTPConnection
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from wsgiref.simple_server import WSGIRequestHandler, make_server

from django.conf import settings
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from django.db import connections
from django.utils import timezone


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def redact(body):
    if isinstance(body, list):
        return [redact(item) for item in body]
    if isinstance(body, dict):
        return {
            k: "<скрыто>" if k in {"password", "access", "refresh"} else redact(v)
            for k, v in body.items()
        }
    return body


class Scenarios:
    def __init__(self, port):
        self.port = port
        self.tokens = {}
        self.count = 0

    def request(self, method, path, expected, user=None, body=None):
        headers = {"Accept": "application/json"}
        if user:
            headers["Authorization"] = "Bearer " + self.tokens[user]
        if body is not None:
            headers["Content-Type"] = "application/json"
        client = HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            client.request(method, "/api/" + path, json.dumps(body) if body is not None else None, headers)
            response = client.getresponse()
            raw = response.read()
        finally:
            client.close()
        if response.status != expected:
            raise AssertionError(f"{method} {path} — HTTP {response.status}, ожидался {expected}")
        result = json.loads(raw) if raw else None
        self.count += 1
        print(f"\n### {self.count}. {method} /api/{path}\n")
        print(f"Пользователь — {user or 'гость'}. HTTP **{response.status}**.\n")
        print("~~~http")
        print(f"{method} /api/{path} HTTP/1.1")
        if user:
            print("Authorization: Bearer <скрыто>")
        if body is not None:
            print("Content-Type: application/json\n")
            print(json.dumps(redact(body), ensure_ascii=False))
        print(f"\nHTTP/1.1 {response.status} {response.reason}")
        if result is not None:
            print(json.dumps(redact(result), ensure_ascii=False, indent=2))
        print("~~~")
        return result

    def login(self, username, password):
        tokens = self.request("POST", "auth/login/", 200, body={"username": username, "password": password})
        self.tokens[username] = tokens["access"]
        return tokens["refresh"]

    def run(self, password, race_entry):
        print("# Протокол HTTP-сценариев задания № 14\n")
        print("Запросы к Django через HTTP на отдельной SQLite. Пароли и JWT скрыты.")
        print("\n## 1. Регистрация, обновление JWT и доступ участника")
        runner, owner, admin = "runner_http", "demo_organizer", "demo_admin"
        self.request("GET", "auth/me/", 401)
        self.request("POST", "auth/register/", 201, body={"username": runner, "password": password})
        refresh = self.login(runner, password)
        renewed = self.request("POST", "auth/refresh/", 200, body={"refresh": refresh})
        self.tokens[runner] = renewed["access"]
        profile = self.request("GET", "auth/me/", 200, runner)
        assert profile["role"] == "participant"
        self.request("GET", "stats/", 403, runner)

        print("\n## 2. Создание старта, заявка и решение организатора")
        self.login(admin, os.environ["SEED_ADMIN_PASSWORD"])
        venue = self.request("POST", "venues/", 201, admin, {"name": "Манеж", "address": "Мира, 2"})
        self.login(owner, os.environ["SEED_ORGANIZER_PASSWORD"])
        start = (timezone.localtime() + timedelta(days=3)).replace(microsecond=0)
        draft = self.request("POST", "events/", 201, owner, {
            "title": "Спринт", "sport_id": race_entry.event.sport_id, "venue_id": venue["id"],
            "format": "individual", "capacity": 1, "starts_at": start.isoformat(),
            "deadline": (start - timedelta(days=1)).isoformat(),
        })
        event_path = f"events/{draft['id']}/"
        self.request("GET", event_path, 404)
        self.request("POST", event_path + "publish/", 200, owner, {})
        self.request("POST", event_path + "entries/", 400, runner, {"status": "approved"})
        submitted = self.request("POST", event_path + "entries/", 201, runner, {})
        duplicate = self.request("POST", event_path + "entries/", 409, runner, {})
        assert duplicate["code"] == "duplicate_entry"
        path = f"entries/{submitted['id']}/"
        self.request("POST", path + "approve/", 403, runner, {})
        self.request("GET", event_path + "entries/?status=pending", 200, owner)
        approved = self.request("POST", path + "approve/", 200, owner, {})
        assert approved["available"] == 0
        self.request("POST", path + "approve/", 409, owner, {})
        history = self.request("GET", path + "history/", 200, runner)
        assert [row["new_status"] for row in history["results"]] == ["pending", "approved"]

        print("\n## 3. Публикация результата и общая статистика\n")
        print("Для этого сценария до запуска сервера подготовлен отдельный забег, "
              "который уже начался. Единственный участник допущен.")
        path = f"events/{race_entry.event_id}/"
        result = f"entries/{race_entry.pk}/result/"
        self.request("GET", path + "results/", 404)
        self.request("POST", path + "finish/", 409, owner, {})
        performance = {"place": 1, "performance": "00:03:28"}
        self.request("PUT", result, 201, owner, performance)
        self.request("POST", path + "finish/", 200, owner, {})
        published = self.request("GET", path + "results/", 200)
        assert published["results"][0]["performance"] == performance["performance"]
        self.request("PUT", result, 409, owner, performance)
        self.request("GET", "stats/", 200, admin)
        print(f"\nВсе {self.count} запросов вернули ожидаемые HTTP-коды.")


def prepare_database():
    from django.contrib.auth.models import User

    from entries.models import Entry
    from events.management.commands.seed import create_entry, create_event
    from events.models import Event, Sport, Venue

    call_command("migrate", interactive=False, verbosity=0)
    call_command("seed", stdout=StringIO())
    event, _ = create_event(
        User.objects.get(username="demo_organizer"), "Контрольный забег",
        Sport.objects.get(name="Бег"), Venue.objects.order_by("pk").first(),
        Event.Format.INDIVIDUAL, Event.Status.PUBLISHED, days=-1, capacity=1,
    )
    return create_entry(event, User.objects.get(username="demo_anna"), Entry.Status.APPROVED)


if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "server.test_settings"
    for role in ("ADMIN", "ORGANIZER", "PARTICIPANT"):
        os.environ[f"SEED_{role}_PASSWORD"] = secrets.token_urlsafe(24)
    with TemporaryDirectory() as folder:
        settings.DATABASES["default"]["NAME"] = Path(folder) / "http.sqlite3"
        settings.ALLOWED_HOSTS = ["127.0.0.1"]
        application = get_wsgi_application()
        try:
            race_entry = prepare_database()
            with make_server("127.0.0.1", 0, application, handler_class=QuietHandler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    Scenarios(server.server_port).run(secrets.token_urlsafe(24), race_entry)
                finally:
                    server.shutdown()
                    thread.join()
        finally:
            connections.close_all()
