"""Проверка двух одновременных решений на отдельной файловой SQLite."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

import django
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connections


def check_last_place():
    from django.contrib.auth.models import User

    from entries.models import Entry, Team
    from events.test_data import create_tournament

    call_command("migrate", interactive=False, verbosity=0)
    event = create_tournament()
    event.capacity = 1
    event.save()
    ids = []
    for name in ("anna", "ilya"):
        user = User.objects.create_user(username=name)
        team = Team.objects.create(name=name, captain=user)
        ids.append(Entry.objects.create(event=event, applicant=user, team=team).pk)

    barrier = Barrier(2, timeout=10)

    def approve(pk):
        try:
            entry = Entry.objects.get(pk=pk)
            entry.status = Entry.Status.APPROVED
            barrier.wait()
            try:
                entry.save(actor=event.organizer, update_fields=["status"])
            except ValidationError as error:
                if error.message_dict != {"status": ["Свободных мест нет."]}:
                    raise
                return False
            return True
        finally:
            connections.close_all()

    # В каждом потоке Django открывает собственное соединение с файлом.
    with ThreadPoolExecutor(max_workers=2) as pool:
        decisions = list(pool.map(approve, ids))
    approved = event.entries.get(status=Entry.Status.APPROVED)
    pending = event.entries.get(status=Entry.Status.PENDING)
    if sum(decisions) != 1 or approved.logs.count() != 2 or pending.logs.count() != 1:
        raise AssertionError("Нарушена целостность допуска или истории заявок.")
    print("OK. Две заявки, одно место. Одно одобрение, один отказ в операции.")
    print("Одобренная заявка имеет две записи истории, ожидающая — одну.")


if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "server.test_settings"
    with TemporaryDirectory() as directory:
        settings.DATABASES["default"]["NAME"] = Path(directory) / "concurrent.sqlite3"
        django.setup()
        try:
            check_last_place()
        finally:
            connections.close_all()
