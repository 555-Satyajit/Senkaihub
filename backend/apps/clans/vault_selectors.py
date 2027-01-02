"""What members see of their clan's spoiler vaults. Apart from selectors.py, which
apps.posts.selectors imports.

Whether a post is open is decided by _visibility_q alone. Of the rest, only counts leave here.
"""

from collections import defaultdict

from django.db.models import BooleanField, Case, Count, Q, QuerySet, Value, When

from apps.clans import access
from apps.clans.models import Clan, ClanVault
from apps.clans.vault_access import open_vault, vault_not_found
from apps.flags.services import is_feature_enabled
from apps.posts.models import Post
from apps.posts.selectors import _visibility_q, feed_query, serialize_feed, unlock_unit_now
from apps.tracker.models import UserProgress
from apps.users.visibility import not_hidden_q
from common.cursors import decode_time_cursor, encode_cursor

POSTS_PER_PAGE = 20


def _clan_of_member(slug: str, viewer) -> Clan:
    clan, membership = access.visible_clan(slug, viewer)
    if membership is None:
        raise vault_not_found()
    return clan


def _with_is_open(posts: QuerySet[Post], viewer) -> QuerySet[Post]:
    """Mark the posts the viewer may read, their own among them. Those of people hidden from them
    are left out, or they would count as locked."""
    return posts.filter(not_hidden_q(viewer, "author")).annotate(
        is_open=Case(
            When(_visibility_q(viewer), then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        )
    )


def _vaults_out(vaults: list[ClanVault], viewer) -> list[dict]:
    counts: dict[tuple[int, bool], int] = defaultdict(int)
    posts = _with_is_open(Post.objects.filter(vault__in=vaults), viewer)
    for row in posts.order_by().values("vault_id", "is_open").annotate(count=Count("pk")):
        counts[row["vault_id"], row["is_open"]] = row["count"]
    units = dict(
        UserProgress.objects.filter(
            user=viewer, series__in=[vault.series_id for vault in vaults]
        ).values_list("series_id", "unit")
    )
    return [
        {
            "id": vault.pk,
            "series": vault.series,
            "my_unit": units.get(vault.series_id, 0),
            "unlocked_count": counts[vault.pk, True],
            "locked_count": counts[vault.pk, False],
        }
        for vault in vaults
    ]


def vault_out(vault: ClanVault, viewer) -> dict:
    return _vaults_out([vault], viewer)[0]


def list_vaults(slug: str, viewer) -> list[dict]:
    """The clan's open vaults, by title."""
    clan = _clan_of_member(slug, viewer)
    vaults = ClanVault.objects.filter(clan=clan, archived_at__isnull=True)
    return _vaults_out(
        list(vaults.select_related("series").order_by("series__title", "pk")), viewer
    )


def vault_posts(slug: str, vault_id: int, viewer, cursor: str | None) -> dict:
    """The posts that are open for the viewer, newest first, and how many are not, per unit."""
    clan = _clan_of_member(slug, viewer)
    vault = open_vault(vault_id, viewer)
    if vault.clan_id != clan.pk:
        raise vault_not_found()

    posts = feed_query(_visibility_q(viewer)).filter(vault=vault)
    if cursor:
        created_at, last_id = decode_time_cursor(cursor, "vault")
        posts = posts.filter(
            Q(created_at__lt=created_at) | Q(created_at=created_at, pk__lt=last_id)
        )
    rows = list(posts.order_by("-created_at", "-pk")[: POSTS_PER_PAGE + 1])
    page = rows[:POSTS_PER_PAGE]
    locked = _with_is_open(Post.objects.filter(vault=vault), viewer).filter(is_open=False)
    groups = locked.order_by().values(unit=unlock_unit_now()).annotate(count=Count("pk"))
    return {
        "items": serialize_feed(page, viewer),
        "next_cursor": encode_cursor("vault", page[-1].created_at, page[-1].pk)
        if len(rows) > POSTS_PER_PAGE
        else None,
        "locked": [
            {"unlock_unit": row["unit"], "count": row["count"]} for row in groups.order_by("unit")
        ],
    }


def open_vault_post_count(viewer) -> int:
    """How many vault posts of other people are open for the viewer."""
    if not is_feature_enabled("clans.vaults"):
        return 0
    posts = Post.objects.filter(_visibility_q(viewer), vault__isnull=False)
    return posts.exclude(author=viewer).count()
