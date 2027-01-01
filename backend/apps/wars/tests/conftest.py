import pytest
from django.utils import timezone

from apps.wars.tests.helpers import MONDAY, Clock, add_themes


@pytest.fixture
def clock(monkeypatch):
    clock = Clock(MONDAY)
    monkeypatch.setattr(timezone, "now", clock)
    return clock


@pytest.fixture
def war(db, clock):
    """This week's war, just opened."""
    from apps.wars.models import War

    add_themes()
    clock.go(MONDAY)
    return War.objects.get()
