from django.contrib import admin
from unfold.admin import ModelAdmin

from common.errors import RuleViolation

from .models import IntegritySignal, Report
from .queue_services import decide_signal
from .services import update_resolution_note


@admin.register(IntegritySignal)
class IntegritySignalAdmin(ModelAdmin):
    list_display = ("id", "kind", "severity", "status", "post", "subject_user", "created_at")
    list_filter = ("kind", "severity", "status")
    search_fields = ("post__public_id", "subject_user__username")
    list_select_related = ("post", "subject_user")
    # Evidence is written by detectors; admins only add a note and confirm or dismiss.
    readonly_fields = [f.name for f in IntegritySignal._meta.fields if f.name != "resolution_note"]
    actions = ["confirm_signals", "dismiss_signals"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        # The note is the only editable field; a full save would rewrite the loaded status too.
        if "resolution_note" in form.changed_data:
            update_resolution_note(obj, form.cleaned_data["resolution_note"])

    def _resolve(self, request, queryset, *, confirmed: bool) -> int:
        resolved = 0
        for signal in queryset.filter(status=IntegritySignal.Status.OPEN):
            try:
                decide_signal(
                    signal, by=request.user, confirmed=confirmed, note=signal.resolution_note
                )
            except RuleViolation:
                continue  # another admin resolved it in the meantime
            resolved += 1
        return resolved

    @admin.action(description="Confirm selected signals", permissions=["change"])
    def confirm_signals(self, request, queryset):
        resolved = self._resolve(request, queryset, confirmed=True)
        self.message_user(request, f"Confirmed {resolved} signal(s).")

    @admin.action(description="Dismiss selected signals", permissions=["change"])
    def dismiss_signals(self, request, queryset):
        resolved = self._resolve(request, queryset, confirmed=False)
        self.message_user(request, f"Dismissed {resolved} signal(s).")


@admin.register(Report)
class ReportAdmin(ModelAdmin):
    """The reports behind a signal. Decisions are made on the signal, in the integrity queue."""

    list_display = ("id", "reason", "post", "reporter", "source_url", "note", "created_at")
    list_filter = ("reason", "signal__status")
    search_fields = ("post__public_id", "reporter__username")
    list_select_related = ("post", "reporter")
    readonly_fields = [f.name for f in Report._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        # Reports go with their post or reporter, and the admin refuses that delete unless this is
        # allowed too. So whoever may delete either one doesn't need delete_report as well.
        return (
            super().has_delete_permission(request, obj)
            or request.user.has_perm("posts.delete_post")
            or request.user.has_perm("users.delete_user")
        )
