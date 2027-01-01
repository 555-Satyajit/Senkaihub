from django.contrib import admin
from django.core.exceptions import PermissionDenied
from unfold.admin import ModelAdmin

from apps.clans.models import Clan, ClanApplication, ClanBan, ClanEvent, ClanMembership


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


@admin.register(Clan)
class ClanAdmin(ReadOnlyAdmin):
    list_display = ("name", "tag", "status", "focus", "join_policy", "member_count", "created_at")
    list_filter = ("status", "focus", "join_policy")
    search_fields = ("name", "tag", "created_by__username")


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
