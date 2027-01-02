from django.contrib import admin

from apps.chat.message_services import delete_message_as_admin
from apps.chat.models import ChatMessage, ChatMessageReport, ChatReadState, ChatRoom
from apps.chat.report_services import resolve_report
from apps.clans.admin import DeletedWithUserAdmin, ReadOnlyAdmin


@admin.register(ChatRoom)
class ChatRoomAdmin(ReadOnlyAdmin):
    list_display = ("name", "clan", "min_role", "is_main", "created_at", "archived_at")
    list_filter = ("is_main", "min_role")
    list_select_related = ("clan",)
    search_fields = ("name", "clan__name", "clan__tag")


@admin.register(ChatMessage)
class ChatMessageAdmin(DeletedWithUserAdmin):
    list_display = ("id", "room", "author", "created_at", "deleted_at", "deleted_by")
    list_select_related = ("room", "author", "deleted_by")
    raw_id_fields = ("reply_to",)
    search_fields = ("author__username", "room__clan__name", "room__clan__tag")


@admin.register(ChatReadState)
class ChatReadStateAdmin(DeletedWithUserAdmin):
    """Only here because these rows go with their user."""

    list_display = ("user", "room", "last_read_id")
    list_select_related = ("user", "room")


@admin.register(ChatMessageReport)
class ChatMessageReportAdmin(DeletedWithUserAdmin):
    """Reports about messages. The text is the one that was reported, even if it is gone now."""

    list_display = ("id", "status", "reason", "body_snapshot", "author", "reporter", "created_at")
    list_filter = ("status", "reason")
    list_select_related = ("message__author", "reporter")
    search_fields = ("body_snapshot", "reporter__username", "message__author__username")
    actions = ["confirm_reports", "dismiss_reports", "delete_messages"]

    @admin.display(description="Written by")
    def author(self, report):
        return report.message.author if report.message else None

    def has_resolve_permission(self, request):
        return request.user.has_perm("chat.change_chatmessagereport")

    def _resolve(self, request, queryset, *, confirmed: bool) -> None:
        done = "Confirmed" if confirmed else "Dismissed"
        resolved = 0
        for report in queryset:
            if resolve_report(report.pk, confirmed=confirmed, by=request.user):
                self.log_change(request, report, done)
                resolved += 1
        self.message_user(request, f"{done} {resolved} report(s).")

    @admin.action(description="Confirm selected reports", permissions=["resolve"])
    def confirm_reports(self, request, queryset):
        self._resolve(request, queryset, confirmed=True)

    @admin.action(description="Dismiss selected reports", permissions=["resolve"])
    def dismiss_reports(self, request, queryset):
        self._resolve(request, queryset, confirmed=False)

    @admin.action(description="Delete the reported messages", permissions=["resolve"])
    def delete_messages(self, request, queryset):
        deleted = 0
        for report in queryset.exclude(message=None):
            if delete_message_as_admin(report.message_id, by=request.user, reason=report.reason):
                self.log_change(request, report, "Deleted the message")
                deleted += 1
        self.message_user(request, f"Deleted {deleted} message(s).")
