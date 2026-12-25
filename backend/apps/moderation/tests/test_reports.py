"""Tests for POST /api/moderation/reports, the trust-weighted hold, and reporter accuracy."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.moderation.models import IntegritySignal, Report
from apps.moderation.queue_services import decide_post, evidence_token
from apps.moderation.services import lock_reporters, record_signal, resolve_signal
from apps.posts.models import Post, PostCategory
from apps.posts.services import delete_post, release_post
from apps.users.models import Follow
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db

URL = "/api/moderation/reports"
SOURCE = "https://www.pixiv.net/artworks/1"


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Fan Art", slug="fan-art")


@pytest.fixture
def post(category):
    return Post.objects.create(author=UserFactory(), category=category, title="Art", caption="x")


def _send(user, post, reason="spam", **fields):
    client = Client()
    client.force_login(user)
    body = {"post_id": str(post.public_id), "reason": reason, **fields}
    return client.post(URL, body, content_type="application/json")


def _report(post, reason="spam", trust_level=1, reporter=None, **fields):
    """A new user (or `reporter`) reports the post; returns the reporter."""
    reporter = reporter or UserFactory(trust_level=trust_level)
    if reason == "stolen_art":
        fields.setdefault("source_url", SOURCE)
    res = _send(reporter, post, reason, **fields)
    assert res.status_code == 201, res.json()
    return reporter


def _error(res):
    return res.status_code, res.json()["code"]


def _decide(post, action):
    signals = IntegritySignal.objects.filter(post=post, status="open")
    seen = [evidence_token(signal) for signal in signals]
    return decide_post(post.pk, action, by=UserFactory(), seen_evidence=seen)


def _counters(user):
    user.refresh_from_db()
    return user.reports_upheld, user.reports_rejected


# --- Recording ---


def test_a_report_is_saved_with_its_signal(post):
    reporter = UserFactory(trust_level=2)
    res = _send(reporter, post, "stolen_art", source_url=f" {SOURCE} ", note=" Traced. ")
    report = Report.objects.get()
    assert (res.status_code, res.json()) == (201, {"id": report.pk})
    assert (report.reporter, report.post) == (reporter, post)
    assert (report.source_url, report.note) == (SOURCE, "Traced.")

    signal = report.signal
    assert (signal.kind, signal.severity, signal.status) == ("report", "high", "open")
    assert (signal.post, signal.subject_user) == (post, post.author)
    assert signal.dedupe_key == "report:stolen_art"
    assert signal.details == {"reason": "stolen_art", "reports": 1, "weight": 1.0}


def test_one_signal_per_reason_holds_the_count_and_weight(post):
    for trust_level in (0, 1, 2):
        _report(post, "spam", trust_level)
    _report(post, "nsfw", 0)
    spam, nsfw = IntegritySignal.objects.order_by("dedupe_key").values_list("details", "severity")[
        ::-1
    ]
    assert spam == ({"reason": "spam", "reports": 3, "weight": 1.5}, "medium")
    assert nsfw == ({"reason": "nsfw", "reports": 1, "weight": 0.0}, "high")


@pytest.mark.parametrize(
    ("reason", "severity"),
    [
        ("stolen_art", "high"),
        ("nsfw", "high"),
        ("undisclosed_ai", "medium"),
        ("politics_religion", "medium"),
        ("harassment", "medium"),
        ("spam", "medium"),
        ("other", "medium"),
    ],
)
def test_severity_by_reason(post, reason, severity):
    _report(post, reason)
    assert IntegritySignal.objects.get().severity == severity


# --- Errors ---


def test_own_post(post):
    assert _error(_send(post.author, post)) == (400, "own_post")


def test_the_same_report_twice_is_a_conflict_but_another_reason_is_not(post):
    reporter = _report(post, "spam")
    assert _error(_send(reporter, post, "spam")) == (409, "already_reported")
    _report(post, "nsfw", reporter=reporter)
    assert Report.objects.count() == 2


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"reason": "stolen_art"}, "source_url_required"),
        ({"reason": "stolen_art", "source_url": "  "}, "source_url_required"),
        ({"reason": "stolen_art", "source_url": "ftp://pixiv.net/1"}, "invalid_source_url"),
        ({"reason": "stolen_art", "source_url": "javascript:alert(1)"}, "invalid_source_url"),
        (
            {"reason": "stolen_art", "source_url": "https://pixiv.net@evil.example/"},
            "invalid_source_url",
        ),
        ({"reason": "stolen_art", "source_url": "https://senkaihub.test/p"}, "invalid_source_url"),
        ({"reason": "spam", "source_url": "https://cdn.media.test/x.webp"}, "invalid_source_url"),
        ({"reason": "spam", "note": "x" * 501}, "note_too_long"),
    ],
)
def test_bad_fields(post, settings, fields, code):
    settings.FRONTEND_URL = "https://senkaihub.test"
    settings.R2_PUBLIC_BASE_URL = "https://media.test"
    assert _error(_send(UserFactory(), post, **fields)) == (400, code)
    assert not Report.objects.exists()
    assert not IntegritySignal.objects.exists()


def test_unknown_reason_is_a_validation_error(post):
    assert _error(_send(UserFactory(), post, "ugly")) == (422, "validation_error")


def test_missing_and_private_posts_are_not_found(post):
    follower, stranger = UserFactory(), UserFactory()
    Follow.objects.create(follower=follower, following=post.author)
    post.author.is_private = True
    post.author.save()
    assert _error(_send(stranger, post)) == (404, "not_found")
    assert _send(follower, post).status_code == 201
    post.delete()
    assert _error(_send(follower, post)) == (404, "not_found")


def test_needs_login_onboarding_and_csrf(post):
    body = {"post_id": str(post.public_id), "reason": "spam"}
    assert Client().post(URL, body, content_type="application/json").status_code == 401
    assert _error(_send(UserFactory(onboarded_at=None), post)) == (403, "onboarding_required")
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(UserFactory())
    assert strict.post(URL, body, content_type="application/json").status_code == 403
    assert not Report.objects.exists()


# --- Quota ---


@pytest.fixture
def make_posts(category):
    def make_posts(count):
        author = UserFactory()
        return [
            Post.objects.create(author=author, category=category, title=f"P{i}", caption="x")
            for i in range(count)
        ]

    return make_posts


def test_daily_quota_per_reporter(make_posts, settings):
    settings.REPORTS_PER_DAY = 2
    first, second, third = make_posts(3)
    reporter = UserFactory()
    _report(first, reporter=reporter)
    # Refused reports don't use up the quota.
    assert _send(reporter, first).status_code == 409
    assert _send(reporter, second, "stolen_art").status_code == 400
    _report(second, reporter=reporter)
    assert _error(_send(reporter, third)) == (429, "too_many_reports")
    _report(third)  # someone else still can


def test_quota_default():
    from django.conf import settings

    assert settings.REPORTS_PER_DAY == 20


def test_quota_falls_back_to_the_database(make_posts, settings, monkeypatch):
    def down(*args, **kwargs):
        raise ConnectionError

    monkeypatch.setattr(cache, "add", down)
    settings.REPORTS_PER_DAY = 2
    first, second, third = make_posts(3)
    reporter = UserFactory()
    _report(first, reporter=reporter)
    _report(second, reporter=reporter)
    assert _error(_send(reporter, third)) == (429, "too_many_reports")
    # Only the last 24 hours count.
    Report.objects.filter(post=first).update(created_at=timezone.now() - timedelta(hours=25))
    _report(third, reporter=reporter)


# --- Auto-hold ---


@pytest.mark.parametrize(
    ("trust_levels", "held"),
    [
        ([2, 2], True),
        ([1, 1, 1, 1], True),
        ([3, 1, 1], True),
        ([0] * 10, False),
        ([2], False),
        ([1, 1, 1], False),
        ([2, 1, 0, 0], False),
    ],
)
def test_weight_decides_the_hold(post, trust_levels, held):
    for i, trust_level in enumerate(trust_levels):
        post.refresh_from_db()
        assert post.apex_status == "eligible"
        _report(post, ["spam", "nsfw"][i % 2], trust_level)  # reasons add up together
    post.refresh_from_db()
    assert post.apex_status == ("held" if held else "eligible")
    assert post.apex_status_reason == ("reports" if held else "")


def test_one_person_cannot_hold_a_post_with_several_reasons(post):
    reporter = UserFactory(trust_level=3)
    for reason in ("spam", "nsfw", "harassment", "other"):
        _report(post, reason, reporter=reporter)
    post.refresh_from_db()
    assert post.apex_status == "eligible"


def test_a_held_post_stays_in_the_feed(post):
    for _ in range(2):
        _report(post, trust_level=2)
    post.refresh_from_db()
    assert post.apex_status == "held"
    items = Client().get("/api/posts/").json()["items"]
    assert [item["public_id"] for item in items] == [str(post.public_id)]


def test_reports_never_touch_an_excluded_post(post):
    Post.objects.filter(pk=post.pk).update(apex_status="excluded", apex_status_reason="admin")
    for _ in range(2):
        _report(post, trust_level=2)
    post.refresh_from_db()
    assert (post.apex_status, post.apex_status_reason) == ("excluded", "admin")


# --- Decisions and reporter accuracy ---


@pytest.mark.parametrize(
    ("action", "counters", "apex_status"),
    [("confirm", (1, 0), "excluded"), ("dismiss", (0, 1), "eligible"), ("hold", (0, 0), "held")],
)
def test_queue_decisions_credit_each_reporter_once(post, action, counters, apex_status):
    reporters = [_report(post, trust_level=2) for _ in range(2)]
    bystander = UserFactory()
    _decide(post, action)
    assert [_counters(user) for user in reporters] == [counters, counters]
    assert _counters(bystander) == (0, 0)
    post.refresh_from_db()
    assert post.apex_status == apex_status

    if action != "hold":
        with pytest.raises(RuleViolation, match="already reviewed"):
            _decide(post, action)
        assert [_counters(user) for user in reporters] == [counters, counters]


def test_reports_for_two_reasons_are_credited_separately(post):
    reporter = _report(post, "spam")
    _report(post, "nsfw", reporter=reporter)
    _decide(post, "confirm")
    assert _counters(reporter) == (2, 0)


def test_resolving_one_signal_directly_credits_only_its_reporters(post):
    spam, nsfw = _report(post, "spam"), _report(post, "nsfw")
    signal = IntegritySignal.objects.get(dedupe_key="report:spam")
    resolve_signal(signal, by=UserFactory(), confirmed=False)
    with pytest.raises(RuleViolation):
        resolve_signal(signal, by=UserFactory(), confirmed=True)
    assert (_counters(spam), _counters(nsfw)) == ((0, 1), (0, 0))


def test_other_kinds_of_signals_credit_nobody(post):
    reporter = _report(post)
    signal = record_signal(kind="nsfw", severity="high", post=post)
    resolve_signal(signal, by=UserFactory(), confirmed=True)
    assert _counters(reporter) == (0, 0)


def test_reports_after_a_decision_open_a_new_signal(post):
    early = [_report(post, trust_level=2) for _ in range(2)]
    _decide(post, "dismiss")
    late = _report(post, trust_level=2)

    post.refresh_from_db()
    assert post.apex_status == "eligible"  # dismissed reports no longer weigh anything
    signals = IntegritySignal.objects.order_by("pk")
    assert [(s.dedupe_key, s.status) for s in signals] == [
        ("report:spam", "dismissed"),
        ("report:spam:2", "open"),
    ]
    assert [s.details["reports"] for s in signals] == [2, 1]

    _decide(post, "confirm")
    assert _counters(late) == (1, 0)
    assert [_counters(user) for user in early] == [(0, 1), (0, 1)]
    _report(post)
    assert IntegritySignal.objects.filter(dedupe_key="report:spam:3", status="open").exists()


def _held_by_two(post, *reasons):
    """Two trusted users hold the post, one per reason; returns them."""
    reporters = [_report(post, reason, trust_level=2) for reason in reasons]
    post.refresh_from_db()
    assert (post.apex_status, post.apex_status_reason) == ("held", "reports")
    return reporters


def _resolve_in_admin(action, **signals):
    client = Client()
    client.force_login(UserFactory(is_staff=True, is_superuser=True))
    ids = IntegritySignal.objects.filter(status="open", **signals).values_list("pk", flat=True)
    data = {"action": action, "_selected_action": list(ids)}
    assert client.post("/admin/moderation/integritysignal/", data).status_code == 302


def _status(post):
    post.refresh_from_db()
    return post.apex_status


def test_dismissing_the_last_report_signal_in_the_admin_releases_the_post(post):
    _held_by_two(post, "spam", "nsfw")
    _resolve_in_admin("dismiss_signals", dedupe_key="report:spam")
    assert _status(post) == "held"  # the other report still needs a decision
    _resolve_in_admin("dismiss_signals")
    assert _status(post) == "eligible"


@pytest.mark.parametrize("confirm_first", [True, False])
def test_a_confirmed_report_keeps_the_hold_when_another_is_dismissed(post, confirm_first):
    _held_by_two(post, "spam", "nsfw")
    steps = [("confirm_signals", "report:spam"), ("dismiss_signals", "report:nsfw")]
    for action, key in steps if confirm_first else reversed(steps):
        _resolve_in_admin(action, dedupe_key=key)
    assert _status(post) == "held"


def test_dismissing_reports_leaves_other_holds_and_exclusions_alone(post):
    for apex_status, reason in (("held", "admin mod"), ("excluded", "reports")):
        _report(post, "spam" if apex_status == "held" else "nsfw")
        Post.objects.filter(pk=post.pk).update(apex_status=apex_status, apex_status_reason=reason)
        _resolve_in_admin("dismiss_signals")
        assert _status(post) == apex_status


def test_dismissing_a_signal_whose_post_is_gone_still_works(post):
    _report(post)
    delete_post(post.author, post.public_id)
    _resolve_in_admin("dismiss_signals")
    assert IntegritySignal.objects.get().status == "dismissed"


def test_a_release_overrules_the_reports_made_before_it(post):
    early = _held_by_two(post, "spam", "spam")
    release_post(post)
    _report(post, trust_level=0)
    assert _status(post) == "eligible"
    _report(post, "nsfw", reporter=early[0])
    _report(post, "nsfw", reporter=early[1])
    assert _status(post) == "eligible"
    # The evidence stays open for admins, and people who hadn't reported yet can hold it again.
    assert IntegritySignal.objects.filter(status="open").count() == 2
    _held_by_two(post, "spam", "nsfw")


def test_dismissed_reporters_cannot_hold_the_post_under_another_reason(post):
    early = _held_by_two(post, "spam", "spam")
    _decide(post, "dismiss")
    for reporter in early:
        _report(post, "nsfw", reporter=reporter)
    assert _status(post) == "eligible"
    signal = IntegritySignal.objects.get(status="open")
    assert signal.details == {"reason": "nsfw", "reports": 2, "weight": 0.0}
    _held_by_two(post, "nsfw", "nsfw")


def test_reporters_are_locked_together_in_id_order(post):
    second, first = UserFactory(), UserFactory()
    for reporter, reason in ((first, "spam"), (second, "nsfw"), (first, "nsfw")):
        _report(post, reason, reporter=reporter)
    assert lock_reporters(IntegritySignal.objects.all()) == sorted([first.pk, second.pk])


def test_a_report_after_the_page_loaded_blocks_the_decision(post):
    first = _report(post)
    seen = [evidence_token(IntegritySignal.objects.get())]
    second = _report(post)
    with pytest.raises(RuleViolation, match="New evidence"):
        decide_post(post.pk, "dismiss", by=UserFactory(), seen_evidence=seen)
    assert (_counters(first), _counters(second)) == ((0, 0), (0, 0))


def test_deleting_the_post_removes_reports_and_keeps_the_signal(post):
    reporter = _report(post)
    delete_post(post.author, post.public_id)
    assert not Report.objects.exists()
    resolve_signal(IntegritySignal.objects.get(), by=UserFactory(), confirmed=True)
    assert _counters(reporter) == (0, 0)


# --- Admin ---


def _staff(*codenames):
    user = UserFactory(is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    client = Client()
    client.force_login(user)
    return client


def test_the_queue_links_to_the_reports_for_staff_who_may_read_them(post):
    _report(post, "stolen_art", note="Traced from pixiv")
    link = f"/admin/moderation/report/?signal__id__exact={IntegritySignal.objects.get().pk}"
    can_read = _staff("view_integritysignal", "view_report")
    assert link in can_read.get("/admin/moderation/queue/").content.decode()
    page = can_read.get(link)
    assert page.status_code == 200
    assert SOURCE in page.content.decode() and "Traced from pixiv" in page.content.decode()

    assert link not in _staff("view_integritysignal").get("/admin/moderation/queue/").text


def test_admins_cannot_write_reports(post):
    _report(post)
    client = Client()
    client.force_login(UserFactory(is_staff=True, is_superuser=True))
    assert client.get("/admin/moderation/report/add/").status_code == 403
    url = f"/admin/moderation/report/{Report.objects.get().pk}/change/"
    client.post(url, {"reason": "other", "note": "changed"})
    assert Report.objects.get().note == ""
    # A reported post can still be deleted from its own admin page.
    page = client.get(f"/admin/posts/post/{post.pk}/delete/")
    assert "doesn't have permission" not in page.content.decode()
    client.post(f"/admin/posts/post/{post.pk}/delete/", {"post": "yes"})
    assert not Post.objects.exists()


@pytest.mark.parametrize(
    ("codenames", "allowed"),
    [(("view_post", "delete_post"), True), (("view_post",), False)],
)
def test_moderators_who_can_delete_posts_can_delete_reported_ones(post, codenames, allowed):
    _report(post)
    client = _staff(*codenames)
    client.post(f"/admin/posts/post/{post.pk}/delete/", {"post": "yes"})
    assert Post.objects.exists() is not allowed
