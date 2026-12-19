from django.contrib import admin

from .models import Enrollment, EnrollmentLog


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class EnrollmentLogInline(admin.TabularInline):
    model = EnrollmentLog
    fields = ["created_at", "actor", "from_status", "to_status", "reason"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj):
        return False


@admin.register(Enrollment)
class EnrollmentAdmin(ReadOnlyAdmin):
    list_display = ["participant", "group", "status", "created_at"]
    list_filter = ["status", "group__section", "created_at"]
    search_fields = ["participant__username", "group__name", "group__section__name"]
    list_select_related = ["participant", "group__section"]
    ordering = ["-created_at", "-pk"]
    inlines = [EnrollmentLogInline]


@admin.register(EnrollmentLog)
class EnrollmentLogAdmin(ReadOnlyAdmin):
    list_display = ["enrollment", "actor", "from_status", "to_status", "created_at"]
    list_filter = ["to_status", "created_at"]
    search_fields = ["enrollment__participant__username", "actor__username"]
    list_select_related = ["actor", "enrollment"]
    ordering = ["-created_at", "-pk"]
