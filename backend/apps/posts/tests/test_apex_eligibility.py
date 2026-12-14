"""Tests for Apex settings and author eligibility service."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.posts.apex_services import eligible_author_q, is_author_apex_eligible
from apps.posts.models import Post, PostCategory

User = get_user_model()


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex thresholds so local .env overrides cannot break baseline tests."""
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10


def _make_user(
    username: str,
    *,
    age_days: int,
    shards_earned: int,
    is_private: bool = False,
    is_active: bool = True,
    now=None,
):
    now = now or timezone.now()
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="pw",
        date_joined=now - timedelta(days=age_days),
        shards_earned=shards_earned,
        is_private=is_private,
        is_active=is_active,
    )


@pytest.mark.django_db
def test_account_age_gate():
    now = timezone.now()
    too_young = _make_user("young_u", age_days=6, shards_earned=50, now=now)
    eligible = _make_user("old_enough_u", age_days=8, shards_earned=10, now=now)
    boundary = _make_user("boundary_u", age_days=7, shards_earned=10, now=now)

    assert is_author_apex_eligible(too_young, now=now) is False
    assert is_author_apex_eligible(eligible, now=now) is True
    assert is_author_apex_eligible(boundary, now=now) is True


@pytest.mark.django_db
def test_shards_earned_gate():
    now = timezone.now()
    too_few = _make_user("nine_shards", age_days=30, shards_earned=9, now=now)
    enough = _make_user("ten_shards", age_days=30, shards_earned=10, now=now)

    assert is_author_apex_eligible(too_few, now=now) is False
    assert is_author_apex_eligible(enough, now=now) is True


@pytest.mark.django_db
def test_private_and_inactive_accounts_are_ineligible():
    now = timezone.now()
    private_user = _make_user("priv_u", age_days=60, shards_earned=100, is_private=True, now=now)
    inactive_user = _make_user("inact_u", age_days=60, shards_earned=100, is_active=False, now=now)

    assert is_author_apex_eligible(private_user, now=now) is False
    assert is_author_apex_eligible(inactive_user, now=now) is False


@pytest.mark.django_db
def test_queryset_and_python_helper_agree():
    now = timezone.now()
    category = PostCategory.objects.create(name="Art", slug="art-elig-test")
    all_users = [
        _make_user("elig_ok", age_days=8, shards_earned=10, now=now),
        _make_user("elig_young", age_days=6, shards_earned=50, now=now),
        _make_user("elig_low_shards", age_days=30, shards_earned=9, now=now),
        _make_user("elig_private", age_days=30, shards_earned=50, is_private=True, now=now),
        _make_user("elig_inactive", age_days=30, shards_earned=50, is_active=False, now=now),
    ]
    posts = [Post.objects.create(author=u, category=category, title=u.username) for u in all_users]

    expected_user_ids = {u.id for u in all_users if is_author_apex_eligible(u, now=now)}
    assert expected_user_ids == {all_users[0].id}

    qs_user_ids = set(
        User.objects.filter(pk__in=[u.id for u in all_users])
        .filter(eligible_author_q(now=now, prefix=""))
        .values_list("id", flat=True)
    )
    qs_post_author_ids = set(
        Post.objects.filter(pk__in=[p.id for p in posts])
        .filter(eligible_author_q(now=now))
        .values_list("author_id", flat=True)
    )

    assert qs_user_ids == expected_user_ids
    assert qs_post_author_ids == expected_user_ids


@pytest.mark.django_db
def test_settings_override_changes_eligibility(settings):
    now = timezone.now()
    user = _make_user("override_u", age_days=30, shards_earned=5, now=now)

    assert is_author_apex_eligible(user, now=now) is False
    assert (
        not User.objects.filter(pk=user.pk).filter(eligible_author_q(now=now, prefix="")).exists()
    )

    settings.APEX_MIN_SHARDS_EARNED = 5
    assert is_author_apex_eligible(user, now=now) is True
    assert User.objects.filter(pk=user.pk).filter(eligible_author_q(now=now, prefix="")).exists()

    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 45
    assert is_author_apex_eligible(user, now=now) is False
    assert (
        not User.objects.filter(pk=user.pk).filter(eligible_author_q(now=now, prefix="")).exists()
    )
