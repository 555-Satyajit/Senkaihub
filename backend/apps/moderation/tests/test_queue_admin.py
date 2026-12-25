"""Tests for the admin integrity queue at /admin/moderation/queue/."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.contrib.messages import get_messages
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.moderation.models import IntegritySignal
from apps.moderation.services import record_signal
from apps.moderation.signals import integrity_signal_resolved
from apps.posts.models import Post, PostCategory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

URL = "/admin/moderation/queue/"
IMAGE = "https://media.test/posts/1/a.webp"


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Fan Art", slug="fan-art")


@pytest.fixture
def make_post(category):
    def make_post(title="Art", *severities, kind="report", hours_ago=0, **fields):
        post = Post.objects.create(
            author=UserFactory(trust_level=2),
            category=category,
            title=title,
            image_url=IMAGE,
            **fields,
        )
        for severity in severities:
            signal = record_signal(
                kind=kind, severity=severity, post=post, details={"reason": f"why-{title}"}
            )
            IntegritySignal.objects.filter(pk=signal.pk).update(
                created_at=timezone.now() - timedelta(hours=hours_ago)
            )
        return post

    return make_post


def _staff(*codenames):
    user = UserFactory(is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    client = Client()
    client.force_login(user)
    client.user = user
    return client


@pytest.fixture
def moderator():
    return _staff("change_integritysignal")


def _titles(client, **params):
    response = client.get(URL, params)
    assert response.status_code == 200
    return [row["post"].title for row in response.context["rows"]]


def _open_evidence(post):
    return [signal.evidence_token for signal in post.integrity_signals.filter(status="open")]


def _decide(client, post, action, note="", evidence=None, url=URL):
    seen = _open_evidence(post) if evidence is None else evidence
    data = {"post_id": post.pk, "action": action, "note": note, "evidence": seen}
    response = client.post(url, data)
    # Only the newest: earlier messages stay queued until a page shows them.
    return response, [str(m) for m in get_messages(response.wsgi_request)][-1:]


def test_orders_by_highest_severity_then_oldest_signal(moderator, make_post):
    make_post("low", "low", hours_ago=99)
    make_post("high new", "high", hours_ago=1)
    make_post("high old", "low", "high", hours_ago=5)
    make_post("medium", "medium", hours_ago=50)
    make_post("no signals")
    resolved = make_post("resolved", "high")
    resolved.integrity_signals.update(status="dismissed")
    assert _titles(moderator) == ["high old", "high new", "medium", "low"]


def test_resolved_signals_do_not_affect_the_order(moderator, make_post):
    was_high = make_post("was high", "high", "low", hours_ago=9)
    was_high.integrity_signals.filter(severity="high").update(status="dismissed")
    make_post("medium", "medium")
    assert _titles(moderator) == ["medium", "was high"]


def test_filters_match_one_signal_and_rows_still_show_all_evidence(moderator, make_post):
    mixed = make_post("mixed", "high", kind="nsfw")
    record_signal(kind="report", severity="low", post=mixed)
    make_post("held report", "medium", kind="report", apex_status="held")

    assert _titles(moderator, kind="report") == ["mixed", "held report"]
    assert _titles(moderator, kind="report", severity="high") == []
    assert _titles(moderator, severity="medium") == ["held report"]
    assert _titles(moderator, apex_status="held") == ["held report"]
    assert _titles(moderator, kind="bogus") == ["mixed", "held report"]
    response = moderator.get(URL, {"kind": "nsfw"})
    assert len(response.context["rows"][0]["post"].open_signals) == 2


def test_a_row_shows_the_evidence(moderator, make_post):
    post = make_post("<b>Art</b>", "high", kind="nsfw", provenance="repost")
    html = moderator.get(URL).content.decode()
    assert "&lt;b&gt;Art&lt;/b&gt;" in html and "<b>Art</b>" not in html
    assert f"@{post.author.username}" in html
    assert "trust level 2" in html
    assert post.get_apex_status_display() in html and post.get_provenance_display() in html
    assert "reason: why-" in html
    assert "saucenao.com" in html and IMAGE in html


@pytest.mark.parametrize(
    ("action", "apex_status", "signal_status", "events"),
    [
        ("dismiss", "eligible", "dismissed", 2),
        ("confirm", "excluded", "confirmed", 2),
        ("hold", "held", "open", 0),
    ],
)
@pytest.mark.parametrize("start", ["eligible", "held"])
def test_each_action(moderator, make_post, start, action, apex_status, signal_status, events):
    post = make_post("Art", "high", "low", apex_status=start)
    received = []

    def receiver(sender, integrity_signal, **kwargs):
        received.append(integrity_signal.status)

    integrity_signal_resolved.connect(receiver)
    try:
        response, _ = _decide(moderator, post, action, note="checked")
    finally:
        integrity_signal_resolved.disconnect(receiver)

    assert response.status_code == 302
    post.refresh_from_db()
    assert post.apex_status == apex_status
    signals = list(post.integrity_signals.all())
    assert [(s.status, s.resolution_note) for s in signals] == [(signal_status, "checked")] * 2
    assert received == [signal_status] * events
    if action != "hold":
        assert all(s.resolved_by == moderator.user and s.resolved_at for s in signals)
    assert _titles(moderator) == (["Art"] if action == "hold" else [])


def test_the_reason_names_the_admin_and_an_empty_note_keeps_the_earlier_one(moderator, make_post):
    post = make_post("Art", "high")
    _decide(moderator, post, "hold", note="asked the artist")
    post.refresh_from_db()
    assert post.apex_status_reason == f"admin {moderator.user.username}: asked the artist"
    _decide(moderator, post, "confirm")
    assert post.integrity_signals.get().resolution_note == "asked the artist"


def test_dismissing_never_un_excludes_a_post(moderator, make_post):
    post = make_post("Art", "high", apex_status="excluded")
    _, [message] = _decide(moderator, post, "dismiss")
    assert message == 'Dismissed 1 signal(s). "Art" is now excluded.'


def test_evidence_that_arrived_after_the_page_loaded_blocks_the_decision(moderator, make_post):
    post = make_post("Art", "low")
    seen = _open_evidence(post)
    record_signal(kind="nsfw", severity="high", post=post)
    _, [message] = _decide(moderator, post, "dismiss", evidence=seen)
    assert "New evidence" in message
    assert len(_open_evidence(post)) == 2


def test_evidence_merged_into_a_known_signal_blocks_the_decision(moderator, make_post):
    post = make_post("Art")
    first = {"kind": "ai_metadata", "severity": "low", "post": post, "dedupe_key": "ai"}
    record_signal(**first, details={"tag": "a"})
    seen = _open_evidence(post)
    record_signal(**first, details={"tag": "b"})
    _, [message] = _decide(moderator, post, "dismiss", evidence=seen)
    assert "New evidence" in message
    assert len(_open_evidence(post)) == 1

    _decide(moderator, post, "dismiss")
    assert _open_evidence(post) == []


def test_stale_and_invalid_submissions_change_nothing(moderator, make_post):
    post = make_post("Art", "high")
    ids = _open_evidence(post)
    for kwargs in ({"action": "ban"}, {"action": "confirm", "note": "x" * 501}):
        _, [message] = _decide(moderator, post, evidence=ids, **kwargs)
        assert message.startswith("Nothing was changed.")
    assert _open_evidence(post) == ids

    _decide(moderator, post, "confirm")
    _, [message] = _decide(moderator, post, "dismiss", evidence=ids)
    assert message == "Another admin already reviewed that post."
    post_pk = post.pk
    post.delete()
    post.pk = post_pk
    _, [message] = _decide(moderator, post, "dismiss", evidence=ids)
    assert message == "That post was deleted."


def test_a_failing_receiver_undoes_the_whole_decision(moderator, make_post):
    post = make_post("Art", "high", "low")
    calls = []

    def fails_second_time(sender, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("strike failed")

    integrity_signal_resolved.connect(fails_second_time)
    try:
        with pytest.raises(RuntimeError):
            _decide(moderator, post, "confirm")
    finally:
        integrity_signal_resolved.disconnect(fails_second_time)
    post.refresh_from_db()
    assert post.apex_status == "eligible"
    assert len(_open_evidence(post)) == 2


def test_permissions(make_post):
    post = make_post("Art", "high")
    anonymous, user, staff = Client(), Client(), _staff()
    user.force_login(UserFactory())
    viewer = _staff("view_integritysignal")

    for client in (anonymous, user):
        for response in (client.get(URL), _decide(client, post, "confirm")[0]):
            assert response.status_code == 302
            assert response.url.startswith("/admin/login/")
    assert staff.get(URL).status_code == 403
    assert _decide(staff, post, "confirm")[0].status_code == 403
    page = viewer.get(URL)
    assert page.status_code == 200 and 'name="action"' not in page.content.decode()
    assert _decide(viewer, post, "confirm")[0].status_code == 403
    assert len(_open_evidence(post)) == 1


def test_actions_need_a_csrf_token(moderator, make_post):
    post = make_post("Art", "high")
    client = Client(enforce_csrf_checks=True)
    client.force_login(moderator.user)
    assert _decide(client, post, "confirm")[0].status_code == 403
    assert len(_open_evidence(post)) == 1


def test_paginates_at_25_and_keeps_filters(moderator, make_post):
    posts = [make_post(f"p{i}", "low", hours_ago=100 - i) for i in range(26)]
    assert len(_titles(moderator)) == 25
    assert _titles(moderator, page=2) == ["p25"]
    html = moderator.get(URL, {"severity": "low"}).content.decode()
    assert "?severity=low&amp;page=2" in html
    response, _ = _decide(moderator, posts[25], "dismiss", url=f"{URL}?severity=low&page=2")
    assert response.url == f"{URL}?severity=low&page=2"


def test_query_count_does_not_grow_with_the_page(
    moderator, make_post, django_assert_max_num_queries
):
    make_post("first", "high")
    moderator.get(URL)
    with CaptureQueriesContext(connection) as one_row:
        moderator.get(URL)
    for i in range(24):
        make_post(f"p{i}", "low", "medium")
    with django_assert_max_num_queries(len(one_row)):
        assert len(_titles(moderator)) == 25
