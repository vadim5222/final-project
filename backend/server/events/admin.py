from django.contrib import admin

from .models import Event, Sport, Venue


class SportAdmin(admin.ModelAdmin):
    list_display = ["id", "name"]
    search_fields = ["name"]
    list_filter = ["name"]
    ordering = ["name"]


class VenueAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "address"]
    search_fields = ["name", "address"]
    list_filter = ["name"]
    ordering = ["name", "address"]


class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "sport", "format", "venue", "organizer", "starts_at", "status"]
    search_fields = ["title", "sport__name", "venue__name", "organizer__username"]
    list_filter = ["status", "format", "sport", "starts_at"]
    ordering = ["-starts_at"]


admin.site.register(Sport, SportAdmin)
admin.site.register(Venue, VenueAdmin)
admin.site.register(Event, EventAdmin)
