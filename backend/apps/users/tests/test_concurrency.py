"""Real simultaneous requests. SQLite ignores select_for_update, so these need Postgres."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from functools import partial
from threading import Barrier

import pytest
from django.conf import settings
from django.db import connection
from django.test import Client
from django.utils import timezone

from apps.clans.models import ClanRole
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.clans.tests.test_concurrency import _together
from apps.exports.tasks import build_export_task
from apps.posts.models import PollOption, SoulShard
from apps.posts.services import (
    add_comment,
    toggle_comment_soul_shard,
    toggle_soul_shard,
    vote_poll,
)
from apps.posts.tests.factories import PostFactory
from apps.users.deletion_services import keep_account
from apps.users.erase_services import erase_due_accounts
from apps.users.models import Block, Follow, FollowRequest, User
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(connection.vendor != "postgresql", reason="needs Postgres' row locks"),
]


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def test_a_follow_never_slips_in_beside_a_block():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory()
        fan_client, star_client = _client(fan), _client(star)
        _together(
            lambda c=fan_client, s=star: c.post(f"/api/users/{s.username}/follow"),
            lambda c=star_client, f=fan: c.post(f"/api/users/{f.username}/block"),
        )
        assert Block.objects.filter(blocker=star, blocked=fan).exists()
        assert not Follow.objects.filter(follower=fan, following=star).exists()


def test_blocking_each_other_at_once_does_not_deadlock():
    for _ in range(6):
        one, two = UserFactory(), UserFactory()
        clients = _client(one), _client(two)
        answers = _together(
            lambda c=clients[0], u=two: c.post(f"/api/users/{u.username}/block"),
            lambda c=clients[1], u=one: c.post(f"/api/users/{u.username}/block"),
        )
        assert answers == ["204", "not_found"]  # for the second, the first is gone already


def test_two_requests_at_once_create_one():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory(is_private=True)
        clients = _client(fan), _client(fan)
        path = f"/api/users/{star.username}/follow"
        answers = _together(*[lambda c=c, p=path: c.post(p) for c in clients])
        assert answers == ["204", "204"]
        assert FollowRequest.objects.filter(sender=fan, target=star).count() == 1


def test_nobody_is_left_waiting_for_an_account_that_goes_public():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory(is_private=True)
        fan_client, star_client = _client(fan), _client(star)
        _together(
            lambda c=fan_client, s=star: c.post(f"/api/users/{s.username}/follow"),
            lambda c=star_client: c.patch(
                "/api/users/me/profile", {"is_private": False}, content_type="application/json"
            ),
        )
        assert not FollowRequest.objects.exists()
        assert Follow.objects.filter(follower=fan, following=star).exists()


def test_a_request_never_survives_a_block_at_the_same_moment():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory(is_private=True)
        fan_client, star_client = _client(fan), _client(star)
        _together(
            lambda c=fan_client, s=star: c.post(f"/api/users/{s.username}/follow"),
            lambda c=star_client, f=fan: c.post(f"/api/users/{f.username}/block"),
        )
        assert not FollowRequest.objects.exists()


def test_two_downloads_at_once_make_one(settings, monkeypatch):
    settings.R2_PRIVATE_BUCKET = "private-test"
    monkeypatch.setattr(build_export_task, "delay", lambda export_id: None)
    for _ in range(6):
        user = UserFactory()
        clients = _client(user), _client(user)
        answers = _together(*[lambda c=c: c.post("/api/exports/") for c in clients])
        assert answers == ["201", "export_in_progress"]
        assert user.data_exports.count() == 1


def test_nobody_is_handed_a_clan_while_deleting_their_account():
    url = "/api/users/me/deletion"
    for _ in range(6):
        clan = make_clan()
        leader, heir = leader_of(clan), add_user(clan)
        leader_client, heir_client = _client(leader), _client(heir)
        asked = {"confirm_username": heir.username}
        answers = _together(
            lambda c=leader_client, k=clan, h=heir: c.post(
                f"/api/clans/{k.slug}/transfer",
                {"username": h.username},
                content_type="application/json",
            ),
            lambda c=heir_client, a=asked: c.post(url, a, content_type="application/json"),
        )
        heir.refresh_from_db()
        is_leader = clan.memberships.get(user=heir).role == ClanRole.LEADER
        assert is_leader == (heir.deletion_requested_at is None), answers


def _at_once(*calls) -> None:
    """Like _together, for calls that aren't requests. Being refused is fine."""
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait(timeout=10)
        try:
            call()
        except RuleViolation:
            pass
        finally:
            connection.close()

    with ThreadPoolExecutor(len(calls)) as pool:
        list(pool.map(run, calls))


def test_an_account_is_kept_or_erased_but_never_half():
    """At the moment the 30 days end, both may be tried at once."""
    for wait in (0, 5, 10, 20, 30, 50):
        user = UserFactory()
        like = SoulShard.objects.create(post=PostFactory(), user=user)
        days = timedelta(days=settings.ACCOUNT_DELETION_DAYS)
        user.deletion_requested_at = timezone.now() - days + timedelta(milliseconds=wait)
        user.save()
        _at_once(partial(keep_account, user), erase_due_accounts)
        erase_due_accounts()
        left = User.objects.filter(pk=user.pk).first()
        assert (left is not None) == SoulShard.objects.filter(pk=like.pk).exists()
        assert left is None or left.deletion_requested_at is None


def _act(user, post, option, comment) -> list:
    return [
        partial(add_comment, user, post.public_id, "me too", reply_to_id=comment.pk),
        partial(vote_poll, user, post.public_id, option.pk),
        partial(toggle_soul_shard, user, post.public_id),
        partial(toggle_comment_soul_shard, user, comment.pk),
    ]


def test_counts_are_right_when_others_act_while_somebody_is_erased():
    for _ in range(6):
        gone, fan, author = UserFactory(), UserFactory(), UserFactory()
        post = PostFactory(author=author)
        option = PollOption.objects.create(post=post, text="Yes")
        first = add_comment(author, post.public_id, "first")
        for act in _act(gone, post, option, first):
            act()
        long_ago = timezone.now() - timedelta(days=31)
        User.objects.filter(pk=gone.pk).update(deletion_requested_at=long_ago)
        _at_once(erase_due_accounts, *_act(fan, post, option, first))
        erase_due_accounts()  # in case it lost to one of them
        assert not User.objects.filter(pk=gone.pk).exists()
        for row in (post, option, first, author):
            row.refresh_from_db()
        assert (post.likes_count, post.comments_count, option.votes_count) == (1, 2, 1)
        assert (first.like_count, first.reply_count, author.shards_earned) == (1, 1, 1)
