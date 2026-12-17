from django.contrib import admin

from .models import Entry, EntryLog, Team


class TeamAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "captain"]
    search_fields = ["name", "captain__username"]
    list_filter = ["captain"]
    ordering = ["name"]


class EntryAdmin(admin.ModelAdmin):
    list_display = ["id", "event", "applicant", "team", "status", "created_at"]
    search_fields = ["event__title", "applicant__username", "team__name"]
    list_filter = ["status", "event", "created_at"]
    ordering = ["-created_at"]


class EntryLogAdmin(admin.ModelAdmin):
    list_display = ["entry", "actor", "old_status", "new_status", "changed_at"]
    search_fields = [
        "entry__event__title",
        "entry__applicant__username",
        "entry__team__name",
        "actor__username",
        "reason",
    ]
    list_filter = ["new_status", "changed_at"]
    ordering = ["-changed_at"]


admin.site.register(Team, TeamAdmin)
admin.site.register(Entry, EntryAdmin)
admin.site.register(EntryLog, EntryLogAdmin)
