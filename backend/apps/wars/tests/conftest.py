import pytest
from django.utils import timezone

from apps.wars.models import War
from apps.wars.tests.helpers import (
    MONDAY,
    TUESDAY,
    Clock,
    add_themes,
    big_clan,
    drawing_category,
    enter_clans,
)


@pytest.fixture
def clock(monkeypatch):
    clock = Clock(MONDAY)
    monkeypatch.setattr(timezone, "now", clock)
    return clock


@pytest.fixture
def war(db, clock):
    """This week's war, just opened."""
    add_themes()
    clock.go(MONDAY)
    return War.objects.get()


@pytest.fixture
def alpha(db, clock):
    return big_clan(slug="alpha", name="Alpha Crew")


@pytest.fixture
def beta(db, clock):
    return big_clan(slug="beta", name="Beta Crew")


@pytest.fixture
def open_war(war, clock, alpha, beta, fake_r2):
    """Alpha against Beta, taking entries."""
    drawing_category()
    enter_clans(war, alpha, beta)
    clock.go(TUESDAY)
    war.refresh_from_db()
    return war
