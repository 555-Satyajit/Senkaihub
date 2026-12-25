"""Tests for the public Hall of Fame endpoints (entries, periods, privacy, caching)."""

from datetime import UTC, datetime

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.utils import timezone

from apps.posts import apex_selectors
from apps.posts.apex_selectors import get_hall_of_fame
from apps.posts.apex_services import build_hof_snapshot, invalidate_hof_cache
from apps.posts.models import (
    HallOfFameEntry,
    PollOption,
    PollVote,
    Post,
    PostBookmark,
    PostCategory,
    SoulShard,
)
from apps.posts.periods import latest_closed_period_key, period_key_for
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

URL = "/api/posts/apex/hall-of-fame"
PERIODS_URL = f"{URL}/periods"
KEY = "2026-W20"


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Fan Art", slug="fan-art", is_gallery_eligible=True)


def _entry(category, rank=1, *, key=KEY, period_type="weekly", scope="all", author=None):
    author = author or UserFactory(display_name="Aki", avatar_url="https://media.test/a.webp")
    post = Post.objects.create(
        author=author,
        category=category,
        title=f"Art {rank}",
        image_url="https://media.test/posts/1/a.webp",
    )
    return HallOfFameEntry.objects.create(
        period_type=period_type,
        period_key=key,
        scope=scope,
        rank=rank,
        post=post,
        author=author,
        score=41.0,
        shards=11,
        comments=4,
        snapshot=build_hof_snapshot(post),
    )


def _get(client, url=URL, **params):
    response = client.get(url, params)
    assert response.status_code == 200, response.content
    return response.json()


def _assert_error(response, status, code, message):
    assert response.status_code == status
    assert (response.json()["code"], response.json()["message"]) == (code, message)


def test_defaults_to_the_latest_closed_week_which_may_be_empty(client, category):
    latest = latest_closed_period_key("weekly", timezone.now())
    assert _get(client) == {
        "period_type": "weekly",
        "period_key": latest,
        "scope": "all",
        "entries": [],
    }
    # The empty answer wasn't cached, so winners written afterwards show up.
    entry = _entry(category, key=latest)
    assert _get(client)["entries"][0]["post"]["public_id"] == str(entry.post.public_id)


def test_returns_a_past_period_in_rank_order(client, category):
    for rank in (3, 1, 2):
        _entry(category, rank)
    _entry(category, 1, key="2026-W19")
    body = _get(client, period_key=KEY)
    assert [e["rank"] for e in body["entries"]] == [1, 2, 3]
    first = body["entries"][0]
    assert (first["score"], first["shards"], first["comments"]) == (41.0, 11, 4)
    assert first["post"]["title"] == first["snapshot"]["title"] == "Art 1"
    assert first["snapshot"]["author_display_name"] == "Aki"
    assert first["post"]["apex_champion"]["best_rank"] == 1
    assert (first["post_removed"], first["private_creator"]) == (False, False)
    assert first["awarded_at"]


def test_deleted_post_keeps_its_snapshot(client, category):
    entry = _entry(category)
    _get(client, period_key=KEY)  # warm the cache while the post still exists
    entry.post.delete()
    for _ in range(2):  # from the cached rows, then from the database
        [out] = _get(client, period_key=KEY)["entries"]
        assert (out["post"], out["post_removed"], out["private_creator"]) == (None, True, False)
        assert out["snapshot"] == entry.snapshot
        cache.clear()


@pytest.mark.parametrize("post_deleted", [False, True])
def test_private_author_is_hidden_on_the_next_request(client, category, post_deleted):
    entry = _entry(category)
    if post_deleted:
        entry.post.delete()
    assert _get(client, period_key=KEY)["entries"][0]["snapshot"]["author_display_name"] == "Aki"

    entry.author.is_private = True
    entry.author.save(update_fields=["is_private"])

    response = client.get(URL, {"period_key": KEY})
    [out] = response.json()["entries"]
    assert (out["post"], out["private_creator"]) == (None, True)
    assert out["post_removed"] is post_deleted
    assert out["snapshot"]["author_username"] == ""
    assert out["snapshot"]["author_display_name"] == "Private creator"
    assert out["snapshot"]["author_avatar_url"] == ""
    assert out["snapshot"]["title"] == "Art 1"
    assert entry.author.username not in response.content.decode()

    entry.author.is_private = False
    entry.author.save(update_fields=["is_private"])
    assert _get(client, period_key=KEY)["entries"][0]["snapshot"]["author_display_name"] == "Aki"


def _snapshot_spoiler(client) -> bool:
    [out] = _get(client, period_key=KEY)["entries"]
    return out["snapshot"]["is_spoiler"]


@pytest.mark.parametrize("is_spoiler", [True, False])
@pytest.mark.parametrize("recorded", [True, False, None])
def test_a_deleted_post_leaves_its_final_spoiler_flag(
    client, category, is_spoiler, recorded, django_capture_on_commit_callbacks
):
    entry = _entry(category)
    # Edited after it won, or (None) written before snapshots had the flag.
    if recorded is None:
        del entry.snapshot["is_spoiler"]
    else:
        entry.snapshot["is_spoiler"] = recorded
    entry.save(update_fields=["snapshot"])
    Post.objects.filter(pk=entry.post_id).update(is_spoiler=is_spoiler)
    assert _snapshot_spoiler(client) is is_spoiler  # the live flag; this also warms the cache

    with django_capture_on_commit_callbacks(execute=True):
        Post.objects.get(pk=entry.post_id).delete()
    for _ in range(2):  # from the database, then from the cached rows
        assert _snapshot_spoiler(client) is is_spoiler


def test_a_deleted_account_leaves_the_spoiler_flag_of_its_posts(client, category):
    entry = _entry(category)
    Post.objects.filter(pk=entry.post_id).update(is_spoiler=True)
    entry.author.delete()
    entry.refresh_from_db()
    assert (entry.post_id, entry.author_id, entry.snapshot["is_spoiler"]) == (None, None, True)
    assert _snapshot_spoiler(client) is True


def test_a_private_authors_post_keeps_its_spoiler_flag(client, category):
    entry = _entry(category)
    Post.objects.filter(pk=entry.post_id).update(is_spoiler=True)
    entry.author.is_private = True
    entry.author.save(update_fields=["is_private"])
    [out] = _get(client, period_key=KEY)["entries"]
    assert (out["post"], out["snapshot"]["is_spoiler"]) == (None, True)


def test_a_snapshot_without_post_or_flag_counts_as_a_spoiler(client, category):
    entry = _entry(category)
    del entry.snapshot["is_spoiler"]
    entry.post = None
    entry.save(update_fields=["snapshot", "post"])
    assert _snapshot_spoiler(client) is True


@pytest.mark.parametrize(
    ("period_type", "key"),
    [("weekly", "2026-12"), ("weekly", "2026-W54"), ("monthly", "2026"), ("yearly", "nope")],
)
def test_bad_period_key(client, period_type, key):
    response = client.get(URL, {"period_type": period_type, "period_key": key})
    _assert_error(response, 422, "invalid_period_key", "Invalid period key.")


@pytest.mark.parametrize("period_type", ["weekly", "monthly", "yearly"])
def test_open_period_is_not_found(client, period_type):
    key = period_key_for(period_type, timezone.now())
    response = client.get(URL, {"period_type": period_type, "period_key": key})
    _assert_error(response, 404, "period_not_closed", "Period not closed yet.")


def test_a_period_opens_exactly_when_it_ends(category):
    _entry(category)
    end = datetime(2026, 5, 18, tzinfo=UTC)  # 2026-W20 is 11-17 May
    out = get_hall_of_fame(viewer=AnonymousUser(), period_key=KEY, now=end)
    assert len(out["entries"]) == 1


@pytest.mark.parametrize("url", [URL, PERIODS_URL])
def test_unknown_period_type_and_scope(client, url):
    assert client.get(url, {"period_type": "daily"}).status_code == 422
    _assert_error(client.get(url, {"scope": "nope"}), 404, "unknown_scope", "Unknown scope.")


def test_inactive_category_scope_stays_readable(client, category):
    _entry(category, scope="fan-art")
    PostCategory.objects.update(is_active=False, is_gallery_eligible=False)
    assert len(_get(client, period_key=KEY, scope="fan-art")["entries"]) == 1
    assert _get(client, PERIODS_URL, scope="fan-art")["items"] == [
        {"period_key": KEY, "entry_count": 1}
    ]


def test_viewer_state_is_per_viewer(client, category):
    entry = _entry(category)
    viewer = UserFactory()
    other = _entry(category, 2)
    SoulShard.objects.create(post=entry.post, user=viewer)
    PostBookmark.objects.create(post=other.post, user=viewer)
    option = PollOption.objects.create(post=other.post, text="A", order=0)
    PollVote.objects.create(post=other.post, option=option, user=viewer)
    PollVote.objects.create(post=other.post, option=option, user=UserFactory())

    def state():
        return [
            (e["post"]["is_sharded"], e["post"]["is_bookmarked"], e["post"]["user_vote_option_id"])
            for e in _get(client, period_key=KEY)["entries"]
        ]

    assert state() == [(False, False, None)] * 2
    client.force_login(viewer)
    assert state() == [(True, False, None), (False, True, option.id)]
    client.force_login(UserFactory())
    assert state() == [(False, False, None)] * 2


def test_live_shard_state_is_overlaid(client, category, fake_valkey):
    from apps.posts.services import toggle_soul_shard

    entry = _entry(category)
    viewer = UserFactory()
    toggle_soul_shard(viewer, entry.post.public_id)
    client.force_login(viewer)
    post = _get(client, period_key=KEY)["entries"][0]["post"]
    assert (post["is_sharded"], post["likes_count"]) == (True, 1)


def test_query_count_on_a_cache_hit(category, django_assert_num_queries):
    entries = [_entry(category, rank, scope="fan-art") for rank in range(1, 11)]
    PollOption.objects.create(post=entries[0].post, text="A", order=0)
    viewer = UserFactory()

    def load(who):
        return get_hall_of_fame(viewer=who, period_key=KEY, scope="fan-art")

    load(viewer)
    with django_assert_num_queries(3):  # posts, poll options, champion badges
        load(AnonymousUser())
    with django_assert_num_queries(3):  # viewer state comes with the posts
        load(viewer)
    entries[-1].post.delete()
    with django_assert_num_queries(4):  # + privacy of deleted posts' authors
        load(viewer)


def test_entries_are_cached_until_invalidated(client, category, monkeypatch):
    _entry(category)
    _get(client, period_key=KEY)
    HallOfFameEntry.objects.update(score=99.0)
    assert _get(client, period_key=KEY)["entries"][0]["score"] == 41.0
    invalidate_hof_cache("weekly", KEY, ["all"], [])
    assert _get(client, period_key=KEY)["entries"][0]["score"] == 99.0


def test_survives_a_cache_outage(client, category, monkeypatch):
    _entry(category)

    def down(*args, **kwargs):
        raise ConnectionError("valkey down")

    monkeypatch.setattr(apex_selectors.cache, "get", down)
    monkeypatch.setattr(apex_selectors.cache, "get_many", down)
    monkeypatch.setattr(apex_selectors.cache, "set", down)
    assert len(_get(client, period_key=KEY)["entries"]) == 1
    assert len(_get(client, PERIODS_URL)["items"]) == 1


def test_periods_newest_first_with_pagination(client, category):
    keys = ["2026-W02", "2025-W52", "2026-W10", "2026-W09", "2025-W01"]
    for key in keys:
        _entry(category, key=key)
    _entry(category, 2, key="2026-W10")
    _entry(category, key="2026-04", period_type="monthly")
    newest = sorted(keys, reverse=True)

    first = _get(client, PERIODS_URL, limit=2)
    assert first["items"] == [
        {"period_key": "2026-W10", "entry_count": 2},
        {"period_key": "2026-W09", "entry_count": 1},
    ]
    assert first["next_cursor"] == "2026-W09"

    seen, cursor = [], None
    while True:
        page = _get(client, PERIODS_URL, limit=2, **({"cursor": cursor} if cursor else {}))
        seen += [item["period_key"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert seen == newest
    # The cached first page serves any limit.
    assert [i["period_key"] for i in _get(client, PERIODS_URL, limit=5)["items"]] == newest


def test_periods_limit_is_clamped_and_bad_cursor_rejected(client, category):
    for key in ("2026-W10", "2026-W11"):
        _entry(category, key=key)
    assert len(_get(client, PERIODS_URL, limit=0)["items"]) == 1
    assert len(_get(client, PERIODS_URL, limit=999)["items"]) == 2
    response = client.get(PERIODS_URL, {"cursor": "junk"})
    _assert_error(response, 400, "invalid_cursor", "Invalid cursor.")


def test_periods_cache_is_cleared_with_the_entries(client, category):
    _entry(category, key="2026-W10")
    _get(client, PERIODS_URL)
    _entry(category, key="2026-W11")
    assert len(_get(client, PERIODS_URL)["items"]) == 1
    invalidate_hof_cache("weekly", "2026-W11", ["all"], [])
    assert len(_get(client, PERIODS_URL)["items"]) == 2


@pytest.mark.parametrize(
    ("url", "loader"), [(URL, "_hof_rows"), (PERIODS_URL, "_load_hof_periods")]
)
def test_a_slow_reader_cannot_bring_back_replaced_rows(client, category, monkeypatch, url, loader):
    """The reader loads its rows, a write commits and invalidates, then the reader caches them."""
    _entry(category)
    params = {"period_key": KEY} if url == URL else {}
    real_load = getattr(apex_selectors, loader)

    def write_after_the_read(*args):
        rows = real_load(*args)
        _entry(category, 2)
        _entry(category, key="2026-W19")
        invalidate_hof_cache("weekly", KEY, ["all"], [])
        return rows

    with monkeypatch.context() as patch:
        patch.setattr(apex_selectors, loader, write_after_the_read)
        _get(client, url, **params)
    body = _get(client, url, **params)
    assert len(body["entries" if url == URL else "items"]) == 2
