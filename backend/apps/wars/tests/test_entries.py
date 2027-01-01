from datetime import timedelta
from io import BytesIO

import pytest
from botocore.exceptions import EndpointConnectionError
from PIL import Image, ImageCms

from apps.clans.membership_services import disband_clan, leave_clan
from apps.clans.models import Clan, ClanMembership
from apps.clans.role_services import kick_member
from apps.clans.tests.api_client import error
from apps.clans.tests.factories import add_user, leader_of
from apps.media import storage
from apps.moderation.models import IntegritySignal
from apps.posts.models import Post, PostCategory
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from apps.wars import schedule
from apps.wars.models import WarDuel, WarEntry
from apps.wars.tests.helpers import (
    FRIDAY,
    MONDAY,
    SUNDAY,
    WEEK,
    WarApi,
    add_entry,
    big_clan,
    ready_upload,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def artist(alpha, open_war):
    user = add_user(alpha, username="artist")
    # Joined on Monday, before registration closed.
    ClanMembership.objects.filter(user=user).update(joined_at=MONDAY)
    return user


def can_submit(user) -> bool:
    return WarApi(user).get().json()["viewer"]["can_submit"]


def test_a_member_enters_a_sealed_post(open_war, alpha, artist):
    api = WarApi(artist)
    assert can_submit(artist)
    assert api.enter(ready_upload(artist), title=" Dusk ", caption="Ink").status_code == 204
    entry = WarEntry.objects.select_related("post").get()
    post = entry.post
    assert (entry.war, entry.clan, entry.artist, entry.slot) == (open_war, alpha, artist, None)
    assert (post.audience, post.clan, post.title, post.caption) == ("sealed", alpha, "Dusk", "Ink")
    assert (post.provenance, post.include_in_gallery) == ("original", False)
    assert not can_submit(artist)
    assert error(api.enter(ready_upload(artist))) == (409, "already_entered")


def test_the_image_must_be_a_fresh_upload_of_the_artist(artist, alpha):
    api = WarApi(artist)
    upload = ready_upload(add_user(alpha))
    assert error(api.enter(upload)) == (400, "invalid_image_upload")
    upload = ready_upload(artist)
    assert api.enter(upload).status_code == 204
    assert api.take_back().status_code == 204
    assert error(api.enter(upload)) == (400, "invalid_image_upload")
    assert api.enter(ready_upload(artist)).status_code == 204


def test_only_drawing_categories_are_allowed(artist):
    PostCategory.objects.create(name="Memes", slug="memes")
    PostCategory.objects.create(name="Old", slug="old", is_war_eligible=True, is_active=False)
    for slug in ("memes", "old", "nope", "a\x00b"):
        response = WarApi(artist).enter(ready_upload(artist), category_slug=slug)
        assert error(response) == (400, "category_not_allowed")
    assert error(WarApi(artist).enter(ready_upload(artist), title=" ")) == (422, "error")
    assert not Post.objects.exists()


def test_who_cannot_enter(open_war, alpha, artist, clock):
    late = add_user(alpha)  # joined now, after registration closed
    assert error(WarApi(late).enter(ready_upload(late))) == (403, "not_eligible")
    assert not can_submit(late)
    clanless = UserFactory()
    assert error(WarApi(clanless).enter(ready_upload(clanless))) == (403, "not_eligible")
    User.objects.filter(pk=artist.pk).update(apex_banned_until=clock.now + timedelta(days=1))
    assert error(WarApi(artist).enter(ready_upload(artist))) == (403, "not_eligible")
    assert not can_submit(artist)


def test_the_clan_must_be_fighting(open_war, artist, alpha):
    outsider = leader_of(big_clan())
    ClanMembership.objects.filter(user=outsider).update(joined_at=MONDAY)
    assert error(WarApi(outsider).enter(ready_upload(outsider))) == (409, "clan_not_in_war")
    open_war.matches.update(clan_a=alpha, clan_b=None)  # a bye
    assert error(WarApi(artist).enter(ready_upload(artist))) == (409, "clan_not_in_war")
    assert not can_submit(artist)


def test_a_suspended_clan_cannot_enter(artist, alpha):
    Clan.objects.filter(pk=alpha.pk).update(status="suspended")
    assert error(WarApi(artist).enter(ready_upload(artist))) == (403, "clan_suspended")
    assert not can_submit(artist)


def test_the_time_decides_even_if_the_task_is_late(open_war, artist, alpha, clock):
    add_entry(open_war, alpha, artist)
    clock.now = FRIDAY
    api = WarApi(artist)
    assert error(api.enter(ready_upload(artist))) == (409, "submissions_closed")
    assert error(api.take_back()) == (409, "submissions_closed")
    assert error(WarApi(leader_of(alpha)).choose(1)) == (409, "submissions_closed")


def test_withdrawing_leaves_the_post_to_its_author_alone(open_war, alpha, artist):
    entry = add_entry(open_war, alpha, artist, slot=1)
    assert WarApi(artist).take_back().status_code == 204
    assert not WarEntry.objects.exists()
    post = Post.objects.get(pk=entry.post_id)
    assert (post.audience, post.clan) == ("clan", None)
    assert can_submit(artist)
    assert WarApi(artist).take_back().status_code == 204


@pytest.mark.parametrize("way", ["leave", "kick", "disband", "delete_account", "delete_post"])
@pytest.mark.parametrize("closed", [False, True])
def test_going_away_withdraws_the_entry_only_while_submissions_are_open(
    open_war, alpha, artist, clock, way, closed
):
    entry = add_entry(open_war, alpha, artist, slot=1)
    other = add_entry(open_war, alpha, slot=2)
    if closed:
        clock.now = FRIDAY
    if way == "leave":
        leave_clan(artist, alpha.slug)
    elif way == "kick":
        kick_member(leader_of(alpha), alpha.slug, artist.username)
    elif way == "disband":
        disband_clan(alpha)
    elif way == "delete_account":
        artist.delete()
    else:
        entry.post.delete()
    assert WarEntry.objects.filter(pk=entry.pk).exists() is closed
    assert WarEntry.objects.filter(pk=other.pk).exists() is (closed or way != "disband")
    post = Post.objects.filter(pk=entry.post_id).first()
    if way.startswith("delete"):
        assert post is None
    else:
        expected = ("sealed", alpha.pk) if closed else ("clan", None)
        assert (post.audience, post.clan_id) == expected


def test_each_sees_the_entries_they_may_see(open_war, alpha, beta, artist):
    mine = add_entry(open_war, alpha, artist, slot=1)
    other = add_entry(open_war, alpha)
    theirs = add_entry(open_war, beta)
    shown = WarApi(artist).entries()
    assert [(entry["id"], entry["is_mine"], entry["slot"]) for entry in shown] == [
        (mine.pk, True, None)
    ]
    leader = WarApi(leader_of(alpha)).entries()
    assert [(entry["id"], entry["slot"]) for entry in leader] == [(mine.pk, 1), (other.pk, None)]
    assert "blind_image_url" not in leader[0]
    assert WarApi(add_user(alpha, "officer")).entries() == []
    assert [e["id"] for e in WarApi(leader_of(beta)).entries()] == [theirs.pk]
    assert WarApi(UserFactory()).entries() == []
    response = WarApi(artist).get("current/entries")
    assert response["Cache-Control"] == "no-store"


def test_upload_scanning_and_copy_detection_still_run(
    open_war, alpha, artist, django_capture_on_commit_callbacks
):
    original = ready_upload(UserFactory(), phash=12345, phash_mirror=54321)
    Post.objects.create(
        author=original.owner,
        category=PostCategory.objects.get(slug="fan-art"),
        title="First",
        image_upload=original,
    )
    upload = ready_upload(
        artist, phash=12345, phash_mirror=54321, ai_metadata={"generator": "SomeAI"}
    )
    with django_capture_on_commit_callbacks(execute=True):
        assert WarApi(artist).enter(upload).status_code == 204
    post = WarEntry.objects.get().post
    kinds = set(IntegritySignal.objects.filter(post=post).values_list("kind", flat=True))
    assert kinds == {"duplicate_image", "provenance_conflict"}
    assert post.apex_status == "held"


# --- the copies voters see ---


def blind_keys(r2) -> list[str]:
    return [key for key in r2.objects if key.startswith("wars/")]


def image_with_profile() -> bytes:
    """A post image whose colour profile names a program."""
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    image = Image.new("RGBA", (300, 200), (200, 30, 30, 128))
    out = BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "ArtistCam"
    image.save(out, "WEBP", icc_profile=profile, exif=exif.tobytes(), xmp=b"<x>ArtistCam</x>")
    return out.getvalue()


def test_blind_copies_say_nothing_about_the_artist(open_war, alpha, beta, artist, clock, fake_r2):
    entry = add_entry(open_war, alpha, artist, r2=fake_r2)
    fake_r2.objects[storage.key_from_public_url(entry.post.image_url)] = image_with_profile()
    add_entry(open_war, beta, r2=fake_r2)
    clock.go(FRIDAY, runs=2)
    entry.refresh_from_db()
    assert len(blind_keys(fake_r2)) == 2
    key = storage.key_from_public_url(entry.blind_image_url)
    for secret in (f"/{artist.pk}/", artist.username, alpha.slug, entry.post.title):
        assert secret not in key
    assert set(fake_r2.meta[key]) == {"content_type", "cache_control"}
    copy = Image.open(BytesIO(fake_r2.objects[key]))
    assert copy.size == (300, 200)
    assert not {"icc_profile", "exif", "xmp"} & copy.info.keys()
    assert copy.mode == "RGBA"


def test_voting_waits_for_storage_and_carries_on(
    open_war, alpha, beta, clock, fake_r2, monkeypatch
):
    for clan in (alpha, beta):
        add_entry(open_war, clan, r2=fake_r2)
    upload, calls = storage.upload, []

    def flaky(key, data, **kwargs):
        calls.append(key)
        if len(calls) > 1:
            raise EndpointConnectionError(endpoint_url="https://r2.test")
        upload(key, data, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(storage, "upload", flaky)
        clock.go(FRIDAY)
        open_war.refresh_from_db()
        assert (open_war.status, len(blind_keys(fake_r2))) == ("submission", 1)
        assert WarDuel.objects.count() == 3
    made = blind_keys(fake_r2)
    clock.go(FRIDAY + timedelta(minutes=5))
    open_war.refresh_from_db()
    assert open_war.status == "voting"
    assert len(blind_keys(fake_r2)) == 2
    assert made[0] in blind_keys(fake_r2)  # not made again
    assert WarDuel.objects.count() == 3


def test_an_image_that_is_gone_does_not_stop_the_war(open_war, alpha, beta, clock, fake_r2):
    add_entry(open_war, alpha)  # no file
    add_entry(open_war, beta, r2=fake_r2)
    clock.go(FRIDAY)
    open_war.refresh_from_db()
    assert open_war.status == "voting"


def test_storage_trouble_cannot_hold_the_war_past_the_vote(
    open_war, alpha, clock, fake_r2, monkeypatch
):
    add_entry(open_war, alpha, r2=fake_r2)

    def down(*args, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://r2.test")

    monkeypatch.setattr(storage, "download", down)
    clock.go(SUNDAY)
    open_war.refresh_from_db()
    assert open_war.status == "review"


@pytest.mark.parametrize("end", ["published", "cancelled"])
def test_afterwards_posts_are_unsealed_and_copies_deleted(
    open_war, alpha, beta, clock, fake_r2, end
):
    chosen = [add_entry(open_war, alpha, r2=fake_r2) for _ in range(3)]
    spare = add_entry(open_war, alpha, r2=fake_r2)
    clock.go(FRIDAY)
    assert len(blind_keys(fake_r2)) == 3
    if end == "cancelled":
        schedule.cancel_war(open_war.pk)
        clock.go(FRIDAY + timedelta(minutes=5))
    else:
        clock.go(MONDAY + WEEK, runs=2)
    assert blind_keys(fake_r2) == []
    assert not WarEntry.objects.exclude(blind_image_url="").exists()
    audiences = {
        entry.pk: Post.objects.values_list("audience", "clan").get(pk=entry.post_id)
        for entry in (*chosen, spare)
    }
    fought = "public" if end == "published" else "clan"
    assert audiences == {
        **{entry.pk: (fought, alpha.pk) for entry in chosen},
        spare.pk: ("clan", alpha.pk),
    }
