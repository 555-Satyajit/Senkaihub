from datetime import timedelta

import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.messages.storage.fallback import FallbackStorage
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.posts.models import Post, PostCategory, PostComment
from apps.users.admin import UserAdmin
from apps.users.models import User
from apps.users.services import recompute_trust_levels
from apps.users.tasks import recompute_trust_levels_task
from apps.users.tests.factories import UserFactory
from apps.users.trust import compute_trust_level

NOW = timezone.now()


def days_ago(days: float):
    return NOW - timedelta(days=days)


def level(**overrides) -> int:
    args = {
        "onboarded_at": days_ago(7),
        "activity": 1,
        "is_verified_artist": False,
        "reports_upheld": 0,
        "reports_rejected": 0,
        "active_strikes": 0,
        "now": NOW,
    }
    return compute_trust_level(**{**args, **overrides})


TL2 = {"onboarded_at": days_ago(30), "activity": 10}


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        # TL0 / TL1 boundaries
        ({"onboarded_at": None}, 0),
        ({"onboarded_at": days_ago(6)}, 0),
        ({"onboarded_at": days_ago(7) + timedelta(seconds=1)}, 0),
        ({"onboarded_at": days_ago(7)}, 1),
        ({"activity": 0}, 0),
        ({"activity": 1}, 1),
        # TL2: age, activity, report rule
        ({**TL2}, 2),
        ({**TL2, "onboarded_at": days_ago(29)}, 1),
        ({**TL2, "activity": 9}, 1),
        ({**TL2, "reports_rejected": 3}, 2),
        ({**TL2, "reports_rejected": 4}, 1),
        ({**TL2, "reports_rejected": 5, "reports_upheld": 5}, 2),
        ({**TL2, "reports_rejected": 6, "reports_upheld": 5}, 1),
        # TL3: verified artists who would be at least TL1
        ({"is_verified_artist": True}, 3),
        ({**TL2, "is_verified_artist": True}, 3),
        ({"is_verified_artist": True, "onboarded_at": days_ago(6)}, 0),
        ({"is_verified_artist": True, "activity": 0}, 0),
        ({"is_verified_artist": True, "onboarded_at": None}, 0),
        # Strikes subtract with a floor of 0
        ({**TL2, "active_strikes": 1}, 1),
        ({"is_verified_artist": True, "active_strikes": 2}, 1),
        ({"active_strikes": 5}, 0),
    ],
)
def test_compute_trust_level(overrides, expected):
    assert level(**overrides) == expected


def test_thresholds_come_from_settings(settings):
    settings.TRUST_TL1_MIN_DAYS = 1
    assert level(onboarded_at=days_ago(1)) == 1
    settings.TRUST_TL2_MIN_ACTIVITY = 2
    settings.TRUST_TL2_MIN_DAYS = 2
    assert level(onboarded_at=days_ago(2), activity=2) == 2


@pytest.fixture
def category(db):
    return PostCategory.objects.create(name="Fan Art", slug="fan-art")


def _active_user(category, *, days: float, posts: int = 0, comments: int = 0, deleted: int = 0):
    user = UserFactory(onboarded_at=days_ago(days))
    for i in range(posts):
        Post.objects.create(author=user, category=category, title=f"p{i}")
    if comments or deleted:
        post = Post.objects.create(author=UserFactory(), category=category, title="host")
        for i in range(comments):
            PostComment.objects.create(post=post, author=user, content=f"c{i}")
        for _ in range(deleted):
            PostComment.objects.create(post=post, author=user, content="", is_deleted=True)
    return user


@pytest.mark.django_db
def test_recompute_counts_posts_and_non_deleted_comments(category):
    tl2 = _active_user(category, days=40, posts=4, comments=6)
    tl1 = _active_user(category, days=40, posts=4, comments=5, deleted=3)
    inactive = _active_user(category, days=40, deleted=2)

    recompute_trust_levels(User.objects.filter(pk__in=[tl2.pk, tl1.pk, inactive.pk]), now=NOW)

    levels = dict(User.objects.values_list("pk", "trust_level"))
    assert (levels[tl2.pk], levels[tl1.pk], levels[inactive.pk]) == (2, 1, 0)


@pytest.mark.django_db
def test_recompute_writes_only_users_whose_level_changed(category):
    up = _active_user(category, days=10, posts=1)
    same = _active_user(category, days=10, posts=1)
    same.trust_level = 1
    same.save(update_fields=["trust_level"])

    assert recompute_trust_levels(now=NOW) == 1

    up.refresh_from_db()
    same.refresh_from_db()
    assert (up.trust_level, up.trust_level_updated_at) == (1, NOW)
    assert (same.trust_level, same.trust_level_updated_at) == (1, None)
    assert recompute_trust_levels(now=NOW) == 0


def _queries_for(batch_size: int) -> int:
    with CaptureQueriesContext(connection) as ctx:
        recompute_trust_levels(now=NOW, batch_size=batch_size)
    return len(ctx.captured_queries)


@pytest.mark.django_db
def test_recompute_runs_a_constant_number_of_queries_per_batch(category):
    for _ in range(6):
        _active_user(category, days=10, posts=1)

    def run(batch_size: int) -> int:
        User.objects.update(trust_level=0)  # every user changes on each run
        return _queries_for(batch_size)

    one, two, three = run(100), run(3), run(2)  # 1, 2 and 3 batches of the same 6 users
    per_batch = two - one
    assert three - two == per_batch
    assert per_batch <= 4  # savepoint, SELECT ... FOR UPDATE, bulk UPDATE, release

    for _ in range(6):
        _active_user(category, days=10, posts=2)
    assert run(100) == one  # 12 users in one batch cost the same as 6


@pytest.mark.django_db
def test_task_recomputes_everyone(category):
    user = _active_user(category, days=10, posts=1)
    assert recompute_trust_levels_task() == 1
    user.refresh_from_db()
    assert user.trust_level == 1


def test_beat_runs_the_trust_task_daily_at_three_utc(settings):
    entry = settings.CELERY_BEAT_SCHEDULE["recompute-trust-levels"]
    assert entry["task"] == "apps.users.tasks.recompute_trust_levels_task"
    assert entry["schedule"].hour == {3}
    assert entry["schedule"].minute == {0}
    assert settings.CELERY_TIMEZONE == "UTC"


@pytest.mark.django_db
def test_trust_level_is_not_exposed_in_the_api(category):
    user = _active_user(category, days=40, posts=10)
    recompute_trust_levels(now=NOW)
    client = Client()
    client.force_login(user)
    for url in ("/api/users/me", f"/api/users/{user.username}/profile", "/api/posts/"):
        res = client.get(url)
        assert res.status_code == 200, url
        body = res.content.decode()
        for field in ("trust_level", "is_verified_artist", "reports_upheld", "reports_rejected"):
            assert field not in body, (url, field)


@pytest.mark.django_db
def test_admin_action_and_verified_artist_edit_recompute(category):
    admin_user = UserFactory(is_staff=True, is_superuser=True)
    user = _active_user(category, days=10, posts=1)
    request = RequestFactory().post("/admin/")
    request.user = admin_user
    request.session = {}
    request._messages = FallbackStorage(request)
    model_admin = UserAdmin(User, AdminSite())

    model_admin.recompute_trust_level(request, User.objects.filter(pk=user.pk))
    user.refresh_from_db()
    assert user.trust_level == 1
    assert "trust_level" in model_admin.readonly_fields
    assert "is_verified_artist" not in model_admin.readonly_fields

    user.is_verified_artist = True

    class Form:
        changed_data = ["is_verified_artist"]

    model_admin.save_model(request, user, Form(), change=True)
    user.refresh_from_db()
    assert user.trust_level == 3


@pytest.mark.django_db
def test_admin_edit_does_not_undo_a_concurrent_trust_update(category):
    user = _active_user(category, days=40, posts=10)
    stale = User.objects.get(pk=user.pk)  # the admin form loads trust 0...
    recompute_trust_levels(now=NOW)  # ...the nightly task writes TL2...
    stale.first_name = "Renamed"
    request = RequestFactory().post("/admin/")
    request.user = UserFactory(is_staff=True, is_superuser=True)

    class Form:
        changed_data = ["first_name"]

    UserAdmin(User, AdminSite()).save_model(request, stale, Form(), change=True)

    user.refresh_from_db()
    assert (user.first_name, user.trust_level) == ("Renamed", 2)
    assert user.trust_level_updated_at == NOW
