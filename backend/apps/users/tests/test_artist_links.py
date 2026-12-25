"""Artist links: URL parsing, ownership rules, admin review and what the public profile shows."""

import re
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.admin.sites import AdminSite
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.test import Client
from django.utils import timezone

from apps.posts.models import Post, PostCategory
from apps.users import artist_link_services
from apps.users.admin import ArtistLinkAdmin, UserAdmin
from apps.users.artist_links import MAX_URL_LENGTH, parse_profile_url
from apps.users.models import ArtistLink, User
from apps.users.selectors import profile_cache_key
from apps.users.services import recompute_trust_levels
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation


def make_link(user, handle="artist", *, platform="x", status="pending", **fields):
    return ArtistLink.objects.create(
        user=user,
        platform=platform,
        handle=handle,
        profile_url=f"https://x.com/{handle}",
        verification_code="senkai-abcd2345",
        status=status,
        **fields,
    )


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://x.com/Some_Artist", ("x", "some_artist", "https://x.com/some_artist")),
        ("http://www.twitter.com/some_artist/?s=20#top",
         ("x", "some_artist", "https://x.com/some_artist")),
        ("  HTTPS://Mobile.X.com./Some_Artist ", ("x", "some_artist", "https://x.com/some_artist")),
        ("https://www.pixiv.net/users/12345",
         ("pixiv", "12345", "https://www.pixiv.net/users/12345")),
        ("https://pixiv.net/en/users/0012345/",
         ("pixiv", "12345", "https://www.pixiv.net/users/12345")),
        ("https://bsky.app/profile/Artist.bsky.social",
         ("bluesky", "artist.bsky.social", "https://bsky.app/profile/artist.bsky.social")),
        ("https://www.artstation.com/SomeArtist/",
         ("other", "artstation.com/SomeArtist", "https://www.artstation.com/SomeArtist")),
        ("https://artist.tumblr.com", ("other", "artist.tumblr.com", "https://artist.tumblr.com")),
        # Lookalikes are just other sites.
        ("https://x.com.evil.example/artist",
         ("other", "x.com.evil.example/artist", "https://x.com.evil.example/artist")),
        ("https://notx.com/artist", ("other", "notx.com/artist", "https://notx.com/artist")),
    ],
)  # fmt: skip
def test_parse_profile_url(url, expected):
    assert parse_profile_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "",
        "x.com/artist",
        "javascript:alert(1)",
        "ftp://x.com/artist",
        "//x.com/artist",
        "https://",
        "https://localhost/artist",
        "https://127.0.0.1/artist",
        "https://[::1]/artist",
        "https://[broken/artist",
        "https://x.com:99999/artist",
        "https://x.com:8443/artist",
        "https://x.com@evil.example/artist",
        "https://evil.example\\@x.com/artist",
        "https://x.com/art\nist",
        "https://\u0445.com/artist",  # Cyrillic "х"
        f"https://example.com/{'a' * MAX_URL_LENGTH}",
        # Known platforms must be readable, or one account could be claimed under two handles.
        "https://x.com/",
        "https://x.com/home",
        "https://x.com/artist/status/1",
        "https://x.com/name_longer_than_15",
        "https://m.twitter.com/artist",
        "https://www.pixiv.net/artworks/12345",
        "https://www.pixiv.net/users/0",
        "https://www.pixiv.net/users/abc",
        "https://pixiv.me/artist",
        "https://bsky.app/profile/did:plc:abc123",
        "https://bsky.app/profile/artist",
        "https://artist.bsky.social",
        # Other sites: no parts we would have to guess about.
        "https://example.com/member.php?id=5",
        "https://example.com/#/artist",
        "https://example.com/a/../b",
        "https://example.com/%61rtist",
    ],
)
def test_parse_rejects_unusable_urls(url):
    with pytest.raises(RuleViolation) as exc:
        parse_profile_url(url)
    assert (exc.value.code, exc.value.status) == ("invalid_profile_url", 400)


@pytest.mark.django_db
def test_only_one_verified_link_per_handle():
    make_link(UserFactory(), status="verified")
    make_link(UserFactory())  # pending claims on the same handle are fine
    make_link(UserFactory(), status="rejected")
    make_link(UserFactory(), status="verified", platform="other")
    with pytest.raises(IntegrityError), transaction.atomic():
        make_link(UserFactory(), status="verified")


URL = "/api/users/me/artist-links"


def _client(user):
    client = Client()
    client.force_login(user)
    return client


def _add(client, url="https://x.com/artist"):
    return client.post(URL, {"profile_url": url}, content_type="application/json")


def _error(res):
    return res.status_code, res.json()["code"]


@pytest.mark.django_db
def test_add_list_and_delete_own_link():
    client = _client(UserFactory())
    res = _add(client, "https://twitter.com/Artist")
    assert res.status_code == 201
    link = res.json()
    assert (link["platform"], link["handle"], link["status"]) == ("x", "artist", "pending")
    assert re.fullmatch(r"senkai-[a-z2-9]{8}", link["verification_code"])
    assert client.get(URL).json() == [link]

    assert client.delete(f"{URL}/{link['id']}").status_code == 204
    assert client.get(URL).json() == []
    assert _error(client.delete(f"{URL}/{link['id']}")) == (404, "not_found")


@pytest.mark.django_db
def test_endpoints_need_an_onboarded_user():
    link = make_link(UserFactory())
    fresh = _client(UserFactory(onboarded_at=None))
    for client, expected in ((Client(), 401), (fresh, 403)):
        assert client.get(URL).status_code == expected
        assert _add(client).status_code == expected
        assert client.delete(f"{URL}/{link.pk}").status_code == expected


@pytest.mark.django_db
def test_another_users_links_are_invisible_and_cannot_be_deleted():
    link = make_link(UserFactory())
    client = _client(UserFactory())
    assert client.get(URL).json() == []
    assert _error(client.delete(f"{URL}/{link.pk}")) == (404, "not_found")
    assert ArtistLink.objects.filter(pk=link.pk).exists()


@pytest.mark.django_db
def test_add_rejects_bad_url_and_duplicates_but_allows_retry_after_rejection():
    user = UserFactory()
    client = _client(user)
    assert _error(_add(client, "https://x.com/home")) == (400, "invalid_profile_url")
    assert _add(client).status_code == 201
    assert _error(_add(client, "https://twitter.com/ARTIST")) == (409, "already_linked")
    ArtistLink.objects.filter(user=user).update(status="rejected")
    assert _add(client).status_code == 201


@pytest.mark.django_db
def test_at_most_five_links_counting_rejected_ones():
    user = UserFactory()
    client = _client(user)
    links = [make_link(user, f"a{i}", status="rejected") for i in range(5)]
    assert _error(_add(client)) == (409, "too_many_links")
    client.delete(f"{URL}/{links[0].pk}")
    assert _add(client).status_code == 201


@pytest.mark.django_db
def test_cannot_claim_a_handle_verified_for_someone_else():
    make_link(UserFactory(), status="verified")
    client = _client(UserFactory())
    assert _error(_add(client, "https://x.com/ARTIST")) == (409, "handle_already_verified")


@pytest.mark.django_db
@pytest.mark.parametrize("write", ["add", "delete"])
def test_writes_lock_the_owner_first(write):
    """SQLite has no row locks, so check that the lock is requested before links are read."""
    user = UserFactory()
    link = make_link(user, "first")
    calls = []
    original = QuerySet.select_for_update

    def spy(self, *args, **kwargs):
        calls.append((self.model, kwargs.get("no_key", False)))
        return original(self, *args, **kwargs)

    with patch.object(QuerySet, "select_for_update", spy):
        if write == "add":
            artist_link_services.add_artist_link(user, "https://x.com/second")
        else:
            artist_link_services.delete_own_link(user, link.pk)
    assert calls[0] == (User, True)


@pytest.fixture
def trusted_artist():
    """Onboarded 10 days ago with one post: TL1, or TL3 once verified."""
    user = UserFactory(onboarded_at=timezone.now() - timedelta(days=10))
    category = PostCategory.objects.create(name="Fan Art", slug="fan-art")
    Post.objects.create(author=user, category=category, title="Art")
    recompute_trust_levels(User.objects.filter(pk=user.pk))
    return user


def _state(user):
    user.refresh_from_db()
    return user.is_verified_artist, user.trust_level


@pytest.mark.django_db
def test_deleting_the_last_verified_link_clears_the_flag_and_trust(trusted_artist):
    user = trusted_artist
    first = make_link(user, "one", status="verified")
    second = make_link(user, "two", status="verified")
    pending = make_link(user, "three")
    User.objects.filter(pk=user.pk).update(is_verified_artist=True, trust_level=3)
    client = _client(user)

    for link in (pending, first):
        client.delete(f"{URL}/{link.pk}")
        assert _state(user) == (True, 3)
    client.delete(f"{URL}/{second.pk}")
    assert _state(user) == (False, 1)


@pytest.mark.django_db
def test_deleting_a_pending_link_keeps_a_flag_set_by_hand(trusted_artist):
    User.objects.filter(pk=trusted_artist.pk).update(is_verified_artist=True, trust_level=3)
    link = make_link(trusted_artist)
    _client(trusted_artist).delete(f"{URL}/{link.pk}")
    assert _state(trusted_artist) == (True, 3)


@pytest.fixture
def admin_client(db):
    return _client(UserFactory(username="boss", is_staff=True, is_superuser=True))


ADMIN_URL = "/admin/users/artistlink/"


def _admin_action(client, action, *links, **extra):
    data = {"action": action, "_selected_action": [link.pk for link in links], **extra}
    res = client.post(ADMIN_URL, data, follow=True)
    assert res.status_code == 200
    return res.content.decode()


def test_admin_approval_verifies_the_user_and_gives_tl3(admin_client, trusted_artist):
    link = make_link(trusted_artist)
    page = admin_client.get(f"{ADMIN_URL}?status__exact=pending").content.decode()
    assert 'href="https://x.com/artist"' in page
    assert link.verification_code in page
    assert _state(trusted_artist) == (False, 1)

    assert "Approved 1 link(s)." in _admin_action(admin_client, "approve_links", link)
    link.refresh_from_db()
    assert (link.status, link.verified_by.username) == ("verified", "boss")
    assert link.verified_at is not None
    assert _state(trusted_artist) == (True, 3)


@pytest.mark.django_db
def test_approval_does_not_skip_the_account_age_rule():
    user = UserFactory()  # onboarded just now, no posts
    artist_link_services.approve_link(make_link(user).pk, by=UserFactory())
    assert _state(user) == (True, 0)


def test_a_handle_verified_for_one_user_cannot_be_verified_for_another(admin_client):
    first, second = make_link(UserFactory()), make_link(UserFactory())
    page = _admin_action(admin_client, "approve_links", first, second)
    assert "already verified for another user" in page
    first.refresh_from_db()
    second.refresh_from_db()
    assert (first.status, second.status) == ("verified", "pending")
    assert _state(first.user)[0] is True
    assert _state(second.user)[0] is False


def test_admin_reject_and_revoke(admin_client, trusted_artist):
    link = make_link(trusted_artist)
    _admin_action(admin_client, "approve_links", link)
    assert "Rejected 1 link(s)." in _admin_action(admin_client, "reject_links", link)
    link.refresh_from_db()
    assert (link.status, link.verified_by, link.verified_at) == ("rejected", None, None)
    assert _state(trusted_artist) == (False, 1)
    assert "already rejected" in _admin_action(admin_client, "reject_links", link)
    assert "Only pending links" in _admin_action(admin_client, "approve_links", link)


@pytest.mark.parametrize("bulk", [True, False])
def test_admin_delete_of_the_last_verified_link_clears_the_flag(admin_client, trusted_artist, bulk):
    link = make_link(trusted_artist)
    artist_link_services.approve_link(link.pk, by=trusted_artist)
    if bulk:
        _admin_action(admin_client, "delete_selected", link, post="yes")
    else:
        admin_client.post(f"{ADMIN_URL}{link.pk}/delete/", {"post": "yes"})
    assert not ArtistLink.objects.exists()
    assert _state(trusted_artist) == (False, 1)


@pytest.mark.django_db
def test_decisions_on_a_missing_link_are_not_found():
    for decide in (
        lambda: artist_link_services.approve_link(999, by=UserFactory()),
        lambda: artist_link_services.reject_link(999),
        lambda: artist_link_services.delete_link(999),
    ):
        with pytest.raises(RuleViolation) as exc:
            decide()
        assert exc.value.code == "not_found"


@pytest.mark.django_db
def test_staff_without_permission_cannot_review():
    make_link(UserFactory())
    assert _client(UserFactory(is_staff=True)).get(ADMIN_URL).status_code == 403


def _profile(user, client=None):
    return (client or Client()).get(f"/api/users/{user.username}/profile")


@pytest.mark.django_db
def test_public_profile_shows_only_verified_links_without_codes():
    user = UserFactory()
    make_link(user, "good", status="verified", verified_at=timezone.now())
    make_link(user, "waiting")
    make_link(user, "refused", status="rejected")
    for client in (Client(), _client(user)):
        res = _profile(user, client)
        assert res.json()["artist_links"] == [
            {"platform": "x", "handle": "good", "profile_url": "https://x.com/good"}
        ]
        body = res.content.decode()
        for secret in ("senkai-", "waiting", "refused", "verification_code"):
            assert secret not in body


@pytest.mark.django_db
def test_private_profile_hides_links_from_others():
    user = UserFactory(is_private=True)
    make_link(user, status="verified")
    assert _profile(user).status_code == 403
    assert len(_profile(user, _client(user)).json()["artist_links"]) == 1


@pytest.mark.django_db
@pytest.mark.parametrize("missing", ["is_verified_artist", "artist_links"])
def test_profiles_cached_before_these_fields_existed_are_rebuilt(missing):
    user = UserFactory()
    _profile(user)
    key = profile_cache_key(user.username)
    old = cache.get(key)
    del old[missing]
    cache.set(key, old)
    assert missing in _profile(user).json()


@pytest.mark.django_db
def test_cached_profile_follows_every_verification_change(django_capture_on_commit_callbacks):
    user, admin = UserFactory(), UserFactory()
    link = make_link(user)
    other = make_link(user, "other")

    def shown_after(change):
        with django_capture_on_commit_callbacks(execute=True):
            change()
        profile = _profile(user).json()
        return profile["is_verified_artist"], len(profile["artist_links"])

    assert shown_after(lambda: None) == (False, 0)
    assert shown_after(lambda: artist_link_services.approve_link(link.pk, by=admin)) == (True, 1)
    assert shown_after(lambda: artist_link_services.approve_link(other.pk, by=admin)) == (True, 2)
    assert shown_after(lambda: artist_link_services.reject_link(other.pk)) == (True, 1)
    assert shown_after(lambda: artist_link_services.delete_own_link(user, link.pk)) == (False, 0)


@pytest.mark.django_db
def test_user_admin_flag_edit_clears_the_cached_profile(django_capture_on_commit_callbacks):
    user = UserFactory()
    assert _profile(user).json()["is_verified_artist"] is False
    user.is_verified_artist = True

    class Form:
        changed_data = ["is_verified_artist"]

    with django_capture_on_commit_callbacks(execute=True):
        UserAdmin(User, AdminSite()).save_model(None, user, Form(), change=True)
    assert _profile(user).json()["is_verified_artist"] is True


@pytest.mark.django_db
def test_a_reader_that_started_before_an_approval_cannot_cache_the_old_flag(
    django_capture_on_commit_callbacks,
):
    user = UserFactory()
    link = make_link(user)

    def approve_mid_read(user_ids):
        with django_capture_on_commit_callbacks(execute=True):
            artist_link_services.approve_link(link.pk, by=UserFactory())
        return {}

    with patch("apps.users.selectors.champion_summaries_for_users", approve_mid_read):
        _profile(user)  # loaded the user before the approval, stores the profile after it
    assert _profile(user).json()["is_verified_artist"] is True


@pytest.mark.django_db
def test_admin_delete_ignores_a_link_its_owner_just_deleted():
    link = make_link(UserFactory())
    ArtistLink.objects.filter(pk=link.pk).delete()
    ArtistLinkAdmin(ArtistLink, AdminSite()).delete_model(None, link)
