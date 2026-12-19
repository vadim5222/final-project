from django.contrib import admin

from .models import ScheduleSlot, Section, Sport, TrainingGroup, Venue


@admin.register(Sport)
class SportAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ["name", "address"]
    search_fields = ["name", "address"]


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ["name", "sport", "is_published"]
    list_filter = ["is_published", "sport"]
    search_fields = ["name", "sport__name", "description"]
    list_select_related = ["sport"]
    autocomplete_fields = ["sport"]
    ordering = ["name", "pk"]


class ScheduleSlotInline(admin.TabularInline):
    model = ScheduleSlot
    extra = 0


@admin.register(TrainingGroup)
class TrainingGroupAdmin(admin.ModelAdmin):
    list_display = ["name", "section", "coach", "starts_on", "is_open", "availability"]
    list_filter = ["is_open", "level", "section__sport", "starts_on"]
    search_fields = ["name", "section__name", "coach__username", "venue__name"]
    list_select_related = ["section", "coach", "venue"]
    autocomplete_fields = ["section", "venue", "coach"]
    ordering = ["starts_on", "name", "pk"]
    inlines = [ScheduleSlotInline]

    def get_queryset(self, request):
        return super().get_queryset(request).with_availability()

    @admin.display(description="Свободно / всего")
    def availability(self, group):
        return f"{group.spots_available} / {group.capacity}"


@admin.register(ScheduleSlot)
class ScheduleSlotAdmin(admin.ModelAdmin):
    list_display = ["group", "weekday", "starts_at", "ends_at"]
    list_filter = ["weekday", "group__section"]
    search_fields = ["group__name", "group__section__name"]
    list_select_related = ["group__section"]
    autocomplete_fields = ["group"]
    ordering = ["weekday", "starts_at", "pk"]
