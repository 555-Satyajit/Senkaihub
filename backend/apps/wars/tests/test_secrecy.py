"""Nobody may find out who drew an entry, or who is winning, before the results are published.

This calls every GET endpoint there is, so a new one is covered without anybody thinking of it.
"""

import json
import re
from uuid import uuid4

import pytest

from apps.clans.tests.factories import add_user, leader_of
from apps.exports.contents import read_everything
from apps.media.tests.images import image_bytes
from apps.notifications.models import Notification
from apps.posts.models import Post
from apps.wars.models import WarDuel, WarEntry, WarVote
from apps.wars.tests.helpers import (
    FRIDAY,
    MONDAY,
    SUNDAY,
    WarApi,
    add_entry,
    add_votes,
    ready_upload,
    voter,
)
from config.api import api as ninja_api

pytestmark = pytest.mark.django_db

TITLE, CAPTION, ARTIST = "Zebrafish Lantern", "Marmalade Tuesday", "Quillon Marsh"


@pytest.fixture
def artist(alpha):
    user = add_user(alpha, username="quillonmarsh", display_name=ARTIST, trust_level=1)
    user.clan_memberships.update(joined_at=MONDAY)  # before registration closed
    return user


@pytest.fixture
def entry(open_war, alpha, beta, artist, fake_r2):
    """Entered like anybody would, next to enough others for three duels."""
    upload = ready_upload(artist)
    fake_r2.objects[upload.result_key] = image_bytes((300, 200), "WEBP")
    response = WarApi(artist).enter(upload, title=TITLE, caption=CAPTION)
    assert response.status_code == 204, response.content
    for clan in (alpha, beta, beta, alpha, beta):
        add_entry(open_war, clan, r2=fake_r2)
    return WarEntry.objects.get(artist=artist)


def _urls(entry):
    """Every GET endpoint, asked about the entry wherever it takes something to ask about."""
    values = {
        "username": [entry.artist.username],
        "public_id": [entry.post.public_id],
        "slug": ["alpha", "beta"],
        "war_id": [entry.war_id],
        "upload_id": [uuid4()],
        "export_id": [uuid4()],
        "code": ["nothing"],
        "vault_id": [1],
        "room_id": [1],
        "series_id": [1],
        "notification_id": list(Notification.objects.values_list("pk", flat=True)) or [1],
    }
    queries = {
        "/api/posts/": ["?clan=alpha", "?category_slug=fan-art", "?author_username=quillonmarsh"],
        "/api/clans/": ["?q=alpha"],
        "/api/posts/apex/gallery": ["?lane=latest", "?category=fan-art"],
        "/api/users/username-availability": ["?username=quillonmarsh"],
        "/api/notifications/": ["?clans=true"],
    }
    for path, methods in ninja_api.get_openapi_schema()["paths"].items():
        if "get" not in methods:
            continue
        names = re.findall(r"{(\w+)}", path)
        assert len(names) <= 2, path
        for value in values[names[0]] if names else [None]:
            url = path
            for name in names:
                url = url.replace(
                    f"{{{name}}}", str(value if name == names[0] else values[name][0])
                )
            for query in ["", *queries.get(path, [])]:
                yield url + query


def _secrets(entry) -> list[str]:
    upload_name = entry.post.image_url.rsplit("/", 1)[-1].removesuffix(".webp")
    found = [TITLE, CAPTION, str(entry.post.public_id), entry.post.image_url, upload_name]
    return found + [str(duel.public_id) for duel in WarDuel.objects.all()]


def _viewers(alpha, beta):
    member = add_user(beta, trust_level=1)
    return {
        "signed out": None,
        "an outsider": voter(trust_level=0),
        "a voter": voter(),
        "the rival's leader": leader_of(beta),
        "a rival": member,
        "a clanmate": add_user(alpha, trust_level=1),
        "an officer": add_user(alpha, "officer", trust_level=1),
    }


def _check(entry, viewers, published):
    for name, viewer in viewers.items():
        client = WarApi(viewer).client
        for url in _urls(entry):
            response = client.get(url)
            text = response.content.decode()
            about = f"{name} at {url}: {text[:300]}"
            assert response.status_code < 500, about
            is_ballot = url.endswith("/ballot")
            for secret in _secrets(entry):
                # A voter needs the id of their duel. Nothing else may be in there.
                if is_ballot and WarDuel.objects.filter(public_id__in=_uuid(secret)).exists():
                    continue
                assert secret not in text, about
            if url.startswith("/api/wars/"):
                # Their name is public, but not that they have an entry.
                assert ARTIST not in text and entry.artist.username not in text, about
                # A leader is told the slots of their own clan's entries.
                assert "votes" not in text, about
                assert url.endswith("/entries") or '"slot"' not in text, about
            if is_ballot:
                for clan_name in ("alpha", "beta"):
                    assert clan_name not in text.lower(), about
    for _, kind, data in published():
        text = json.dumps(data)
        for secret in [*_secrets(entry), ARTIST, entry.artist.username]:
            assert secret not in text, (kind, data)


def _uuid(text: str) -> list[str]:
    return [text] if re.fullmatch(r"[0-9a-f-]{36}", text) else []


def test_no_response_or_event_gives_an_entry_away_before_publishing(
    entry, open_war, alpha, beta, clock, published, django_capture_on_commit_callbacks
):
    viewers = _viewers(alpha, beta)
    with django_capture_on_commit_callbacks(execute=True):
        assert WarApi(leader_of(alpha)).choose(entry).status_code == 204
    _check(entry, viewers, published)
    # Hidden from all of them, yet not from the person who has to choose the lineup.
    shown = WarApi(leader_of(alpha)).client.get(f"/api/posts/{entry.post.public_id}")
    assert shown.status_code == 200

    with django_capture_on_commit_callbacks(execute=True):
        clock.go(FRIDAY)
    entry.refresh_from_db()
    assert entry.slot == 1
    with django_capture_on_commit_callbacks(execute=True):
        duel = WarDuel.objects.get(slot=1)
        assert WarApi(voter()).vote(duel.public_id).status_code == 201
        add_votes(duel, a=12)
    _check(entry, viewers, published)

    with django_capture_on_commit_callbacks(execute=True):
        clock.go(SUNDAY)
    _check(entry, viewers, published)

    with django_capture_on_commit_callbacks(execute=True):
        clock.go(open_war.results_at)
    shown = WarApi().get(f"{open_war.pk}/results").content.decode()
    for text in (TITLE, ARTIST, str(entry.post.public_id)):
        assert text in shown


def test_the_checks_above_would_notice(entry):
    """Their markers are really in what the artist gets."""
    text = json.dumps(WarApi(entry.artist).entries())
    for secret in _secrets(entry):
        assert secret in text
    assert ARTIST in text
    assert Post.objects.get(pk=entry.post_id).audience == "sealed"
    assert not WarVote.objects.exists()


def test_the_data_download_keeps_the_lineup_secret_until_the_results(
    entry, open_war, alpha, clock, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        assert WarApi(leader_of(alpha)).choose(entry).status_code == 204

    def lineups():
        wars = read_everything(entry.artist)["clan_wars"]
        assert [set(e) for e in wars["entries"]] == [
            {"created_at", "war", "season", "clan", "post"}
        ]
        return wars["lineups"]

    for moment in (None, FRIDAY, SUNDAY):
        if moment is not None:
            clock.go(moment)
        assert lineups() == []
    clock.go(open_war.results_at)
    assert [(e["slot"], e["post"]) for e in lineups()] == [(1, entry.post.public_id)]
