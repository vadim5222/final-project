from django import forms
from django.contrib import admin

from .models import Entry, EntryLog, Team


class TeamAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "captain"]
    search_fields = ["name", "captain__username"]
    list_filter = ["captain"]
    ordering = ["name"]


class EntryAdminForm(forms.ModelForm):
    reason = forms.CharField(
        label="Причина отказа",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Заполните при отклонении заявки. Причина сохранится в истории.",
    )

    class Meta:
        model = Entry
        fields = ["event", "applicant", "team", "status", "reason"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "status" not in self.fields:  # Просмотр без права изменения.
            return
        if self.instance.pk:
            # История и результаты относятся к исходному участнику и мероприятию.
            for name in ("event", "applicant", "team"):
                self.fields[name].disabled = True
        if not self.instance.pk or self.instance.status != Entry.Status.PENDING:
            self.fields["status"].choices = [
                (self.instance.status, self.instance.get_status_display())
            ]
            self.fields["reason"].widget = forms.HiddenInput()

    def clean(self):
        data = super().clean()
        if "status" in data:
            old_status = self.instance.status if self.instance.pk else None
            Entry.validate_status_change(old_status, data["status"], data.get("reason", ""))
        return data


class EntryAdmin(admin.ModelAdmin):
    form = EntryAdminForm
    list_display = ["id", "event", "applicant", "team", "status", "created_at"]
    search_fields = ["event__title", "applicant__username", "team__name"]
    list_filter = ["status", "event", "created_at"]
    ordering = ["-created_at"]

    def save_model(self, request, obj, form, change):
        obj.save(actor=request.user, reason=form.cleaned_data["reason"])


class EntryLogAdmin(admin.ModelAdmin):
    list_display = ["entry", "actor", "old_status", "new_status", "reason", "changed_at"]
    list_select_related = ["entry__event", "entry__applicant", "entry__team", "actor"]
    search_fields = [
        "entry__event__title",
        "entry__applicant__username",
        "entry__team__name",
        "actor__username",
        "reason",
    ]
    list_filter = ["new_status", "changed_at"]
    ordering = ["-changed_at", "-pk"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Team, TeamAdmin)
admin.site.register(Entry, EntryAdmin)
admin.site.register(EntryLog, EntryLogAdmin)
