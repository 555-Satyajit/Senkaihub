"""A locked vault post must not reach anyone who is behind, on any surface.

The marker tests read the raw response text, so a field added later is covered as well.
"""

import pytest
from django.utils import timezone

from apps.clans.models import ClanVault
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanVaultFactory, add_user, leader_of, make_clan
from apps.notifications.models import Notification
from apps.posts.models import PollOption, Post, PostBookmark, PostCategory, PostComment
from apps.tracker.models import UserProgress
from apps.tracker.tests.api_client import TrackerApi
from apps.tracker.tests.factories import SeriesFactory, watched

pytestmark = pytest.mark.django_db

UNIT = 12
MARKERS = {
    "title": "MARKTITLE",
    "caption": "MARKCAPTION",
    "poll option": "MARKPOLL",
    "author": "markauthor",
    "author's name": "MARKNAME",
    "image": "markimage",
    "comment": "MARKCOMMENT",
}


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def vault(clan):
    return ClanVaultFactory(clan=clan, series=SeriesFactory(title="Frieren"))


@pytest.fixture
def author(clan):
    return add_user(clan, username="markauthor", display_name="MARKNAME")


@pytest.fixture
def post(clan, vault, author):
    post = Post.objects.create(
        author=author,
        category=PostCategory.objects.create(name="Talk", slug="talk"),
        clan=clan,
        audience="clan",
        vault=vault,
        unlock_unit=UNIT,
        title="MARKTITLE",
        caption="MARKCAPTION",
        image_url="https://media.example.com/markimage.webp",
        thumbnail_url="https://media.example.com/markimage-small.webp",
        blur_data_url="data:image/webp;base64,markimage",
    )
    PollOption.objects.create(post=post, text="MARKPOLL")
    PostComment.objects.create(post=post, author=author, content="MARKCOMMENT")
    return post


def _involve(user, post) -> None:
    """Leave traces from when the post was open for them: a bookmark, a comment, a reply to it."""
    PostBookmark.objects.create(post=post, user=user)
    PostComment.objects.create(post=post, author=user, content="Mine")
    Notification.objects.create(recipient=user, kind="reply", actor=post.author, post=post)


@pytest.fixture(params=["member", "officer", "co_leader", "other_clan"])
def behind(request, clan, vault, post):
    """Someone for whom the post is locked; one unit short, or in another clan altogether."""
    if request.param == "other_clan":
        user = leader_of(make_clan(slug="beta"))
        watched(user, vault.series, UNIT + 5)
    else:
        user = add_user(clan, request.param)
        watched(user, vault.series, UNIT - 1)
    _involve(user, post)
    return user


def _everything(user, post, vault) -> dict[str, tuple[int, str]]:
    """Each surface's status and raw text."""
    api = Api(user)
    client, path = api.client, f"/api/posts/{post.public_id}"
    comment = post.comments.first()
    send = {"content_type": "application/json"}
    report = {"post_id": str(post.public_id), "reason": "spam"}
    responses = {
        "vault list": api.get("alpha/vaults"),
        "vault posts": api.get(f"alpha/vaults/{vault.pk}/posts"),
        "detail": client.get(path),
        "home feed": client.get("/api/posts/"),
        "category feed": client.get("/api/posts/", {"category_slug": "talk"}),
        "clan feed": client.get("/api/posts/", {"clan": "alpha"}),
        "author's profile": client.get("/api/posts/", {"author_username": "markauthor"}),
        "gallery": client.get("/api/posts/apex/gallery"),
        "pinned": api.get("alpha/pinned"),
        "activity log": api.get("alpha/events"),
        "comments": client.get(f"{path}/comments"),
        "notifications": client.get("/api/notifications/"),
        "progress": client.get("/api/tracker/me/progress"),
        "bookmark": client.post(f"{path}/bookmark", {}, **send),
        "shard": client.post(f"{path}/shard", {}, **send),
        "view": client.post(f"{path}/view", {}, **send),
        "vote": client.post(f"{path}/vote", {"option_id": post.poll_options.get().pk}, **send),
        "new comment": client.post(f"{path}/comments", {"content": "Hi"}, **send),
        "comment shard": client.post(f"/api/posts/comments/{comment.pk}/shard", {}, **send),
        "own comment": client.patch(
            f"/api/posts/comments/{post.comments.filter(author=user).first().pk}",
            {"content": "New"},
            **send,
        ),
        "report": client.post("/api/moderation/reports", report, **send),
        "pin": api.put(f"alpha/posts/{post.public_id}/pin"),
        "remove": api.delete(f"alpha/posts/{post.public_id}"),
        "edit": client.patch(path, {"title": "Mine now"}, **send),
        "delete": client.delete(path),
    }
    return {name: (res.status_code, res.content.decode()) for name, res in responses.items()}


def _leaks(seen: dict[str, tuple[int, str]]) -> list[str]:
    return [
        f"{marker} in {surface}"
        for surface, (_, text) in seen.items()
        for name, marker in MARKERS.items()
        if marker.lower() in text.lower()
    ]


def test_no_surface_shows_a_locked_post(clan, vault, post, author, behind):
    # An officer who is ahead has already handled another post by the same author.
    ahead = add_user(clan, "officer")
    watched(ahead, vault.series, UNIT)
    other = Post.objects.create(
        author=author,
        category=post.category,
        clan=clan,
        audience="clan",
        vault=vault,
        unlock_unit=UNIT,
        title="MARKTITLE two",
    )
    assert Api(ahead).delete(f"alpha/posts/{other.public_id}").status_code == 204
    # The comments are cached by now.
    assert "MARKCOMMENT" in Api(ahead).client.get(f"/api/posts/{post.public_id}/comments").text

    seen = _everything(behind, post, vault)
    assert _leaks(seen) == []
    refused = (
        "comments,bookmark,shard,view,vote,new comment,comment shard,own comment,report,edit,delete"
    )
    for surface in refused.split(","):
        assert seen[surface][0] == 404, surface
    in_clan = clan.memberships.filter(user=behind).exists()
    assert seen["detail"][0] == (403 if in_clan else 404)
    post.refresh_from_db()
    assert (post.title, post.vault, post.views_count) == ("MARKTITLE", vault, 0)


def test_the_markers_are_there_for_someone_who_got_that_far(clan, vault, post):
    """Otherwise the test above could pass for the wrong reason."""
    user = add_user(clan, "officer")
    watched(user, vault.series, UNIT)
    _involve(user, post)
    seen = _everything(user, post, vault)
    for surface in ("vault posts", "detail"):
        found = {name for name, marker in MARKERS.items() if marker in seen[surface][1]}
        assert found >= set(MARKERS) - {"comment"}, surface
    assert "MARKCOMMENT" in seen["comments"][1]
    assert "MARKTITLE" in seen["notifications"][1]


def test_feeds_leave_out_vault_posts_for_everyone(clan, vault, post, author):
    ahead = add_user(clan)
    watched(ahead, vault.series, UNIT)
    for user in (ahead, author):
        for params in ({}, {"clan": "alpha"}, {"author_username": "markauthor"}):
            assert Api(user).client.get("/api/posts/", params).json()["items"] == []
        assert len(Api(user).get(f"alpha/vaults/{vault.pk}/posts").json()["items"]) == 1


def _can_read(user, post) -> bool:
    status = Api(user).client.get(f"/api/posts/{post.public_id}").status_code
    assert status in (200, 403, 404)
    return status == 200


def test_it_opens_at_the_exact_unit_and_locks_again(clan, vault, post):
    user = add_user(clan)
    tracker = TrackerApi(user)
    assert not _can_read(user, post)  # no progress at all counts as 0
    for unit, opened in ((11, False), (12, True), (13, True), (11, False), (12, True), (0, False)):
        assert tracker.save(vault.series_id, unit).status_code == 200
        assert _can_read(user, post) is opened, unit
        page = Api(user).get(f"alpha/vaults/{vault.pk}/posts").json()
        assert len(page["items"]) == (1 if opened else 0)
        assert page["locked"] == ([] if opened else [{"unlock_unit": 12, "count": 1}])
    watched(user, vault.series, 12)
    assert tracker.delete(vault.series_id).status_code == 204
    assert not _can_read(user, post)


def test_only_progress_in_the_vaults_own_series_counts(clan, vault, post):
    user = add_user(clan)
    watched(user, SeriesFactory(title="Frieren"), 99)
    watched(add_user(clan), vault.series, 99)  # somebody else's doesn't either
    assert not _can_read(user, post)


def test_authors_always_see_their_own(post, author):
    assert not UserProgress.objects.filter(user=author).exists()
    assert _can_read(author, post)


def test_the_locked_answer(clan, vault, post):
    user = add_user(clan)
    response = Api(user).client.get(f"/api/posts/{post.public_id}")
    assert error(response) == (403, "vault_locked")
    assert response.json() == {
        "code": "vault_locked",
        "message": "Locked until you reach episode 12 of Frieren.",
        "fields": None,
        "vault": {
            "clan_slug": "alpha",
            "vault_id": vault.pk,
            "series_title": "Frieren",
            "series_kind": "anime",
            "unlock_unit": 12,
        },
    }
    assert str(post.public_id) not in response.content.decode()


def test_manga_are_counted_in_chapters(clan, post, vault):
    vault.series.kind = "manga"
    vault.series.save()
    response = Api(add_user(clan)).client.get(f"/api/posts/{post.public_id}")
    assert response.json()["message"] == "Locked until you reach chapter 12 of Frieren."


def test_everyone_else_cannot_tell_it_from_a_missing_post(clan, post):
    missing = "/api/posts/00000000-0000-4000-8000-000000000000"
    for user in (None, leader_of(make_clan())):
        client = Api(user).client
        response = client.get(f"/api/posts/{post.public_id}")
        assert response.status_code == 404
        assert response.content == client.get(missing).content
    ordinary = Post.objects.create(
        author=post.author, category=post.category, clan=clan, audience="clan", title="x"
    )
    assert (
        Api(leader_of(make_clan())).client.get(f"/api/posts/{ordinary.public_id}").status_code
        == 404
    )


def test_an_archived_vault_is_closed_for_all_but_the_author(clan, vault, post, author):
    ahead = add_user(clan)
    watched(ahead, vault.series, 99)
    _involve(ahead, post)
    ClanVault.objects.update(archived_at=timezone.now())
    for user in (ahead, leader_of(clan)):
        assert Api(user).client.get(f"/api/posts/{post.public_id}").status_code == 404
    assert Api(ahead).client.get("/api/notifications/").json()["items"] == []
    assert _can_read(author, post)


def test_a_former_member_loses_access_at_once(clan, vault, post):
    user = add_user(clan)
    watched(user, vault.series, 99)
    assert _can_read(user, post)
    clan.memberships.filter(user=user).delete()
    assert Api(user).client.get(f"/api/posts/{post.public_id}").status_code == 404


def test_a_vault_of_another_clan_opens_nothing(clan, vault, post):
    """If the post's clan and its vault's ever disagree, neither clan's members see it."""
    other = make_clan()
    Post.objects.update(clan=other)
    for user in (add_user(clan), add_user(other)):
        watched(user, vault.series, 99)
        assert not _can_read(user, post)
