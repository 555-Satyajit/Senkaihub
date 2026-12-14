from django.contrib import admin, messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path
from django.utils.html import format_html_join
from unfold.admin import ModelAdmin, TabularInline

from . import shard_store
from .models import CommentSoulShard, PollOption, Post, PostCategory, PostComment, SoulShard
from .reverse_image import reverse_image_links

CATEGORIES_CACHE_KEY = "posts:active_categories"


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
    list_display = ("name", "slug", "is_active", "order")
    list_editable = ("is_active", "order")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        cache.delete(CATEGORIES_CACHE_KEY)

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        cache.delete(CATEGORIES_CACHE_KEY)


class PollOptionInline(TabularInline):
    model = PollOption
    extra = 0


@admin.register(Post)
class PostAdmin(ModelAdmin):
    list_display = (
        "title",
        "author",
        "category",
        "clan_name",
        "likes_count",
        "apex_shards_count",
        "comments_count",
        "views_count",
        "is_spoiler",
        "created_at",
    )
    list_filter = ("category", "is_spoiler", "created_at")
    search_fields = ("title", "caption", "author__username")
    readonly_fields = (
        "public_id",
        "likes_count",
        "apex_shards_count",
        "comments_count",
        "views_count",
        "created_at",
        "updated_at",
        "reverse_image_search",
    )
    inlines = [PollOptionInline]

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
    list_display = ("id", "post", "user", "created_at")
    search_fields = ("post__title", "user__username")
    readonly_fields = ("created_at",)


@admin.register(CommentSoulShard)
class CommentSoulShardAdmin(ModelAdmin):
    list_display = ("id", "comment", "user", "created_at")
    search_fields = ("user__username",)
    readonly_fields = ("created_at",)
