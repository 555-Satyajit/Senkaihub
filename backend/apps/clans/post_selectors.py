"""The posts a clan pins. Apart from selectors.py, which apps.posts.selectors imports."""

from apps.clans import access
from apps.clans.post_services import MAX_PINS
from apps.posts.models import Post
from apps.posts.selectors import _visibility_q, feed_query, serialize_feed, unsealed


def pinned_posts(slug: str, viewer) -> list[dict]:
    """The clan's pinned posts that `viewer` may see, newest pin first."""
    clan, _ = access.visible_clan(slug, viewer)
    pinned = feed_query(_visibility_q(viewer) & unsealed()).filter(
        clan=clan, clan_pinned_at__isnull=False, vault__isnull=True
    )
    posts: list[Post] = list(pinned.order_by("-clan_pinned_at", "-id")[:MAX_PINS])
    return serialize_feed(posts, viewer)
