from django.contrib import admin
from django.db.models import Count, Q
from unfold.admin import ModelAdmin, TabularInline

from apps.tracker.models import Series, SeriesExternalId


class SeriesExternalIdInline(TabularInline):
    model = SeriesExternalId
    extra = 0


class NeedsCheckFilter(admin.SimpleListFilter):
    """What the import leaves for a person to look at."""

    title = "needs checking"
    parameter_name = "check"

    def lookups(self, request, model_admin):
        return [
            ("no_total", "No total"),
            ("unconfirmed", "Total not confirmed"),
            ("several_mal", "More than one MyAnimeList ID"),
        ]

    def queryset(self, request, queryset):
        if self.value() == "no_total":
            return queryset.filter(total_units__isnull=True)
        if self.value() == "unconfirmed":
            return queryset.filter(total_units__isnull=False, total_confirmed=False)
        if self.value() == "several_mal":
            mal = Q(external_ids__provider=SeriesExternalId.Provider.MAL)
            return queryset.annotate(mal_ids=Count("external_ids", filter=mal)).filter(
                mal_ids__gt=1
            )
        return queryset


@admin.register(Series)
class SeriesAdmin(ModelAdmin):
    list_display = (
        "title",
        "kind",
        "status",
        "popularity_rank",
        "total_units",
        "total_confirmed",
        "is_curated",
        "is_active",
        "wikidata_id",
    )
    list_filter = (NeedsCheckFilter, "kind", "status", "total_confirmed", "is_curated", "is_active")
    search_fields = ("title", "title_native", "wikidata_id", "external_ids__external_id")
    readonly_fields = ("is_curated", "created_at")
    inlines = [SeriesExternalIdInline]

    def save_model(self, request, obj, form, change):
        obj.is_curated = True  # the import leaves it alone from now on
        super().save_model(request, obj, form, change)
