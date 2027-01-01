import pytest

from apps.clans.tests.factories import add_user, leader_of, make_clan


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def leader(clan):
    return leader_of(clan)


@pytest.fixture
def co_leader(clan):
    return add_user(clan, "co_leader")


@pytest.fixture
def officer(clan):
    return add_user(clan, "officer")


@pytest.fixture
def member(clan):
    return add_user(clan)
