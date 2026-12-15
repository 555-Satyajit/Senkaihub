from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from unfold.admin import ModelAdmin

from apps.users.models import User
from apps.users.services import recompute_trust_levels
from common.admin_save import save_changed_fields


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    list_display = (*BaseUserAdmin.list_display, "trust_level", "is_verified_artist")
    list_filter = (*BaseUserAdmin.list_filter, "trust_level", "is_verified_artist")
    fieldsets = (
        *BaseUserAdmin.fieldsets,
        (
            "Integrity",
            {
                "fields": (
                    "trust_level",
                    "trust_level_updated_at",
                    "is_verified_artist",
                    "reports_upheld",
                    "reports_rejected",
                )
            },
        ),
    )
    # The trust level is computed (nightly task or the action below); report counts come from
    # resolved reports.
    readonly_fields = (
        "trust_level",
        "trust_level_updated_at",
        "reports_upheld",
        "reports_rejected",
    )
    actions = ["recompute_trust_level"]

    def save_model(self, request, obj, form, change):
        # Only the edited fields, so a stale form can't undo a nightly trust_level update.
        save_changed_fields(obj, form, change)
        if change and "is_verified_artist" in form.changed_data:
            recompute_trust_levels(User.objects.filter(pk=obj.pk))

    @admin.action(description="Recompute trust level", permissions=["change"])
    def recompute_trust_level(self, request, queryset):
        changed = recompute_trust_levels(queryset)
        self.message_user(request, f"Recomputed trust levels; {changed} changed.")
