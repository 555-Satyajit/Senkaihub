"""The SauceNAO check on Hall of Fame finalists (#64). No test reaches the network."""

import logging

import httpx
import pytest
from celery.exceptions import Retry
from django.core.cache import cache

from apps.moderation import finalist_checks, saucenao
from apps.moderation.models import IntegritySignal
from apps.moderation.queue_services import decide_signal
from apps.moderation.report_services import HOLD_REASON
from apps.moderation.services import record_signal
from apps.moderation.tasks import check_hof_finalists_task, check_reverse_image_task
from apps.posts.models import HallOfFameEntry, Post, PostCategory
from apps.posts.services import hold_post
from apps.users.models import ArtistLink
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

KEY = "sauce-secret-key"
IMAGE = "https://media.test/posts/1/a.webp"


def result(similarity=92, **data):
    return {"header": {"similarity": str(similarity)}, "data": data}


def pixiv(member_id, similarity=92):
    return result(
        similarity, ext_urls=["https://www.pixiv.net/artworks/9"], member_id=member_id, title="x"
    )


def danbooru(source="", creator="someone", similarity=92):
    urls = ["https://danbooru.donmai.us/post/show/1"]
    return result(similarity, ext_urls=urls, creator=creator, source=source)


@pytest.fixture
def api(monkeypatch, settings):
    """Answers searches with `api.results`; `api.requests` holds what was sent."""
    settings.SAUCENAO_API_KEY = KEY

    class Api:
        results, header, status, requests = [], {"status": 0, "long_remaining": 50}, 200, []

        def handle(self, request):
            self.requests.append(request)
            return httpx.Response(
                self.status, json={"header": self.header, "results": self.results}
            )

    fake = Api()
    fake.requests = []
    transport = httpx.MockTransport(fake.handle)
    monkeypatch.setattr(saucenao, "_client", lambda: httpx.Client(transport=transport))
    return fake


@pytest.fixture
def make_post():
    category = PostCategory.objects.create(name="Art", slug="art")

    def make_post(rank=1, scope="all", **author):
        post = Post.objects.create(
            author=UserFactory(**author), category=category, title="Art", image_url=IMAGE
        )
        enter(post, rank, scope)
        return post

    return make_post


def enter(post, rank=1, scope="all", period=("weekly", "2026-W20")):
    HallOfFameEntry.objects.create(
        period_type=period[0],
        period_key=period[1],
        scope=scope,
        rank=rank,
        post=post,
        author=post.author,
        score=1,
        status=HallOfFameEntry.Status.PROVISIONAL,
    )


def verify(post, platform, handle, status="verified"):
    ArtistLink.objects.create(
        user=post.author, platform=platform, handle=handle, profile_url="x", status=status
    )


def outcome(post):
    """(signal severity or None, apex status)"""
    post.refresh_from_db()
    signal = IntegritySignal.objects.filter(post=post).first()
    return signal and signal.severity, post.apex_status


def test_another_artists_pixiv_is_signalled_and_held(api, make_post):
    post = make_post()
    api.results = [pixiv(555)]
    check_hof_finalists_task()
    assert outcome(post) == ("high", "held")
    details = IntegritySignal.objects.get().details
    assert (details["account"], details["similarity"]) == ("pixiv:555", 92)
    assert details["author_has_verified_links"] is False
    assert KEY not in str(details)
    sent = api.requests[0].url.params
    assert (sent["url"], sent["output_type"], sent["api_key"]) == (IMAGE, "2", KEY)


@pytest.mark.parametrize(
    ("results", "expected"),
    [
        ([pixiv(777)], (None, "eligible")),  # the author's own Pixiv
        ([danbooru(source="https://twitter.com/Mika_Art/status/1")], (None, "eligible")),
        ([danbooru(creator="mika_art")], (None, "eligible")),
        ([danbooru(), pixiv(777)], (None, "eligible")),  # a repost of the author's work
        ([pixiv(555, similarity=70)], (None, "eligible")),
        ([danbooru()], ("medium", "eligible")),  # nobody knows whose it is
        ([danbooru(source="https://x.com/other/status/1")], ("high", "held")),
        ([pixiv(555), pixiv(777)], ("medium", "eligible")),  # both the author's and another's
    ],
)
def test_who_the_match_belongs_to(api, make_post, results, expected):
    post = make_post()
    verify(post, "pixiv", "777")
    verify(post, "x", "mika_art")
    api.results = results
    check_hof_finalists_task()
    assert outcome(post) == expected


def test_only_verified_links_count(api, make_post):
    post = make_post()
    verify(post, "pixiv", "777", status="pending")
    api.results = [pixiv(777)]
    check_hof_finalists_task()
    assert outcome(post) == ("high", "held")


def test_a_post_is_searched_once_for_all_scopes_periods_and_runs(api, make_post):
    post = make_post()
    enter(post, scope="art")
    enter(post, period=("monthly", "2026-05"))
    check_hof_finalists_task()
    check_hof_finalists_task()
    assert len(api.requests) == 1


def test_dismissed_evidence_does_not_hold_again(api, make_post):
    post = make_post()
    api.results = [pixiv(555)]
    check_hof_finalists_task()
    decide_signal(IntegritySignal.objects.get(), by=UserFactory(), confirmed=False)
    assert outcome(post) == ("high", "eligible")
    cache.clear()  # the 30 days are over
    check_hof_finalists_task()
    assert len(api.requests) == 2
    assert outcome(post) == ("high", "eligible")
    assert IntegritySignal.objects.get().status == "dismissed"


def test_no_key_or_no_budget_means_no_search(api, make_post, settings):
    first, second = make_post(), make_post(rank=2)
    settings.SAUCENAO_API_KEY = ""
    check_hof_finalists_task()
    saucenao.check_reverse_image(first.id)
    assert api.requests == []
    settings.SAUCENAO_API_KEY = KEY
    settings.SAUCENAO_DAILY_LIMIT = 1
    check_hof_finalists_task()
    assert len(api.requests) == 1
    assert not saucenao.was_checked(second.id)  # its turn comes with the next budget


def test_their_own_counter_ends_the_budget(api, make_post):
    make_post(), make_post(rank=2)
    api.header = {"status": 0, "long_remaining": 0}
    check_hof_finalists_task()
    assert len(api.requests) == 1


def test_private_authors_and_published_winners_are_not_sent(api, make_post):
    make_post(is_private=True)
    published = make_post(rank=2)
    HallOfFameEntry.objects.filter(post=published).update(status="published")
    check_hof_finalists_task()
    saucenao.check_reverse_image(published.id)
    assert api.requests == []


def test_rate_limits_are_retried(api, make_post, monkeypatch):
    post = make_post()
    api.status = 429
    monkeypatch.setattr(check_reverse_image_task, "retry", lambda **kwargs: Retry(str(kwargs)))
    with pytest.raises(Retry, match="60"):
        check_reverse_image_task(post.id)
    assert not saucenao.was_checked(post.id)
    assert cache.get(saucenao.BUDGET_KEY) == 0  # a refused search costs nothing
    assert outcome(post) == (None, "eligible")


def test_searches_keep_their_distance_across_runs(api, make_post, settings):
    settings.SAUCENAO_MIN_INTERVAL_SECONDS = 8
    first, second = make_post(), make_post(rank=2)
    saucenao.check_reverse_image(first.id)
    with pytest.raises(saucenao.RateLimited):
        saucenao.check_reverse_image(second.id)
    assert len(api.requests) == cache.get(saucenao.BUDGET_KEY) == 1
    cache.delete(saucenao.SLOT_KEY)  # eight seconds later
    saucenao.check_reverse_image(second.id)
    assert len(api.requests) == 2


def test_best_ranks_are_searched_first_across_periods(api, make_post):
    monthly_first, monthly_second = make_post(), make_post(rank=2)
    HallOfFameEntry.objects.update(period_type="monthly", period_key="2026-05")
    weekly_first = make_post()
    assert finalist_checks.posts_to_search() == [
        monthly_first.id,
        weekly_first.id,
        monthly_second.id,
    ]


@pytest.mark.parametrize("detector_first", [True, False])
def test_dismissed_reports_do_not_release_a_stolen_image(api, make_post, detector_first):
    post, admin = make_post(), UserFactory()
    report = record_signal(kind="report", severity="medium", post=post, dedupe_key="report:x")
    hold_post(post, HOLD_REASON)
    api.results = [pixiv(555)]
    check_hof_finalists_task()
    match = IntegritySignal.objects.get(kind="reverse_image_match")
    order = [match, report] if detector_first else [report, match]
    decide_signal(order[0], by=admin, confirmed=False)
    post.refresh_from_db()
    assert (post.apex_status, post.apex_status_reason) == ("held", HOLD_REASON)
    decide_signal(order[1], by=admin, confirmed=False)
    post.refresh_from_db()
    assert post.apex_status == "eligible"


def test_a_confirmed_match_outlives_dismissed_reports(api, make_post):
    post, admin = make_post(), UserFactory()
    report = record_signal(kind="report", severity="medium", post=post, dedupe_key="report:x")
    hold_post(post, HOLD_REASON)
    api.results = [pixiv(555)]
    check_hof_finalists_task()
    match = IntegritySignal.objects.get(kind="reverse_image_match")
    decide_signal(match, by=admin, confirmed=True)
    decide_signal(report, by=admin, confirmed=False)
    post.refresh_from_db()
    assert post.apex_status == "held"


@pytest.mark.parametrize("holds", [True, False])
def test_dismissed_reports_and_an_open_anomaly(make_post, holds):
    post = make_post()
    report = record_signal(kind="report", severity="medium", post=post, dedupe_key="report:x")
    record_signal(kind="shard_anomaly", severity="medium", post=post, details={"holds": holds})
    hold_post(post, HOLD_REASON)
    decide_signal(report, by=UserFactory(), confirmed=False)
    post.refresh_from_db()
    assert post.apex_status == ("held" if holds else "eligible")


@pytest.mark.parametrize("failure", ["http", "network", "status", "shape"])
def test_failures_hold_nothing_and_never_log_the_key(api, make_post, monkeypatch, caplog, failure):
    post = make_post()
    if failure == "http":
        api.status = 500
    elif failure == "status":
        api.header = {"status": -2}
    elif failure == "shape":
        api.results = [{"header": {}, "data": {}}]
    else:

        def broken(request):
            raise httpx.ConnectError(f"cannot reach {request.url}", request=request)

        client = httpx.Client(transport=httpx.MockTransport(broken))
        monkeypatch.setattr(saucenao, "_client", lambda: client)
    with caplog.at_level(logging.WARNING):
        check_hof_finalists_task()
    assert outcome(post) == (None, "eligible")
    assert "SauceNAO search" in caplog.text
    assert KEY not in caplog.text


def test_httpx_request_log_is_off(settings):
    # At INFO it prints the whole URL, API key included.
    assert settings.LOGGING["loggers"]["httpx"]["level"] == "WARNING"


def test_only_a_finished_search_is_remembered_for_long(api, make_post, monkeypatch):
    kept = {}
    real_set = cache.set
    monkeypatch.setattr(
        cache, "set", lambda key, *args, **kw: kept.update({key: kw}) or real_set(key, *args, **kw)
    )
    post = make_post()
    monkeypatch.setattr(saucenao, "_record", lambda *args, **kw: 1 / 0)
    api.results = [pixiv(555)]
    with pytest.raises(ZeroDivisionError):
        saucenao.check_reverse_image(post.id)
    assert kept == {}
    cache.clear()
    api.results = []
    saucenao.check_reverse_image(post.id)
    assert kept[f"integrity:saucenao:post:{post.id}"]["timeout"] == saucenao.CHECKED_TTL
