"""Временный сервер DRF для frontend/tests/integration.test.js."""

import os
import secrets
import sys
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from wsgiref.simple_server import make_server

from django.conf import settings
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from django.db import connections

from check_http import QuietHandler


def seed_catalog():
    from events.management.commands.seed import create_event
    from events.models import Event, Sport

    call_command("seed", stdout=StringIO())
    race = Event.objects.get(title="Забег на 5 км")
    for number in range(12):
        create_event(
            race.organizer, f"Дистанция {number:02}", race.sport, race.venue,
            race.format, Event.Status.PUBLISHED, days=30 + number, capacity=10,
        )
        Sport.objects.create(name=f"Спорт {number:02}")


def serve(application):
    port = 0
    while True:
        with make_server("127.0.0.1", port, application, handler_class=QuietHandler) as server:
            port = server.server_port
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            print(port, flush=True)
            try:
                # Управление доступно только родительскому процессу через stdin.
                for command in sys.stdin:
                    if command.strip() == "seed":
                        seed_catalog()
                        print("ready", flush=True)
                    if command.strip() == "workflow":
                        call_command("seed_workflow", stdout=StringIO())
                        print("ready", flush=True)
                    if command.strip() == "stop":
                        break
                else:
                    return
            finally:
                server.shutdown()
                thread.join()
        print("stopped", flush=True)
        if sys.stdin.readline().strip() != "start":
            return


if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "server.test_settings"
    os.environ["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(48)
    for role in ("ADMIN", "ORGANIZER", "PARTICIPANT"):
        os.environ[f"SEED_{role}_PASSWORD"] = os.environ["TEST_PASSWORD"]

    with TemporaryDirectory() as folder:
        settings.DATABASES["default"]["NAME"] = Path(folder) / "react.sqlite3"
        settings.ALLOWED_HOSTS = ["127.0.0.1"]
        application = get_wsgi_application()
        call_command("migrate", interactive=False, verbosity=0)
        try:
            with patch("events.addresses.photon_addresses", return_value=None):
                serve(application)
        finally:
            connections.close_all()
