from collections import defaultdict

from django.contrib import admin, messages
from unfold.admin import ModelAdmin

from apps.clans.admin import DeletedWithUserAdmin
from common.errors import RuleViolation

from .clan_report_services import resolve_clan_report
from .member_report_services import remove_reported_comment, resolve_member_report
from .models import ClanReport, IntegritySignal, MemberReport, Report, Strike
from .queue_services import (
    QueueAction,
    decide_post,
    decide_signal,
    evidence_token,
    suggested_strike_reason,
)
from .services import update_resolution_note
from .strike_services import issue_strike, refresh_after_removal, revoke_strike


@admin.register(IntegritySignal)
class IntegritySignalAdmin(ModelAdmin):
    list_display = ("id", "kind", "severity", "status", "post", "subject_user", "created_at")
    list_filter = ("kind", "severity", "status")
    search_fields = ("post__public_id", "subject_user__username")
    list_select_related = ("post", "subject_user")
    # Evidence is written by detectors; admins only add a note and confirm or dismiss.
    readonly_fields = [f.name for f in IntegritySignal._meta.fields if f.name != "resolution_note"]
    actions = ["confirm_signals", "strike_authors", "dismiss_signals"]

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

    def has_strike_permission(self, request):
        return self.has_change_permission(request) and request.user.has_perm(
            "moderation.add_strike"
        )

    @admin.action(description="Confirm + strike author", permissions=["strike"])
    def strike_authors(self, request, queryset):
        """One strike per post, through decide_post, which wants all of a post's open signals."""
        by_post = defaultdict(list)
        open_signals = queryset.filter(status=IntegritySignal.Status.OPEN).select_related("post")
        for signal in open_signals:
            by_post[signal.post_id].append(signal)
        if by_post.pop(None, None):
            self.message_user(
                request, "Skipped signals without a post: no author to strike.", messages.WARNING
            )
        struck = 0
        for post_id, signals in by_post.items():
            reason = suggested_strike_reason(signals, signals[0].post)
            if not reason:
                self.message_user(
                    request,
                    f"Post {post_id}: skipped. Its only evidence is AI use, and it doesn't claim "
                    "to be original work.",
                    messages.WARNING,
                )
                continue
            try:
                decide_post(
                    post_id,
                    QueueAction.STRIKE,
                    by=request.user,
                    seen_evidence=[evidence_token(signal) for signal in signals],
                    strike_reason=reason,
                )
            except RuleViolation as exc:
                hint = (
                    "It has other open signals. Select them all, or use the integrity queue."
                    if exc.code == "new_evidence"
                    else exc.message
                )
                self.message_user(request, f"Post {post_id}: {hint}", messages.ERROR)
                continue
            struck += 1
        if struck:
            self.message_user(request, f"Gave {struck} strike(s).")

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


@admin.register(ClanReport)
class ClanReportAdmin(DeletedWithUserAdmin):
    """Reports about clans. Suspend the clan or reset its name from the clan list."""

    list_display = ("id", "status", "reason", "clan", "note", "reporter", "created_at")
    list_filter = ("status", "reason")
    search_fields = ("clan__name", "clan__tag", "clan__slug", "reporter__username")
    list_select_related = ("clan", "reporter")
    actions = ["confirm_reports", "dismiss_reports"]

    def has_resolve_permission(self, request):
        return request.user.has_perm("moderation.change_clanreport")

    def _resolve(self, request, queryset, *, confirmed: bool) -> None:
        done = "Confirmed" if confirmed else "Dismissed"
        resolved = 0
        for report in queryset:
            if resolve_clan_report(report.pk, confirmed=confirmed, by=request.user):
                self.log_change(request, report, done)
                resolved += 1
        self.message_user(request, f"{done} {resolved} report(s).")

    @admin.action(description="Confirm selected reports", permissions=["resolve"])
    def confirm_reports(self, request, queryset):
        self._resolve(request, queryset, confirmed=True)

    @admin.action(description="Dismiss selected reports", permissions=["resolve"])
    def dismiss_reports(self, request, queryset):
        self._resolve(request, queryset, confirmed=False)


@admin.register(MemberReport)
class MemberReportAdmin(DeletedWithUserAdmin):
    """Reports about people and comments. The text is the one that was reported, even if it has
    been edited or deleted since. Whoever reported it is told the decision."""

    list_display = (
        "id",
        "status",
        "about",
        "reason",
        "person",
        "comment_snapshot",
        "note",
        "reporter",
        "created_at",
    )
    list_filter = ("status", "about", "reason")
    search_fields = ("person__username", "comment_snapshot", "reporter__username")
    list_select_related = ("person", "reporter")
    actions = ["confirm_reports", "dismiss_reports", "remove_comments"]

    def has_resolve_permission(self, request):
        return request.user.has_perm("moderation.change_memberreport")

    def _resolve(self, request, queryset, *, confirmed: bool) -> None:
        done = "Confirmed" if confirmed else "Dismissed"
        resolved = 0
        for report in queryset:
            if resolve_member_report(report.pk, confirmed=confirmed, by=request.user):
                self.log_change(request, report, done)
                resolved += 1
        self.message_user(request, f"{done} {resolved} report(s).")

    @admin.action(description="Confirm selected reports", permissions=["resolve"])
    def confirm_reports(self, request, queryset):
        self._resolve(request, queryset, confirmed=True)

    @admin.action(description="Dismiss selected reports", permissions=["resolve"])
    def dismiss_reports(self, request, queryset):
        self._resolve(request, queryset, confirmed=False)

    @admin.action(description="Confirm, and remove the reported comments", permissions=["resolve"])
    def remove_comments(self, request, queryset):
        removed = 0
        for report in queryset:
            if remove_reported_comment(report, by=request.user):
                self.log_change(request, report, "Removed the comment")
                removed += 1
        self.message_user(request, f"Removed {removed} comment(s).")


@admin.register(Strike)
class StrikeAdmin(ModelAdmin):
    """Add a strike by hand or revoke one. Existing strikes can't be edited."""

    list_display = ("id", "user", "reason", "issued_by", "created_at", "expires_at", "revoked_at")
    list_filter = ("reason", ("revoked_at", admin.EmptyFieldListFilter))
    search_fields = ("user__username",)
    list_select_related = ("user", "issued_by")
    raw_id_fields = ("user",)
    actions = ["revoke_strikes"]

    def get_fields(self, request, obj=None):
        return ("user", "reason") if obj is None else [f.name for f in Strike._meta.fields]

    def get_readonly_fields(self, request, obj=None):
        return () if obj is None else [f.name for f in Strike._meta.fields]

    def has_delete_permission(self, request, obj=None):
        # As for reports: whoever may delete a user may delete what goes with them.
        return super().has_delete_permission(request, obj) or request.user.has_perm(
            "users.delete_user"
        )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.pk = issue_strike(obj.user, obj.reason, by=request.user).pk
            obj.refresh_from_db()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        refresh_after_removal(obj.user_id)

    def delete_queryset(self, request, queryset):
        user_ids = sorted(set(queryset.values_list("user_id", flat=True)))
        super().delete_queryset(request, queryset)
        for user_id in user_ids:
            refresh_after_removal(user_id)

    @admin.action(description="Revoke selected strikes", permissions=["change"])
    def revoke_strikes(self, request, queryset):
        revoked = 0
        for strike in queryset:
            try:
                revoke_strike(strike, request.user)
            except RuleViolation as exc:
                self.message_user(request, f"{strike}: {exc.message}", messages.ERROR)
                continue
            self.log_change(request, strike, "Revoked")
            revoked += 1
        if revoked:
            self.message_user(request, f"Revoked {revoked} strike(s).")
