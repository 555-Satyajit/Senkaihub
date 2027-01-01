from functools import partial
from urllib.parse import urlencode

from django import forms
from django.contrib import admin, messages
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html_join
from unfold.admin import ModelAdmin, TabularInline
from unfold.forms import ActionForm
from unfold.widgets import UnfoldAdminTextInputWidget

from common.admin_save import save_changed_fields
from common.errors import RuleViolation

from . import shard_store
from .models import (
    ApexSpotlight,
    CommentSoulShard,
    HallOfFameEntry,
    PollOption,
    Post,
    PostCategory,
    PostComment,
    SoulShard,
)
from .periods import is_valid_period_key, period_key_for
from .reverse_image import reverse_image_links
from .services import bump_gallery_cache_version, exclude_post, hold_post, release_post

CATEGORIES_CACHE_KEY = "posts:active_categories"


def _invalidate_category_and_gallery_caches() -> None:
    """Invalidate active categories, current spotlight, and Apex Gallery page-1 caches."""
    from .apex_services import invalidate_spotlight_cache

    cache.delete(CATEGORIES_CACHE_KEY)
    invalidate_spotlight_cache([period_key_for("weekly", timezone.now())])
    bump_gallery_cache_version()


def _invalidate_spotlight_and_gallery_caches(week_keys: list[str]) -> None:
    """Invalidate specific Apex spotlight cache keys and bump gallery page-1 version."""
    from .apex_services import invalidate_spotlight_cache

    invalidate_spotlight_cache(week_keys)
    bump_gallery_cache_version()


def _author_sum(model, author_field: str, value_field: str):
    """Per-user SUM(model.value_field) as an independent subquery (0 when the user has none)."""
    total = (
        model.objects.filter(**{author_field: OuterRef("pk")})
        .values(author_field)
        .annotate(total=Sum(value_field))
        .values("total")
    )
    return Coalesce(Subquery(total, output_field=IntegerField()), 0)


@admin.register(PostCategory)
class PostCategoryAdmin(ModelAdmin):
    list_display = (
        "name",
        "slug",
        "is_active",
        "is_gallery_eligible",
        "is_ai_category",
        "is_war_eligible",
        "order",
    )
    list_editable = (
        "is_active",
        "is_gallery_eligible",
        "is_ai_category",
        "is_war_eligible",
        "order",
    )
    list_filter = ("is_active", "is_gallery_eligible", "is_ai_category", "is_war_eligible")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        transaction.on_commit(_invalidate_category_and_gallery_caches)

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        transaction.on_commit(_invalidate_category_and_gallery_caches)

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)
        transaction.on_commit(_invalidate_category_and_gallery_caches)


class PollOptionInline(TabularInline):
    model = PollOption
    extra = 0


class PostAdminForm(forms.ModelForm):
    def clean_include_in_gallery(self):
        # The audience is read-only here, so Django doesn't check the constraint on the two.
        value = self.cleaned_data["include_in_gallery"]
        if value and self.instance.audience != Post.Audience.PUBLIC:
            raise forms.ValidationError("Members-only posts can't enter the Apex Gallery.")
        return value


@admin.register(Post)
class PostAdmin(ModelAdmin):
    form = PostAdminForm
    list_display = (
        "title",
        "author",
        "category",
        "clan",
        "audience",
        "likes_count",
        "apex_shards_count",
        "comments_count",
        "views_count",
        "is_spoiler",
        "provenance",
        "apex_status",
        "created_at",
    )
    list_filter = (
        "category",
        "audience",
        "is_spoiler",
        "provenance",
        "apex_status",
        "created_at",
    )
    list_select_related = ("author", "category", "clan")
    search_fields = ("title", "caption", "author__username", "clan__name")
    readonly_fields = (
        "public_id",
        "image_upload",
        "likes_count",
        "apex_shards_count",
        "comments_count",
        "views_count",
        # Fixed after creation. Officers can take a post out of their clan.
        "clan",
        "audience",
        "vault",
        "unlock_unit",
        "clan_pinned_at",
        # Fixed after creation in v1; editing here would skip the source-link validation.
        "provenance",
        "source_url",
        "is_verified_oc",  # set by approving a proof in the integrity queue
        # Changed only through the Apex actions below, so the reason and timestamp stay in sync.
        "apex_status",
        "apex_status_reason",
        "apex_status_changed_at",
        "created_at",
        "updated_at",
        "reverse_image_search",
    )
    inlines = [PollOptionInline]
    actions = ["hold_from_apex", "release_to_apex", "exclude_from_apex"]

    def save_model(self, request, obj, form, change):
        # Don't rewrite counters or apex_status loaded before a concurrent service update.
        save_changed_fields(obj, form, change)

    def _apply_apex(self, request, queryset, change, verb: str) -> None:
        changed = sum(1 for post in queryset if change(post))
        self.message_user(request, f"{verb} {changed} post(s).")

    @admin.action(description="Hold from Apex", permissions=["change"])
    def hold_from_apex(self, request, queryset):
        reason = f"admin {request.user.get_username()}"
        self._apply_apex(request, queryset, lambda p: hold_post(p, reason), "Held")

    @admin.action(description="Release to Apex", permissions=["change"])
    def release_to_apex(self, request, queryset):
        self._apply_apex(request, queryset, release_post, "Released")

    @admin.action(description="Exclude from Apex", permissions=["change"])
    def exclude_from_apex(self, request, queryset):
        reason = f"admin {request.user.get_username()}"
        self._apply_apex(request, queryset, lambda p: exclude_post(p, reason), "Excluded")

    @admin.display(description="Reverse image search")
    def reverse_image_search(self, obj):
        links = reverse_image_links(obj.image_url)
        if not links:
            return "-"
        return format_html_join(
            " · ",
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            ((href, name) for name, href in links),
        )

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                "monitoring/",
                self.admin_site.admin_view(self.monitoring_view),
                name="posts_monitoring",
            ),
            path(
                "monitoring/user/<int:user_id>/",
                self.admin_site.admin_view(self.user_monitoring_view),
                name="posts_user_monitoring",
            ),
        ]
        return custom + urls

    def monitoring_view(self, request):
        from django.contrib.auth import get_user_model

        from .tasks import (
            flush_comment_soul_shards_task,
            flush_post_views_task,
            flush_soul_shards_task,
        )

        if request.method == "POST":
            p_shards = flush_soul_shards_task()
            c_shards = flush_comment_soul_shards_task()
            p_views = flush_post_views_task()
            self.message_user(
                request,
                f"Flushed: {p_shards} post shard sets, {c_shards} comment shard sets, "
                f"{p_views} post view deltas.",
                level=messages.SUCCESS,
            )
            return HttpResponseRedirect(request.path)

        r = shard_store.get_client()
        valkey_stats = {
            "connected": r is not None,
            "dirty_posts": r.scard(shard_store.DIRTY_POSTS) if r else 0,
            "dirty_comments": r.scard(shard_store.DIRTY_COMMENTS) if r else 0,
            "dirty_views": r.scard(shard_store.DIRTY_VIEWS) if r else 0,
        }
        User = get_user_model()
        db_stats = {
            "users": User.objects.count(),
            "posts": Post.objects.count(),
            "comments_active": PostComment.objects.filter(is_deleted=False).count(),
            "comments_deleted": PostComment.objects.filter(is_deleted=True).count(),
            "post_shards": SoulShard.objects.count(),
            "comment_shards": CommentSoulShard.objects.count(),
        }
        q = request.GET.get("q", "").strip()
        users_qs = User.objects.all()
        if q:
            users_qs = users_qs.filter(Q(username__icontains=q) | Q(email__icontains=q))

        users_qs = users_qs.annotate(
            posts_count=Count("posts", distinct=True),
            active_comments=Count(
                "post_comments", filter=Q(post_comments__is_deleted=False), distinct=True
            ),
            deleted_comments=Count(
                "post_comments", filter=Q(post_comments__is_deleted=True), distinct=True
            ),
            # Subqueries: summing across two joined relations would multiply each total.
            post_shards_received=_author_sum(Post, "author", "likes_count"),
            comment_shards_received=_author_sum(PostComment, "author", "like_count"),
            total_views=_author_sum(Post, "author", "views_count"),
        ).order_by("-posts_count", "username")

        paginator = Paginator(users_qs, 20)
        page_obj = paginator.get_page(request.GET.get("page"))

        context = {
            **self.admin_site.each_context(request),
            "title": "SenkaiHub Live Monitoring",
            "valkey_stats": valkey_stats,
            "db_stats": db_stats,
            "page_obj": page_obj,
            "q": q,
        }
        return TemplateResponse(request, "admin/posts/monitoring.html", context)

    def user_monitoring_view(self, request, user_id: int):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        target_user = get_object_or_404(User, pk=user_id)
        q = request.GET.get("q", "").strip()
        posts_qs = (
            Post.objects.filter(author=target_user)
            .select_related("category")
            .prefetch_related("comments__author")
            .order_by("-created_at")
        )
        if q:
            posts_qs = posts_qs.filter(Q(title__icontains=q) | Q(caption__icontains=q))

        page_obj = Paginator(posts_qs, 10).get_page(request.GET.get("page"))
        context = {
            **self.admin_site.each_context(request),
            "title": f"Monitoring: @{target_user.username}",
            "target_user": target_user,
            "page_obj": page_obj,
            "q": q,
        }
        return TemplateResponse(request, "admin/posts/user_monitoring.html", context)


@admin.register(PostComment)
class PostCommentAdmin(ModelAdmin):
    list_display = ("id", "post", "author", "is_deleted", "like_count", "reply_count", "created_at")
    list_filter = ("is_deleted", "created_at")
    search_fields = ("content", "author__username", "post__title")
    readonly_fields = (
        "idempotency_key",
        "like_count",
        "reply_count",
        "created_at",
        "deleted_at",
        "edited_at",
    )
    # No "restore" action: tombstoning wipes the content, so a restore would show an empty comment.
    actions = ["soft_delete_comments"]

    @admin.action(description="Soft-delete selected comments")
    def soft_delete_comments(self, request, queryset):
        from .services import moderator_soft_delete_comments

        updated = moderator_soft_delete_comments(queryset.values_list("id", flat=True))
        self.message_user(request, f"Soft-deleted {updated} comment(s).")


@admin.register(SoulShard)
class SoulShardAdmin(ModelAdmin):
    list_display = ("id", "post", "user", "counts_for_apex", "created_at")
    list_filter = ("counts_for_apex",)
    search_fields = ("post__title", "user__username")
    readonly_fields = ("counts_for_apex", "created_at")


@admin.register(CommentSoulShard)
class CommentSoulShardAdmin(ModelAdmin):
    list_display = ("id", "comment", "user", "created_at")
    search_fields = ("user__username",)
    readonly_fields = ("created_at",)


class HallOfFameEntryAdminForm(forms.ModelForm):
    class Meta:
        model = HallOfFameEntry
        fields = ("period_type", "period_key", "scope", "rank", "post")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "post" in self.fields:  # the read-only page has no fields
            self.fields["post"].required = True

    def clean(self):
        cleaned = super().clean()
        period_type = cleaned.get("period_type")
        period_key = (cleaned.get("period_key") or "").strip()
        scope = (cleaned.get("scope") or "").strip()
        rank = cleaned.get("rank")
        post = cleaned.get("post")

        if post is not None and post.audience != Post.Audience.PUBLIC:
            self.add_error("post", "Members-only posts can't enter the Hall of Fame.")

        if period_key != cleaned.get("period_key"):
            cleaned["period_key"] = period_key
        if scope != cleaned.get("scope"):
            cleaned["scope"] = scope

        if period_type and period_key and not is_valid_period_key(period_type, period_key):
            self.add_error(
                "period_key",
                f"Invalid {period_type} period key {period_key!r}.",
            )

        if scope and scope != "all" and not PostCategory.objects.filter(slug=scope).exists():
            self.add_error(
                "scope",
                f'Scope must be "all" or an existing PostCategory slug (got {scope!r}).',
            )

        if rank is not None and not (1 <= rank <= 10):
            self.add_error("rank", "Rank must be between 1 and 10.")

        if period_type and period_key and scope:
            qs = HallOfFameEntry.objects.filter(
                period_type=period_type,
                period_key=period_key,
                scope=scope,
            ).exclude(status=HallOfFameEntry.Status.REVOKED)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)

            if rank is not None and qs.filter(rank=rank).exists():
                self.add_error(
                    "rank",
                    f"Rank #{rank} is already occupied for {period_type} {period_key} [{scope}].",
                )

            if post is not None and qs.filter(post=post).exists():
                self.add_error(
                    "post",
                    f"This post is already in {period_type} {period_key} [{scope}].",
                )

        return cleaned


class HallOfFameRecomputeForm(forms.Form):
    period_type = forms.ChoiceField(choices=HallOfFameEntry.PERIOD_CHOICES)
    period_key = forms.CharField(
        max_length=10,
        help_text="UTC period key, e.g. 2026-W50, 2026-12, or 2026.",
    )
    allow_open = forms.BooleanField(
        required=False,
        initial=False,
        label="Allow open period",
        help_text="Permit computing a period that has not closed yet.",
    )

    def clean(self):
        cleaned = super().clean()
        period_type = cleaned.get("period_type")
        period_key = (cleaned.get("period_key") or "").strip()
        cleaned["period_key"] = period_key
        if period_type and period_key and not is_valid_period_key(period_type, period_key):
            self.add_error("period_key", f"Invalid {period_type} period key {period_key!r}.")
        return cleaned


def _recompute_message(period_type: str, period_key: str, written: int) -> str:
    message = f"Recomputed {period_type} {period_key}: wrote {written} entries."
    return message if written else f"{message} Published winners are never recomputed."


class HallOfFameActionForm(ActionForm):
    reason = forms.CharField(
        max_length=200,
        required=False,
        label="",
        widget=UnfoldAdminTextInputWidget(
            attrs={"placeholder": "Reason (to revoke)", "aria-label": "Reason (to revoke)"}
        ),
    )


@admin.register(HallOfFameEntry)
class HallOfFameEntryAdmin(ModelAdmin):
    form = HallOfFameEntryAdminForm
    action_form = HallOfFameActionForm
    change_list_template = "admin/posts/halloffameentry_change_list.html"
    list_display = (
        "period_type",
        "period_key",
        "scope",
        "rank",
        "snapshot_title",
        "author",
        "score",
        "status",
        "is_manual",
        "awarded_at",
        "published_at",
    )
    list_filter = ("status", "period_type", "scope", "is_manual")
    search_fields = ("period_key", "author__username", "snapshot__title")
    raw_id_fields = ("post",)
    fields = (
        "period_type",
        "period_key",
        "scope",
        "rank",
        "post",
        "author",
        "clan",
        "score",
        "shards",
        "comments",
        "snapshot",
        "is_manual",
        "curated_by",
        "awarded_at",
        "status",
        "published_at",
        "revoked_reason",
    )
    readonly_fields = (
        "author",
        "clan",
        "score",
        "shards",
        "comments",
        "snapshot",
        "is_manual",
        "curated_by",
        "awarded_at",
        "status",
        "published_at",
        "revoked_reason",
    )
    actions = ["revoke_selected_entries", "recompute_selected_periods"]

    def has_change_permission(self, request, obj=None):
        # A revoked entry is a record; saving it would publish its post again.
        if obj is not None and obj.status == HallOfFameEntry.Status.REVOKED:
            return False
        return super().has_change_permission(request, obj)

    @admin.display(description="Title")
    def snapshot_title(self, obj: HallOfFameEntry) -> str:
        return (obj.snapshot or {}).get("title") or "-"

    def changelist_view(self, request, extra_context=None):
        extra_context = {
            **(extra_context or {}),
            "can_recompute_hof": self.has_change_permission(request),
        }
        return super().changelist_view(request, extra_context=extra_context)

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                "hall-of-fame/recompute/",
                self.admin_site.admin_view(self.recompute_period_view),
                name="posts_halloffameentry_recompute",
            ),
        ]
        return custom + urls

    def save_model(self, request, obj, form, change):
        from .apex_services import save_manual_hof_entry

        save_manual_hof_entry(obj, curated_by=request.user)

    def delete_model(self, request, obj):
        from .apex_services import delete_hof_entry

        delete_hof_entry(obj)

    def delete_queryset(self, request, queryset):
        from .apex_services import delete_hof_entries

        delete_hof_entries(queryset)

    @admin.action(description="Revoke selected entries", permissions=["change"])
    def revoke_selected_entries(self, request, queryset):
        from .apex_hof_review import revoke_hof_entry

        reason = request.POST.get("reason", "").strip()
        if not reason:
            self.message_user(request, "Give a reason to revoke.", level=messages.ERROR)
            return
        revoked = 0
        for entry in list(queryset):
            try:
                revoke_hof_entry(entry, by=request.user, reason=reason)
            except RuleViolation as exc:
                self.message_user(request, f"{entry}: {exc.message}", level=messages.ERROR)
                continue
            self.log_change(request, entry, f"Revoked: {reason}")
            revoked += 1
        if revoked:
            self.message_user(request, f"Revoked {revoked} entries.", level=messages.SUCCESS)

    @admin.action(description="Recompute selected periods", permissions=["change"])
    def recompute_selected_periods(self, request, queryset):
        from .apex_services import compute_hall_of_fame

        periods = list(
            queryset.values_list("period_type", "period_key")
            .distinct()
            .order_by("period_type", "period_key")
        )
        for period_type, period_key in periods:
            try:
                written = compute_hall_of_fame(period_type, period_key, force=True)
            except ValueError as exc:
                self.message_user(
                    request,
                    f"{period_type} {period_key}: {exc}",
                    level=messages.ERROR,
                )
            else:
                self.message_user(
                    request,
                    _recompute_message(period_type, period_key, written),
                    level=messages.SUCCESS,
                )

    def recompute_period_view(self, request):
        from .apex_services import compute_hall_of_fame

        if not self.has_change_permission(request):
            raise PermissionDenied

        if request.method == "POST":
            form = HallOfFameRecomputeForm(request.POST)
            if form.is_valid():
                period_type = form.cleaned_data["period_type"]
                period_key = form.cleaned_data["period_key"]
                allow_open = form.cleaned_data["allow_open"]
                try:
                    written = compute_hall_of_fame(
                        period_type,
                        period_key,
                        force=True,
                        allow_open=allow_open,
                    )
                except ValueError as exc:
                    self.message_user(request, str(exc), level=messages.ERROR)
                else:
                    self.message_user(
                        request,
                        _recompute_message(period_type, period_key, written),
                        level=messages.SUCCESS,
                    )
                    changelist_url = reverse("admin:posts_halloffameentry_changelist")
                    query = urlencode({"period_type__exact": period_type, "q": period_key})
                    return HttpResponseRedirect(f"{changelist_url}?{query}")
        else:
            form = HallOfFameRecomputeForm()

        context = {
            **self.admin_site.each_context(request),
            "title": "Recompute Hall of Fame Period",
            "form": form,
            "opts": self.model._meta,
        }
        return TemplateResponse(
            request,
            "admin/posts/hall_of_fame_recompute.html",
            context,
        )


@admin.register(ApexSpotlight)
class ApexSpotlightAdmin(ModelAdmin):
    list_display = ("week_key", "category", "headline", "is_auto", "created_at")
    readonly_fields = ("is_auto", "created_at")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "category":
            kwargs["queryset"] = PostCategory.objects.filter(
                is_gallery_eligible=True, is_active=True
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        old_week_key = (
            ApexSpotlight.objects.filter(pk=obj.pk).values_list("week_key", flat=True).first()
            if change and obj.pk
            else None
        )
        obj.is_auto = False
        super().save_model(request, obj, form, change)
        week_keys = [obj.week_key]
        if old_week_key and old_week_key != obj.week_key:
            week_keys.append(old_week_key)
        transaction.on_commit(partial(_invalidate_spotlight_and_gallery_caches, week_keys))

    def delete_model(self, request, obj):
        week_key = obj.week_key
        super().delete_model(request, obj)
        transaction.on_commit(partial(_invalidate_spotlight_and_gallery_caches, [week_key]))

    def delete_queryset(self, request, queryset):
        week_keys = list(queryset.values_list("week_key", flat=True))
        super().delete_queryset(request, queryset)
        transaction.on_commit(partial(_invalidate_spotlight_and_gallery_caches, week_keys))
