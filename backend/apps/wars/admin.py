from django import forms
from django.contrib import admin, messages
from django.db.models import Count, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from unfold.forms import ActionForm
from unfold.widgets import UnfoldAdminTextInputWidget

from apps.clans.admin import ReadOnlyAdmin
from apps.wars import schedule, vote_services
from apps.wars.models import (
    War,
    WarDuel,
    WarEntry,
    WarMatch,
    WarRegistration,
    WarSeason,
    WarTheme,
    WarVote,
)
from common.errors import RuleViolation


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


class VoidVotesForm(ActionForm):
    reason = forms.CharField(
        max_length=vote_services.VOID_REASON_MAX,
        required=False,
        label="",
        widget=UnfoldAdminTextInputWidget(
            attrs={"placeholder": "Reason (to void)", "aria-label": "Reason (to void)"}
        ),
    )


@admin.register(WarDuel)
class WarDuelAdmin(ReadOnlyAdmin):
    """Who is ahead. Only admins see this before the results are published."""

    list_display = ("__str__", "match", "entry_a", "entry_b", "votes_a", "votes_b", "voided")
    list_filter = ("match__war",)
    list_select_related = ("match", "entry_a", "entry_b")

    def get_queryset(self, request):
        counted = Q(votes__voided_at__isnull=True)
        return (
            super()
            .get_queryset(request)
            .annotate(
                count_a=Count("votes", filter=counted & Q(votes__choice="a")),
                count_b=Count("votes", filter=counted & Q(votes__choice="b")),
                count_voided=Count("votes", filter=~counted),
            )
        )

    @admin.display(description="Votes A", ordering="count_a")
    def votes_a(self, duel: WarDuel) -> int:
        return duel.count_a

    @admin.display(description="Votes B", ordering="count_b")
    def votes_b(self, duel: WarDuel) -> int:
        return duel.count_b

    @admin.display(description="Voided", ordering="count_voided")
    def voided(self, duel: WarDuel) -> int:
        return duel.count_voided


@admin.register(WarVote)
class WarVoteAdmin(WarActionAdmin):
    """Votes from one address are shown as a group. That is only a hint: a school or a mobile
    network puts many honest people behind one address."""

    action_form = VoidVotesForm
    list_display = ("duel", "choice", "voter", "same_address", "created_at", "voided_at")
    list_display_links = ("duel",)
    list_filter = ("duel__match__war", ("voided_at", admin.EmptyFieldListFilter), "choice")
    list_select_related = ("duel", "voter")
    search_fields = ("=duel__id", "voter__username", "=ip_hash")
    actions = ["void"]

    def get_queryset(self, request):
        group = (
            WarVote.objects.filter(duel=OuterRef("duel"), ip_hash=OuterRef("ip_hash"))
            .exclude(ip_hash="")
            .order_by()
            .values("ip_hash")
            .annotate(size=Count("pk"))
            .values("size")
        )
        votes = super().get_queryset(request).annotate(group_size=Coalesce(Subquery(group), 0))
        return votes.order_by("duel", "-group_size", "ip_hash", "pk")

    @admin.display(description="Same address", ordering="group_size")
    def same_address(self, vote: WarVote) -> str:
        if vote.group_size < 2:
            return "-"
        return format_html(
            '<strong class="text-red-600">{} votes ({})</strong>',
            vote.group_size,
            vote.ip_hash[:6],
        )

    @admin.action(description="Void votes", permissions=["moderate"])
    def void(self, request, queryset):
        votes, reason = list(queryset), request.POST.get("reason", "")
        try:
            count = vote_services.void_votes([v.pk for v in votes], by=request.user, reason=reason)
        except RuleViolation as exc:
            self.message_user(request, exc.message, messages.ERROR)
            return
        for vote in votes:
            self.log_change(request, vote, f"Voided: {reason}")
        self.message_user(request, f"Voided {count} vote(s).")
