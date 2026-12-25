"""Regression tests for the f315f47 backend review findings."""

import json
from datetime import timedelta
from unittest import mock

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from ninja.errors import HttpError

from apps.posts import services
from apps.posts.models import PollOption, PollVote, Post, PostCategory, PostComment
from apps.posts.schemas import PostCreateIn
from apps.users.models import Follow
from common.errors import RuleViolation

User = get_user_model()
MEDIA = "https://media.example.com"


@pytest.fixture
def users(db):
    return [
        User.objects.create_user(username=f"r{i}", email=f"r{i}@example.com", password="pw")
        for i in range(3)
    ]


@pytest.fixture
def category(db):
    return PostCategory.objects.create(name="Anime", slug="anime")


def _payload(category, **overrides) -> PostCreateIn:
    data = {"title": "T", "caption": "C", "category_slug": category.slug}
    data.update(overrides)
    return PostCreateIn(**data)


# --- B5: beat schedule ---------------------------------------------------------------


def test_celery_beat_schedules_banner_purge_and_every_flush_task_once():
    from config.celery import app

    assert set(app.conf.beat_schedule.keys()) == set(settings.CELERY_BEAT_SCHEDULE.keys())
    tasks = [entry["task"] for entry in app.conf.beat_schedule.values()]
    assert sorted(tasks) == sorted(
        [
            "apps.media.tasks.purge_discarded_banners_task",
            "apps.posts.tasks.flush_soul_shards_task",
            "apps.posts.tasks.flush_comment_soul_shards_task",
            "apps.posts.tasks.flush_post_views_task",
            "apps.posts.tasks.compute_hall_of_fame_task",
            "apps.posts.tasks.compute_hall_of_fame_task",
            "apps.posts.tasks.compute_hall_of_fame_task",
            "apps.posts.tasks.publish_provisional_hof_task",
            "apps.moderation.tasks.check_hof_finalists_task",
            "apps.posts.tasks.refresh_apex_gallery_scores_task",
            "apps.posts.tasks.refresh_apex_gallery_scores_task",
            "apps.posts.tasks.pick_apex_spotlight_task",
            "apps.users.tasks.recompute_trust_levels_task",
        ]
    )


# --- B9 + blur placeholder: create_post URL validation --------------------------------


@override_settings(R2_PUBLIC_BASE_URL=MEDIA)
@pytest.mark.parametrize(
    "url",
    [
        "https://media.example.com.evil.net/posts/{uid}/x.webp",  # lookalike host
        "https://evil.net/posts/{uid}/x.webp",
        "https://media.example.com/posts/999999/x.webp",  # someone else's upload
        "https://media.example.com/banners/{uid}/x.webp",  # not a post image
    ],
)
def test_create_post_rejects_foreign_image_urls(users, category, url):
    with pytest.raises(HttpError) as exc:
        services.create_post(users[0], _payload(category, image_url=url.format(uid=users[0].id)))
    assert exc.value.status_code == 400


@override_settings(R2_PUBLIC_BASE_URL=MEDIA)
def test_create_post_accepts_own_upload(users, category):
    url = f"{MEDIA}/posts/{users[0].id}/abc.webp"
    thumb = f"{MEDIA}/posts/{users[0].id}/abc_thumb.webp"
    post = services.create_post(users[0], _payload(category, image_url=url, thumbnail_url=thumb))
    assert post.image_url == url


@pytest.mark.parametrize(
    "blur",
    [
        "javascript:alert(1)",
        "data:image/png;base64,AAAA",  # only the WebP placeholder we generate is allowed
        "data:image/webp;base64," + "A" * 5000,
        "data:image/webp;base64,!!!!",  # not base64
        "data:image/webp;base64,iVBORw0KGgo=",  # base64, but PNG bytes
    ],
)
def test_create_post_rejects_bad_blur_placeholder(users, category, blur):
    with pytest.raises(RuleViolation) as exc:
        services.create_post(users[0], _payload(category, blur_data_url=blur))
    assert (exc.value.status, exc.value.code) == (400, "invalid_blur_placeholder")


# --- B11: idempotent post creation ----------------------------------------------------


def test_same_idempotency_key_creates_one_post(users, category):
    first = services.create_post_once(users[0], _payload(category), idempotency_key="k1")
    again = services.create_post_once(users[0], _payload(category), idempotency_key="k1")
    assert first.pk == again.pk
    assert Post.objects.count() == 1


def test_concurrent_request_with_same_key_is_rejected_not_duplicated(users, category):
    from django.core.cache import cache

    cache.add(f"posts:idem:{users[0].id}:k2:lock", 1, timeout=30)  # another request in flight
    with pytest.raises(HttpError) as exc:
        services.create_post_once(users[0], _payload(category), idempotency_key="k2")
    assert exc.value.status_code == 409
    assert Post.objects.count() == 0


# --- B12: polls ------------------------------------------------------------------------


@pytest.fixture
def poll(users, category):
    post = Post.objects.create(
        author=users[0], category=category, title="Poll", poll_duration="1 day"
    )
    options = [PollOption.objects.create(post=post, text=t, order=i) for i, t in enumerate("AB")]
    return post, options


def test_vote_after_poll_closes_is_rejected(users, poll):
    post, options = poll
    Post.objects.filter(pk=post.pk).update(created_at=post.created_at - timedelta(days=2))
    with pytest.raises(HttpError) as exc:
        services.vote_poll(users[1], post.public_id, options[0].id)
    assert exc.value.status_code == 409


def test_losing_a_concurrent_first_vote_switches_instead_of_500(users, poll):
    post, options = poll
    # The other request inserted this user's vote after our lock check saw nothing.
    PollVote.objects.create(post=post, option=options[0], user=users[1])
    PollOption.objects.filter(pk=options[0].pk).update(votes_count=1)
    real = services._locked_vote
    seen = []

    def stale_first_lookup(p, u):
        seen.append(1)
        return None if len(seen) == 1 else real(p, u)

    with mock.patch.object(services, "_locked_vote", side_effect=stale_first_lookup):
        result = services.vote_poll(users[1], post.public_id, options[1].id)

    assert len(seen) == 2  # the insert hit IntegrityError and the vote was re-read

    assert result["option_id"] == options[1].id
    assert result["total_votes"] == 1
    assert PollVote.objects.get(user=users[1]).option_id == options[1].id


# --- B16: comment shards respect post visibility ---------------------------------------


def test_cannot_shard_comment_on_hidden_private_post(users, category):
    owner, stranger, follower = users
    User.objects.filter(pk=owner.pk).update(is_private=True)
    post = Post.objects.create(author=owner, category=category, title="Private")
    comment = PostComment.objects.create(post=post, author=owner, content="secret")

    with pytest.raises(HttpError) as exc:
        services.toggle_comment_soul_shard(stranger, comment.id)
    assert exc.value.status_code == 404

    Follow.objects.create(follower=follower, following=owner)
    assert services.toggle_comment_soul_shard(follower, comment.id)["sharded"] is True


# --- add_comment: duplicate-content key only after parent validation -------------------


def test_rejected_reply_does_not_block_a_corrected_retry(users, category):
    post = Post.objects.create(author=users[0], category=category, title="P")
    parent = services.add_comment(users[0], post.public_id, "parent")
    with pytest.raises(HttpError):
        services.add_comment(users[1], post.public_id, "same text", reply_to_id=999999)
    reply = services.add_comment(users[1], post.public_id, "same text", reply_to_id=parent.id)
    assert reply.reply_to_id == parent.id


# --- B10: view endpoint ----------------------------------------------------------------


def test_view_ignores_spoofed_forwarded_for_without_trusted_proxy(users, category):
    post = Post.objects.create(author=users[0], category=category, title="Viewed")
    client = Client(REMOTE_ADDR="198.51.100.1")
    for i in range(3):
        client.post(f"/api/posts/{post.public_id}/view", HTTP_X_FORWARDED_FOR=f"10.0.0.{i}")
    post.refresh_from_db()
    assert post.views_count == 1  # same REMOTE_ADDR, so one deduplicated view


def test_view_endpoint_is_rate_limited(users, category):
    post = Post.objects.create(author=users[0], category=category, title="Viewed")
    client = Client(REMOTE_ADDR="198.51.100.2")
    codes = [client.post(f"/api/posts/{post.public_id}/view").status_code for _ in range(61)]
    assert codes[:60] == [204] * 60
    assert codes[60] == 429


# --- B15: admin moderation ---------------------------------------------------------------


def test_moderator_soft_delete_keeps_comment_counts_in_sync(users, category):
    post = Post.objects.create(author=users[0], category=category, title="P")
    a = services.add_comment(users[1], post.public_id, "a")
    services.add_comment(users[1], post.public_id, "b")

    assert services.moderator_soft_delete_comments([a.id]) == 1
    assert services.moderator_soft_delete_comments([a.id]) == 0  # already tombstoned
    post.refresh_from_db()
    assert post.comments_count == 1


def test_admin_monitoring_totals_are_not_multiplied_by_joins(users, category, admin_client):
    author = users[0]
    for likes in (3, 4):
        p = Post.objects.create(author=author, category=category, title="P", likes_count=likes)
        for _ in range(2):
            PostComment.objects.create(post=p, author=author, content="c", like_count=5)

    res = admin_client.get("/admin/posts/post/monitoring/")
    assert res.status_code == 200
    row = next(u for u in res.context["page_obj"] if u.pk == author.pk)
    assert row.post_shards_received == 7
    assert row.comment_shards_received == 20


def test_feed_payload_still_serializes(users, category):
    Post.objects.create(author=users[0], category=category, title="P")
    body = json.loads(Client().get("/api/posts/").content)
    assert body["items"][0]["title"] == "P"
