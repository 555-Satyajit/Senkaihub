from collections.abc import Callable

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from unfold.admin import ModelAdmin

from apps.clans import safety_services
from apps.clans.models import (
    Clan,
    ClanApplication,
    ClanBan,
    ClanEvent,
    ClanFocus,
    ClanMembership,
    ClanVault,
)
from common.errors import RuleViolation


class ReadOnlyAdmin(ModelAdmin):
    """View only: member counts, roles and history stay right only when the services write them."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class DeletedWithUserAdmin(ReadOnlyAdmin):
    """Rows that go when their user is deleted, and can't be deleted on their own.

    Django refuses to delete a user unless the admin may also delete what goes with them, so the
    permission is given here and every way to use it on a single row is closed.
    """

    def has_delete_permission(self, request, obj=None):
        return request.user.has_perm("users.delete_user")

    def delete_view(self, request, object_id, extra_context=None):
        raise PermissionDenied

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = {**(extra_context or {}), "show_delete": False}
        return super().change_view(request, object_id, form_url, extra_context)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions


@admin.register(ClanFocus)
class ClanFocusAdmin(ModelAdmin):
    """Switch a tag off to retire it: one that clans use can't be deleted."""

    list_display = ("name", "slug", "is_active", "order")
    list_editable = ("is_active", "order")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")

    def get_readonly_fields(self, request, obj=None):
        return ("slug",) if obj else ()

    def get_prepopulated_fields(self, request, obj=None):
        return {} if obj else {"slug": ("name",)}


@admin.register(Clan)
class ClanAdmin(ReadOnlyAdmin):
    list_display = ("name", "tag", "status", "focus", "join_policy", "member_count", "created_at")
    list_filter = ("status", "focus", "join_policy")
    list_select_related = ("focus",)
    search_fields = ("name", "tag", "created_by__username")
    actions = ["suspend", "unsuspend", "reset_name", "clear_images"]

    def has_moderate_permission(self, request):
        # has_change_permission is off for everyone: these actions are the only way to change one.
        return request.user.has_perm("clans.change_clan")

    def _run(self, request, queryset, service: Callable, done: str) -> None:
        """Run a safety service on each clan; it returns something falsy if nothing changed."""
        changed = 0
        for clan in queryset:
            try:
                result = service(clan.pk, by=request.user)
            except RuleViolation as exc:
                self.message_user(request, f"{clan}: {exc.message}", messages.ERROR)
                continue
            if result:
                self.log_change(request, clan, done)
                changed += 1
        self.message_user(request, f"{done}: {changed} clan(s).")

    @admin.action(description="Suspend", permissions=["moderate"])
    def suspend(self, request, queryset):
        self._run(request, queryset, safety_services.suspend_clan, "Suspended")

    @admin.action(description="Lift the suspension", permissions=["moderate"])
    def unsuspend(self, request, queryset):
        self._run(request, queryset, safety_services.unsuspend_clan, "Suspension lifted")

    @admin.action(description="Reset the name to “Clan {id}”", permissions=["moderate"])
    def reset_name(self, request, queryset):
        self._run(request, queryset, safety_services.reset_name, "Name reset")

    @admin.action(description="Clear the crest and banner", permissions=["moderate"])
    def clear_images(self, request, queryset):
        self._run(request, queryset, safety_services.clear_images, "Images cleared")


@admin.register(ClanMembership)
class ClanMembershipAdmin(DeletedWithUserAdmin):
    list_display = ("user", "clan", "role", "joined_at")
    list_filter = ("role",)
    list_select_related = ("user", "clan")
    search_fields = ("clan__name", "clan__tag", "user__username")


@admin.register(ClanApplication)
class ClanApplicationAdmin(DeletedWithUserAdmin):
    list_display = ("user", "clan", "status", "decided_by", "created_at", "decided_at")
    list_filter = ("status",)
    list_select_related = ("user", "clan", "decided_by")
    search_fields = ("clan__name", "clan__tag", "user__username")


@admin.register(ClanBan)
class ClanBanAdmin(DeletedWithUserAdmin):
    list_display = ("user", "clan", "banned_by", "reason", "created_at")
    list_select_related = ("user", "clan", "banned_by")
    search_fields = ("clan__name", "clan__tag", "user__username")


@admin.register(ClanEvent)
class ClanEventAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "clan", "kind", "actor", "target")
    list_filter = ("kind",)
    list_select_related = ("clan", "actor", "target")
    search_fields = ("clan__name", "clan__tag", "actor__username", "target__username")


@admin.register(ClanVault)
class ClanVaultAdmin(ReadOnlyAdmin):
    """Never deletable here: a vault's posts are its members' work, and would go with it."""

    list_display = ("series", "clan", "created_by", "created_at", "archived_at")
    list_select_related = ("series", "clan", "created_by")
    search_fields = ("series__title", "clan__name", "clan__tag")
