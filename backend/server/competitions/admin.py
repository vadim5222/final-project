from django.contrib import admin

from .models import Match, PersonalResult


class PersonalResultAdmin(admin.ModelAdmin):
    list_display = ["entry", "place", "performance"]
    search_fields = ["entry__event__title", "entry__applicant__username", "performance"]
    list_filter = ["entry__event"]
    ordering = ["entry__event__title", "place"]


class MatchAdmin(admin.ModelAdmin):
    list_display = ["id", "home_entry", "away_entry", "home_score", "away_score"]
    search_fields = ["home_entry__event__title", "home_entry__team__name", "away_entry__team__name"]
    list_filter = ["home_entry__event"]
    ordering = ["-id"]


admin.site.register(PersonalResult, PersonalResultAdmin)
admin.site.register(Match, MatchAdmin)
