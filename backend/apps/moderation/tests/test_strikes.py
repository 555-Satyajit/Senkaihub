"""Strikes: issuing, expiry, the Apex ban, trust, and the admin actions that give them."""

import json
from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.media.models import MediaUpload
from apps.moderation.models import IntegritySignal, Strike
from apps.moderation.queue_services import (
    QueueAction,
    decide_post,
    evidence_token,
    suggested_strike_reason,
)
from apps.moderation.services import lock_reporters, record_signal
from apps.moderation.strike_services import issue_strike, revoke_strike
from apps.posts.apex_selectors import list_gallery
from apps.posts.apex_services import eligible_author_q, is_author_apex_eligible
from apps.posts.models import Post, PostCategory
from apps.users.models import User
from apps.users.services import recompute_trust_levels
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db

QUEUE = "/admin/moderation/queue/"
DAY = timedelta(days=1)


@pytest.fixture
def moderator():
    return UserFactory(username="mod", is_staff=True, is_superuser=True)


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Art", slug="art", is_gallery_eligible=True)


@pytest.fixture
def artist(category):
    """An established author who passes every Apex gate, at trust level 2."""
    joined = timezone.now() - 60 * DAY
    user = UserFactory(date_joined=joined, onboarded_at=joined, shards_earned=50, trust_level=2)
    for number in range(10):
        Post.objects.create(author=user, category=category, title=f"Filler {number}")
    return user


@pytest.fixture
def post(artist, category):
    return Post.objects.create(
        author=artist,
        category=category,
        title="Art",
        image_url="https://media.test/a.webp",
        include_in_gallery=True,
    )


def _report(post, reason="stolen_art", key=""):
    return record_signal(
        kind="report",
        severity="high",
        post=post,
        subject_user=post.author,
        details={"reason": reason},
        dedupe_key=f"report:{reason}{key}",
    )


def _strike(post, by, *signals, reason="stolen_art"):
    tokens = [evidence_token(signal) for signal in signals]
    return decide_post(
        post.pk, QueueAction.STRIKE, by=by, seen_evidence=tokens, strike_reason=reason
    )


def _eligible(user) -> bool:
    user.refresh_from_db()
    in_query = User.objects.filter(eligible_author_q(prefix=""), pk=user.pk).exists()
    assert is_author_apex_eligible(user) == in_query
    return in_query


def _close_to(value, days):
    return abs(value - (timezone.now() + days * DAY)) < timedelta(minutes=1)


# --- Service ---


@pytest.mark.parametrize(
    ("reason", "banned"),
    [("stolen_art", True), ("undisclosed_ai", True), ("nsfw", False), ("other", False)],
)
def test_theft_and_undisclosed_ai_ban_from_the_apex(artist, moderator, reason, banned):
    assert _eligible(artist)
    strike = issue_strike(artist, reason, by=moderator)
    assert (strike.issued_by, strike.signal) == (moderator, None)
    assert _close_to(strike.expires_at, 90)
    assert _eligible(artist) is not banned
    if banned:
        assert _close_to(artist.apex_banned_until, 30)


def test_a_second_strike_extends_the_ban_and_never_shortens_it(artist, moderator):
    User.objects.filter(pk=artist.pk).update(apex_banned_until=timezone.now() + 5 * DAY)
    issue_strike(artist, "stolen_art", by=moderator)
    artist.refresh_from_db()
    assert _close_to(artist.apex_banned_until, 30)
    longer = timezone.now() + 50 * DAY
    User.objects.filter(pk=artist.pk).update(apex_banned_until=longer)
    issue_strike(artist, "stolen_art", by=moderator)
    artist.refresh_from_db()
    assert artist.apex_banned_until == longer


def test_a_ban_ends_by_itself(artist):
    User.objects.filter(pk=artist.pk).update(apex_banned_until=timezone.now())
    assert _eligible(artist)


def test_strikes_lower_trust_until_they_expire_or_are_revoked(artist, moderator):
    first = issue_strike(artist, "other", by=moderator)
    second = issue_strike(artist, "other", by=moderator)
    artist.refresh_from_db()
    assert artist.trust_level == 0
    revoke_strike(first, moderator)
    artist.refresh_from_db()
    assert artist.trust_level == 1
    recompute_trust_levels(now=second.expires_at)
    artist.refresh_from_db()
    assert artist.trust_level == 2


def test_the_third_active_strike_asks_for_one_review(artist, moderator):
    revoke_strike(issue_strike(artist, "other", by=moderator), moderator)
    expired = issue_strike(artist, "other", by=moderator)
    Strike.objects.filter(pk=expired.pk).update(expires_at=timezone.now())
    for _ in range(2):
        issue_strike(artist, "other", by=moderator)
    signals = IntegritySignal.objects.filter(kind="strike_limit")
    assert not signals.exists()
    for _ in range(2):  # the third, and a fourth while the review is still open
        issue_strike(artist, "other", by=moderator)
    signal = signals.get()
    assert (signal.severity, signal.subject_user, signal.post) == ("high", artist, None)
    assert signal.details == {"active_strikes": 3}


def test_revoking_removes_only_the_ban_time_that_strike_added(artist, moderator):
    old = issue_strike(artist, "stolen_art", by=moderator)
    Strike.objects.filter(pk=old.pk).update(created_at=timezone.now() - 10 * DAY)
    new = issue_strike(artist, "undisclosed_ai", by=moderator)
    revoke_strike(new, moderator)
    artist.refresh_from_db()
    assert _close_to(artist.apex_banned_until, 20)
    revoke_strike(old, moderator)
    artist.refresh_from_db()
    assert artist.apex_banned_until is None
    old.refresh_from_db()
    assert old.revoked_by == moderator
    with pytest.raises(RuleViolation) as exc:
        revoke_strike(old, moderator)
    assert exc.value.code == "already_revoked"


def test_striking_a_deleted_user_fails(artist, moderator):
    User.objects.filter(pk=artist.pk).delete()
    with pytest.raises(RuleViolation) as exc:
        issue_strike(artist, "other", by=moderator)
    assert exc.value.code == "not_found"


def test_one_strike_per_signal(post, moderator):
    signal = _report(post)
    issue_strike(post.author, "stolen_art", by=moderator, signal=signal)
    with pytest.raises(RuleViolation) as exc:
        issue_strike(post.author, "stolen_art", by=moderator, signal=signal)
    assert exc.value.code == "already_struck"
    with pytest.raises(IntegrityError), transaction.atomic():
        Strike.objects.create(
            user=post.author, reason="other", signal=signal, expires_at=timezone.now()
        )


# --- Apex enforcement ---


def test_banned_authors_leave_the_gallery_at_once(post, moderator):
    assert [item["title"] for item in list_gallery(viewer=None)["items"]] == ["Art"]
    issue_strike(post.author, "stolen_art", by=moderator)
    assert list_gallery(viewer=None)["items"] == []  # even from the cached first page


def _request(user, method, url, **data):
    client = Client()
    client.force_login(user)
    return getattr(client, method)(url, json.dumps(data), content_type="application/json")


def test_opting_in_while_banned_is_forbidden(settings, artist, category, moderator):
    settings.R2_PUBLIC_BASE_URL = "https://media.test"
    issue_strike(artist, "stolen_art", by=moderator)
    upload = MediaUpload.objects.create(
        owner=artist, kind="post", status="ready", content_type="image/png", result_key="posts/1/a"
    )
    new = {
        "title": "New",
        "category_slug": "art",
        "image_upload_id": str(upload.id),
    }
    res = _request(artist, "post", "/api/posts/", **new, include_in_gallery=True)
    assert (res.status_code, res.json()["code"]) == (403, "apex_banned")
    assert not Post.objects.filter(title="New").exists()
    res = _request(artist, "post", "/api/posts/", **new)
    assert res.status_code == 201

    url = f"/api/posts/{res.json()['public_id']}"
    res = _request(artist, "patch", url, include_in_gallery=True)
    assert (res.status_code, res.json()["code"]) == (403, "apex_banned")
    User.objects.filter(pk=artist.pk).update(apex_banned_until=timezone.now())
    assert _request(artist, "patch", url, include_in_gallery=True).status_code == 200


def test_a_banned_author_can_still_edit_a_post_already_in_the_gallery(post, moderator):
    issue_strike(post.author, "stolen_art", by=moderator)
    url = f"/api/posts/{post.public_id}"
    res = _request(post.author, "patch", url, title="Renamed", include_in_gallery=True)
    assert (res.status_code, res.json()["title"]) == (200, "Renamed")
    assert _request(post.author, "patch", url, include_in_gallery=False).status_code == 200


# --- Confirm + strike ---


def test_confirm_and_strike_does_all_three(post, moderator):
    other, theft = _report(post, "spam"), _report(post)
    _strike(post, moderator, other, theft)
    post.refresh_from_db()
    assert post.apex_status == "excluded"
    assert set(post.integrity_signals.values_list("status", flat=True)) == {"confirmed"}
    strike = Strike.objects.get()
    assert (strike.user, strike.reason, strike.signal) == (post.author, "stolen_art", theft)


def test_a_second_click_gives_no_second_strike(post, moderator):
    signal = _report(post)
    _strike(post, moderator, signal)
    with pytest.raises(RuleViolation) as exc:
        _strike(post, moderator, signal)
    assert exc.value.code == "already_reviewed"
    assert Strike.objects.count() == 1


def test_unseen_evidence_blocks_the_strike(post, moderator):
    seen = _report(post)
    _report(post, "spam")
    with pytest.raises(RuleViolation) as exc:
        _strike(post, moderator, seen)
    assert exc.value.code == "new_evidence"
    assert not Strike.objects.exists()


def test_a_strike_needs_a_valid_reason(post, moderator):
    signal = _report(post)
    with pytest.raises(RuleViolation) as exc:
        _strike(post, moderator, signal, reason="")
    assert exc.value.code == "strike_reason_required"
    signal.refresh_from_db()
    assert signal.status == "open"


@pytest.mark.parametrize(
    ("kinds", "reason"),
    [
        (["shard_anomaly"], "other"),
        (["nsfw", "ai_metadata"], "undisclosed_ai"),
        (["provenance_conflict", "duplicate_image"], "stolen_art"),
    ],
)
def test_the_reason_follows_the_evidence(post, kinds, reason):
    signals = [record_signal(kind=kind, severity="low", post=post) for kind in kinds]
    assert suggested_strike_reason(signals, post) == reason


@pytest.mark.parametrize("provenance", ["ai_generated", "ai_assisted", "repost"])
def test_disclosed_ai_is_no_ground_for_a_strike(client, post, moderator, provenance):
    Post.objects.filter(pk=post.pk).update(provenance=provenance)
    client.force_login(moderator)
    tags = record_signal(kind="ai_metadata", severity="medium", post=post)
    report = _report(post, "undisclosed_ai")
    assert '<option value="" selected>' in client.get(QUEUE).content.decode()
    assert "skipped" in _run(client, "integritysignal", "strike_authors", tags, report)
    post.refresh_from_db()
    assert (post.apex_status, Strike.objects.count()) == ("eligible", 0)
    # Other evidence on the same post still counts.
    theft = _report(post)
    _run(client, "integritysignal", "strike_authors", tags, report, theft)
    assert Strike.objects.get().reason == "stolen_art"


def test_the_author_is_locked_in_id_order_with_the_reporters(post):
    assert lock_reporters([_report(post)], also=[post.author_id]) == [post.author_id]


# --- Admin ---


def _staff(*codenames):
    user = UserFactory(is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    return user


def test_the_queue_button_needs_the_add_strike_permission(client, post, moderator):
    signal = _report(post)
    data = {
        "post_id": post.pk,
        "action": "strike",
        "evidence": evidence_token(signal),
        "strike_reason": "stolen_art",
    }
    client.force_login(_staff("change_integritysignal"))
    assert "Confirm + strike" not in client.get(QUEUE).content.decode()
    assert client.post(QUEUE, data).status_code == 403
    assert not Strike.objects.exists()

    client.force_login(_staff("change_integritysignal", "add_strike"))
    assert '<option value="stolen_art" selected>' in client.get(QUEUE).content.decode()
    for _ in range(2):
        assert client.post(QUEUE, data).status_code == 302
    assert Strike.objects.count() == 1


def test_the_queue_shows_active_strikes_and_users_to_review(client, post, moderator):
    client.force_login(moderator)
    _report(post)
    assert "strike limit" not in client.get(QUEUE).content.decode()
    for _ in range(3):
        issue_strike(post.author, "other", by=moderator)
    page = client.get(QUEUE).content.decode()
    assert "3 active strikes" in page
    assert "1 user reached the strike limit and needs a review" in page


def _run(client, model, action, *rows):
    return client.post(
        reverse(f"admin:moderation_{model}_changelist"),
        {"action": action, "_selected_action": [row.pk for row in rows]},
        follow=True,
    ).content.decode()


def test_the_signal_action_gives_one_strike_per_post(client, post, moderator):
    client.force_login(moderator)
    theft, spam = _report(post), _report(post, "spam")
    orphan = record_signal(kind="nsfw", severity="high", subject_user=post.author)
    page = _run(client, "integritysignal", "strike_authors", theft, orphan)
    assert "It has other open signals" in page
    assert "Skipped signals without a post" in page
    assert not Strike.objects.exists()
    assert "Gave 1 strike(s)" in _run(client, "integritysignal", "strike_authors", theft, spam)
    assert Strike.objects.get().signal == theft
    _run(client, "integritysignal", "strike_authors", theft, spam)
    assert Strike.objects.count() == 1


def test_strikes_can_be_added_and_revoked_but_not_edited(client, artist, moderator):
    client.force_login(moderator)
    add = reverse("admin:moderation_strike_add")
    assert client.post(add, {"user": artist.pk, "reason": "stolen_art"}).status_code == 302
    strike = Strike.objects.get()
    assert strike.issued_by == moderator
    artist.refresh_from_db()
    assert artist.apex_banned_until is not None

    change = reverse("admin:moderation_strike_change", args=[strike.pk])
    assert client.get(change).status_code == 200
    client.post(change, {"reason": "other"})
    strike.refresh_from_db()
    assert strike.reason == "stolen_art"

    assert "Revoked 1 strike(s)" in _run(client, "strike", "revoke_strikes", strike)
    assert "already revoked" in _run(client, "strike", "revoke_strikes", strike)
    artist.refresh_from_db()
    assert artist.apex_banned_until is None


@pytest.mark.parametrize("bulk", [True, False])
def test_deleting_a_strike_lifts_its_ban(client, artist, moderator, bulk):
    client.force_login(moderator)
    strike = issue_strike(artist, "stolen_art", by=moderator)
    if bulk:
        url = reverse("admin:moderation_strike_changelist")
        data = {"action": "delete_selected", "_selected_action": [strike.pk], "post": "yes"}
    else:
        url, data = reverse("admin:moderation_strike_delete", args=[strike.pk]), {"post": "yes"}
    client.post(url, data)
    assert not Strike.objects.exists()
    artist.refresh_from_db()
    assert artist.apex_banned_until is None


def test_a_user_with_strikes_can_be_deleted(client, artist, moderator):
    issue_strike(artist, "other", by=moderator)
    client.force_login(_staff("delete_user", "delete_post"))
    client.post(reverse("admin:users_user_delete", args=[artist.pk]), {"post": "yes"})
    assert not User.objects.filter(pk=artist.pk).exists()
