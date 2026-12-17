from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone

from .models import Event, Sport, Venue


def create_tournament():
    starts_at = timezone.now() + timedelta(days=7)
    return Event.objects.create(
        title="Кубок техникума",
        organizer=User.objects.create_user(username="organizer"),
        sport=Sport.objects.create(name="Волейбол"),
        venue=Venue.objects.create(name="Спортзал", address="ул. Мира, 1"),
        format=Event.Format.TEAM,
        deadline=starts_at - timedelta(days=1),
        starts_at=starts_at,
        capacity=8,
        status=Event.Status.PUBLISHED,
    )
