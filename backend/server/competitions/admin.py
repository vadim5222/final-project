from django import forms
from django.contrib import admin

from .models import Match, PersonalResult


class ResultAdmin(admin.ModelAdmin):
    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and not (obj and obj.is_published())

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and not (obj and obj.is_published())


class PersonalResultAdmin(ResultAdmin):
    list_select_related = ["entry__event", "entry__team", "entry__applicant"]
    list_display = ["entry", "place", "performance"]
    search_fields = ["entry__event__title", "entry__applicant__username", "performance"]
    list_filter = ["entry__event"]
    ordering = ["entry__event__title", "place"]


class MatchForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        home = data.get("home_entry")
        if home and home.event.bracket.exists():
            raise forms.ValidationError("Заполняйте результаты в турнирной сетке.")
        return data


class MatchAdmin(ResultAdmin):
    form = MatchForm

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and not (obj and hasattr(obj, "game"))

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and not (obj and hasattr(obj, "game"))

    list_select_related = [
        "home_entry__event", "home_entry__team", "home_entry__applicant",
        "away_entry__event", "away_entry__team", "away_entry__applicant",
    ]
    list_display = ["id", "home_entry", "away_entry", "home_score", "away_score"]
    search_fields = ["home_entry__event__title", "home_entry__team__name", "away_entry__team__name"]
    list_filter = ["home_entry__event"]
    ordering = ["-id"]


admin.site.register(PersonalResult, PersonalResultAdmin)
admin.site.register(Match, MatchAdmin)
