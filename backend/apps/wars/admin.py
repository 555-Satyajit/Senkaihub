from django.contrib import admin, messages
from unfold.admin import ModelAdmin

from apps.clans.admin import ReadOnlyAdmin
from apps.wars import schedule
from apps.wars.models import War, WarEntry, WarMatch, WarRegistration, WarSeason, WarTheme


@admin.register(WarTheme)
class WarThemeAdmin(ModelAdmin):
    list_display = ("title", "is_active", "is_next", "last_used_at")
    list_filter = ("is_active",)
    search_fields = ("title",)
    readonly_fields = ("is_next", "last_used_at")
    actions = ["use_next"]

    @admin.action(description="Use for the next war", permissions=["change"])
    def use_next(self, request, queryset):
        themes = list(queryset[:2])
        if len(themes) != 1 or not themes[0].is_active:
            self.message_user(request, "Pick one active theme.", messages.ERROR)
            return
        theme = schedule.choose_next_theme(themes[0].pk)
        self.log_change(request, theme, "Chosen for the next war")
        self.message_user(request, f"The next war's theme is “{theme}”.")


@admin.register(WarSeason)
class WarSeasonAdmin(ReadOnlyAdmin):
    list_display = ("number", "status", "starts_at", "ends_at")
    list_filter = ("status",)


class WarActionAdmin(ReadOnlyAdmin):
    """Read only: a war is changed by its schedule, and by the actions listed here."""

    def has_moderate_permission(self, request):
        # has_change_permission is off for everyone, so this asks for the permission itself.
        return request.user.has_perm("wars.change_war")


@admin.register(War)
class WarAdmin(WarActionAdmin):
    list_display = ("__str__", "theme", "status", "starts_at", "voting_closes_at", "results_at")
    list_filter = ("status", "season")
    list_select_related = ("season", "theme")
    actions = ["cancel"]

    @admin.action(description="Cancel the war", permissions=["moderate"])
    def cancel(self, request, queryset):
        cancelled = [war for war in queryset if schedule.cancel_war(war.pk)]
        for war in cancelled:
            self.log_change(request, war, "Cancelled")
        self.message_user(request, f"Cancelled {len(cancelled)} war(s).")


@admin.register(WarRegistration)
class WarRegistrationAdmin(ReadOnlyAdmin):
    list_display = ("war", "clan", "registered_by", "created_at")
    list_filter = ("war",)
    list_select_related = ("war", "clan", "registered_by")


@admin.register(WarMatch)
class WarMatchAdmin(ReadOnlyAdmin):
    list_display = ("war", "clan_a", "clan_b", "result")
    list_filter = ("war", "result")
    list_select_related = ("war", "clan_a", "clan_b")


@admin.register(WarEntry)
class WarEntryAdmin(ReadOnlyAdmin):
    list_display = ("war", "clan", "slot", "artist", "post", "created_at")
    list_filter = ("war",)
    list_select_related = ("war", "clan", "artist", "post")
    search_fields = ("clan__name", "artist__username", "post__title")
