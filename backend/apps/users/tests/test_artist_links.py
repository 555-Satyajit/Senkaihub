"""Artist links: URL parsing, ownership rules, admin review and what the public profile shows."""

import pytest
from django.db import IntegrityError, transaction

from apps.users.artist_links import MAX_URL_LENGTH, parse_profile_url
from apps.users.models import ArtistLink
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
