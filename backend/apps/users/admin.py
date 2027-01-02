from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from apps.users import artist_link_services
from apps.users.models import ArtistLink, User
from apps.users.services import invalidate_profile_on_commit, recompute_trust_levels
from common.admin_save import save_changed_fields
from common.errors import RuleViolation


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    list_display = (
        *BaseUserAdmin.list_display,
        "trust_level",
        "is_verified_artist",
        "deletion_requested_at",
    )
    list_filter = (*BaseUserAdmin.list_filter, "trust_level", "is_verified_artist")
    fieldsets = (
        *BaseUserAdmin.fieldsets,
        # People can't change it themselves. An account locked for its age also needs "Active".
        ("Age", {"fields": ("date_of_birth",)}),
        (
            "Integrity",
            {
                "fields": (
                    "trust_level",
                    "trust_level_updated_at",
                    "is_verified_artist",
                    "apex_banned_until",
                    "reports_upheld",
                    "reports_rejected",
                )
            },
        ),
        ("Deletion", {"fields": ("deletion_requested_at",)}),
    )
    # The trust level is computed (nightly task or the action below); report counts come from
    # resolved reports and the ban from strikes.
    readonly_fields = (
        "trust_level",
        "trust_level_updated_at",
        "apex_banned_until",
        "reports_upheld",
        "reports_rejected",
        "deletion_requested_at",
    )
    actions = ["recompute_trust_level"]

    def save_model(self, request, obj, form, change):
        # Only the edited fields, so a stale form can't undo a nightly trust_level update.
        save_changed_fields(obj, form, change)
        if change and "is_verified_artist" in form.changed_data:
            recompute_trust_levels(User.objects.filter(pk=obj.pk))
            invalidate_profile_on_commit(obj.username)

    @admin.action(description="Recompute trust level", permissions=["change"])
    def recompute_trust_level(self, request, queryset):
        changed = recompute_trust_levels(queryset)
        self.message_user(request, f"Recomputed trust levels; {changed} changed.")


@admin.register(ArtistLink)
class ArtistLinkAdmin(ModelAdmin):
    """Open the profile, look for the code in its bio, then approve or reject."""

    list_display = (
        "handle",
        "platform",
        "user",
        "profile_link",
        "verification_code",
        "status",
        "created_at",
    )
    list_filter = ("status", "platform")
    search_fields = ("handle", "user__username", "verification_code")
    list_select_related = ("user",)
    ordering = ("created_at",)
    # Users add links; admins only decide, through the actions below.
    readonly_fields = [f.name for f in ArtistLink._meta.fields]
    actions = ["approve_links", "reject_links"]

    @admin.display(description="Profile")
    def profile_link(self, obj):
        return format_html(
            '<a href="{0}" target="_blank" rel="noopener noreferrer">{0}</a>', obj.profile_url
        )

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        # Nothing is editable; a full save would write back the status the form loaded.
        save_changed_fields(obj, form, change)

    def delete_model(self, request, obj):
        self._delete_link(obj.pk)

    def delete_queryset(self, request, queryset):
        for pk in list(queryset.values_list("pk", flat=True)):
            self._delete_link(pk)

    def _delete_link(self, pk) -> None:
        try:
            artist_link_services.delete_link(pk)
        except RuleViolation as exc:
            if exc.code != "not_found":  # otherwise its owner deleted it in the meantime
                raise

    def _decide(self, request, queryset, decide, done: str) -> None:
        count = 0
        for link in queryset:
            try:
                decide(link.pk)
            except RuleViolation as exc:
                self.message_user(request, f"{link}: {exc.message}", messages.ERROR)
                continue
            self.log_change(request, link, done)
            count += 1
        if count:
            self.message_user(request, f"{done} {count} link(s).")

    @admin.action(description="Approve selected links", permissions=["change"])
    def approve_links(self, request, queryset):
        def approve(pk):
            artist_link_services.approve_link(pk, by=request.user)

        self._decide(request, queryset, approve, "Approved")

    @admin.action(
        description="Reject selected links (revokes verified ones)", permissions=["change"]
    )
    def reject_links(self, request, queryset):
        self._decide(request, queryset, artist_link_services.reject_link, "Rejected")
