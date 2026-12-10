from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.flags.models import FeatureFlag
from apps.flags.services import invalidate_flags_cache


class FeatureFlagInline(admin.TabularInline):
    """Inline editor for child sub-features."""

    model = FeatureFlag
    fk_name = "parent"
    extra = 0
    fields = ("key", "name", "is_enabled")


@admin.register(FeatureFlag)
class FeatureFlagAdmin(admin.ModelAdmin):
    """Django Admin configuration for hierarchical feature flags."""

    list_display = ("key", "name", "parent", "is_enabled", "updated_at")
    list_editable = ("is_enabled",)
    list_filter = ("is_enabled", "parent")
    search_fields = ("key", "name", "description")
    inlines = [FeatureFlagInline]
    actions = ["enable_selected", "disable_selected"]

    @admin.action(description="Enable selected feature flags")
    def enable_selected(self, request: HttpRequest, queryset: QuerySet[FeatureFlag]) -> None:
        queryset.update(is_enabled=True)
        invalidate_flags_cache()

    @admin.action(description="Disable selected feature flags")
    def disable_selected(self, request: HttpRequest, queryset: QuerySet[FeatureFlag]) -> None:
        queryset.update(is_enabled=False)
        invalidate_flags_cache()
