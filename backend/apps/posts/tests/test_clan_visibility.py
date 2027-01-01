"""A members-only post must never reach someone outside its clan, on any surface."""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.clans.models import Clan, ClanMembership
from apps.clans.role_services import disband, kick_member
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.posts.apex_keys import gallery_zset_key
from apps.posts.apex_services import rank_hall_of_fame, save_manual_hof_entry
from apps.posts.models import (
    HallOfFameEntry,
    PollOption,
    Post,
    PostCategory,
    PostComment,
    SoulShard,
)
from apps.posts.periods import period_key_for
from apps.users.models import Follow
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db

OUTSIDERS = ["anonymous", "no_clan", "other_clan", "former_member"]


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Fan Art", slug="fan-art", is_gallery_eligible=True)


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def author(clan):
    return add_user(clan, username="author")


@pytest.fixture
def post(clan, category, author):
    post = Post.objects.create(
        author=author,
        category=category,
        clan=clan,
        audience="clan",
        title="Secret",
        image_url="https://media.example.com/posts/1/art.webp",
    )
    PollOption.objects.create(post=post, text="Yes")
    return post


@pytest.fixture
def comment(post, clan):
    return PostComment.objects.create(post=post, author=leader_of(clan), content="Psst")


class Viewer:
    def __init__(self, user=None):
        self.user = user
        self.client = Client()
        if user is not None:
            self.client.force_login(user)

    def get(self, path="", **params):
        return self.client.get(f"/api/posts/{path}", params)

    def send(self, method, path, data=None):
        return getattr(self.client, method)(
            f"/api/{path}", data or {}, content_type="application/json"
        )


@pytest.fixture(params=OUTSIDERS)
def outsider(request, clan, post, comment) -> Viewer:
    if request.param == "anonymous":
        return Viewer()
    if request.param == "other_clan":
        return Viewer(leader_of(make_clan()))
    if request.param == "former_member":
        user = add_user(clan)
        viewer = Viewer(user)
        assert viewer.get(post.public_id).status_code == 200
        assert viewer.client.post(
            "/api/clans/alpha/leave", {}, content_type="application/json"
        ).status_code in (204, 200)
        return viewer
    return Viewer(UserFactory())


@pytest.fixture
def member(clan) -> Viewer:
    return Viewer(add_user(clan))


def _titles(response) -> list[str]:
    assert response.status_code == 200
    return [item["title"] for item in response.json()["items"]]


def _refused(viewer: Viewer, response) -> bool:
    """404 for the signed in. Signed out, a write may stop at the login check before that."""
    return response.status_code == 404 or (viewer.user is None and response.status_code == 401)


@pytest.mark.parametrize("params", [{}, {"clan": "alpha"}, {"author_username": "author"}])
def test_feeds(outsider, member, post, params):
    """Home feed, clan feed and the author's profile feed."""
    assert _titles(member.get(**params)) == ["Secret"]
    assert _titles(outsider.get(**params)) == []


def test_detail(outsider, member, post):
    assert member.get(post.public_id).status_code == 200
    assert outsider.get(post.public_id).status_code == 404


def test_reading_comments(outsider, member, post, comment):
    path = f"{post.public_id}/comments"
    assert member.get(path).json()["items"][0]["content"] == "Psst"  # now it is cached
    assert outsider.get(path).status_code == 404


def test_writing_comments(outsider, member, post):
    path = f"posts/{post.public_id}/comments"
    assert member.send("post", path, {"content": "Hi"}).status_code == 201
    assert _refused(outsider, outsider.send("post", path, {"content": "Hi"}))
    assert PostComment.objects.filter(content="Hi").count() == 1


def test_comment_shard(outsider, member, comment):
    path = f"posts/comments/{comment.pk}/shard"
    assert member.send("post", path).status_code == 200
    assert _refused(outsider, outsider.send("post", path))


def test_post_shard(outsider, member, post):
    path = f"posts/{post.public_id}/shard"
    assert member.send("post", path).status_code == 200
    assert _refused(outsider, outsider.send("post", path))
    assert SoulShard.objects.filter(post=post).count() == 1


def test_bookmark(outsider, member, post):
    path = f"posts/{post.public_id}/bookmark"
    assert member.send("post", path).status_code == 200
    assert _refused(outsider, outsider.send("post", path))


def test_poll_vote(outsider, member, post):
    path, vote = f"posts/{post.public_id}/vote", {"option_id": post.poll_options.get().pk}
    assert member.send("post", path, vote).status_code == 200
    assert _refused(outsider, outsider.send("post", path, vote))


def test_view_count(outsider, member, post):
    path = f"posts/{post.public_id}/view"
    assert member.send("post", path).status_code == 204
    assert outsider.send("post", path).status_code == 404
    post.refresh_from_db()
    assert post.views_count == 1


def test_report(outsider, member, post):
    data = {"post_id": str(post.public_id), "reason": "spam"}
    assert member.send("post", "moderation/reports", data).status_code == 201
    assert _refused(outsider, outsider.send("post", "moderation/reports", data))


def test_gallery(outsider, member, post, fake_valkey):
    # Even if the ranking somehow names it.
    fake_valkey.zadd(gallery_zset_key("all", "trending"), {str(post.pk): 99.0})
    for viewer in (outsider, member):
        assert _titles(viewer.get("apex/gallery")) == []
        assert _titles(viewer.get(category_slug="fan-art")) == (
            ["Secret"] if viewer is member else []
        )


def test_hall_of_fame(outsider, post, category, settings):
    settings.APEX_HOF_MIN_UNIQUE_SHARDERS = 1
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = settings.APEX_MIN_SHARDS_EARNED = 0
    public = Post.objects.create(author=post.author, category=category, title="Public")
    for liked in (post, public):
        SoulShard.objects.create(post=liked, user=UserFactory(), counts_for_apex=True)
    week = period_key_for("weekly", timezone.now())
    ranked = rank_hall_of_fame("weekly", week, timezone.now() + timedelta(minutes=1))
    assert [row[0] for row in ranked["all"]] == [public]
    assert [row[0] for row in ranked["fan-art"]] == [public]

    entry = HallOfFameEntry(
        period_type="weekly", period_key="2026-W20", scope="all", rank=1, post=post
    )
    with pytest.raises(RuleViolation) as refused:
        save_manual_hof_entry(entry, curated_by=UserFactory())
    assert refused.value.code == "post_not_public"
    path = "apex/hall-of-fame"
    assert outsider.get(path, period_key="2026-W20").json()["entries"] == []


def test_a_former_member_cannot_edit_their_comment_but_can_delete_it(clan, post, comment):
    user = add_user(clan)
    mine = PostComment.objects.create(post=post, author=user, reply_to=comment, content="Mine")
    viewer, path = Viewer(user), f"posts/comments/{mine.pk}"
    edited = viewer.send("patch", path, {"content": "Edited"})
    assert edited.json()["reply_to"]["content"] == "Psst"

    ClanMembership.objects.filter(user=user).delete()
    assert viewer.send("patch", path, {"content": "Again"}).status_code == 404
    mine.refresh_from_db()
    assert mine.content == "Edited"
    assert viewer.send("delete", path).status_code == 204


def test_a_post_without_its_clan_is_only_for_its_author(post, member):
    """Django turns clan_id=None into IS NULL, which must not match people without a clan."""
    Post.objects.update(clan=None)
    for viewer in (Viewer(), Viewer(UserFactory()), member):
        assert viewer.get(post.public_id).status_code == 404
        assert _titles(viewer.get()) == []
    own = Viewer(post.author)
    assert own.get(post.public_id).json()["audience"] == "clan"
    assert _titles(own.get()) == ["Secret"]


def test_kicked_members_lose_access_at_once(clan, post, member):
    assert member.get(post.public_id).status_code == 200
    kick_member(leader_of(clan), "alpha", member.user.username)
    assert member.get(post.public_id).status_code == 404


def test_after_disbanding_only_the_author_sees_it(clan, post, member):
    disband(leader_of(clan), "alpha", confirm_name=clan.name)
    assert member.get(post.public_id).status_code == 404
    assert Viewer(post.author).get(post.public_id).status_code == 200


def test_members_of_a_suspended_clan_still_see_it(clan, post, member):
    Clan.objects.update(status="suspended")
    assert member.get(post.public_id).status_code == 200


def test_private_accounts(clan, category, author, member):
    """Members-only posts reach the clan anyway; public ones only the author's followers."""
    author.is_private = True
    author.save()
    for audience in ("public", "clan"):
        Post.objects.create(
            author=author, category=category, clan=clan, audience=audience, title=audience
        )
    follower = UserFactory()
    Follow.objects.create(follower=follower, following=author)
    assert _titles(member.get()) == ["clan"]
    assert _titles(Viewer(follower).get()) == ["public"]
    assert _titles(Viewer().get()) == []
