from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from accounts import views as accounts
from competitions import views as competitions
from competitions.bracket import BracketScore, DrawBracket
from entries import views as entries
from entries.models import Entry
from entries.tickets import CheckInView, TicketView
from events import views as events
from events.addresses import AddressSuggestions
from events.analytics import AnalyticsView

from .views import health

admin.site.site_header = "Старт · Администрирование"
admin.site.site_title = "Старт"
admin.site.index_title = "Управление соревнованиями"

router = SimpleRouter(use_regex_path=False)
router.register("venues", events.VenueViewSet, basename="venue")
router.register("events", events.EventViewSet, basename="event")

api = [
    path("health/", health, name="health"),
    path("auth/register/", accounts.RegisterView.as_view(), name="register"),
    path("auth/login/", accounts.LoginView.as_view(), name="login"),
    path("auth/refresh/", accounts.RefreshView.as_view(), name="refresh"),
    path("auth/me/", accounts.MeView.as_view(), name="me"),
    path("users/", accounts.UserList.as_view(), name="users"),
    path("users/<int:pk>/role/", accounts.RoleView.as_view(), name="user-role"),
    path("stats/", events.StatisticsView.as_view(), name="stats"),
    path("analytics/", AnalyticsView.as_view(), name="analytics"),
    path("venues/suggestions/", AddressSuggestions.as_view(), name="venue-suggestions"),
    path("sports/", events.SportList.as_view(), name="sports"),
    path("teams/", entries.TeamList.as_view(), name="teams"),
    path("entries/", entries.MyEntries.as_view(), name="my-entries"),
    path("events/<int:pk>/entries/", entries.EventEntries.as_view(), name="event-entries"),
    path("entries/<int:pk>/history/", entries.EntryHistory.as_view(), name="entry-history"),
    path("entries/<int:pk>/ticket/", TicketView.as_view(), name="entry-ticket"),
    path("events/<int:pk>/check-in/", CheckInView.as_view(), name="event-check-in"),
    path("events/<int:pk>/bracket/", DrawBracket.as_view(), name="draw-bracket"),
    path("events/<int:pk>/bracket/<int:game_id>/", BracketScore.as_view(), name="bracket-score"),
    path("entries/<int:pk>/result/", competitions.PersonalResultView.as_view(), name="entry-result"),
    path("events/<int:pk>/matches/", competitions.EventMatches.as_view(), name="event-matches"),
    path("matches/<int:pk>/", competitions.MatchDetail.as_view(), name="match-detail"),
    path("events/<int:pk>/finish/", competitions.FinishEvent.as_view(), name="event-finish"),
    path("events/<int:pk>/results/", competitions.EventResults.as_view(), name="event-results"),
    path('sports/<int:pk>/', events.SportDelete.as_view(), name='sports-delete'),
    *router.urls,
]
for action, target in [
    ("withdraw", Entry.Status.WITHDRAWN),
    ("approve", Entry.Status.APPROVED),
    ("reject", Entry.Status.REJECTED),
]:
    api.append(path(
        f"entries/<int:pk>/{action}/",
        entries.EntryDecision.as_view(target=target),
        name=f"entry-{action}",
    ))

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(api)),
]
