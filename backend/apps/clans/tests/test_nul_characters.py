"""Postgres refuses NUL characters, so they must not reach a query. SQLite lets them through:
on it these only check the answer."""

import pytest

from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import leader_of, make_clan

pytestmark = pytest.mark.django_db


def test_in_the_slug():
    assert error(Api().get("%00")) == (404, "clan_not_found")
    assert error(Api().get("a%00b/members")) == (404, "clan_not_found")


def test_in_a_username(client):
    clan = make_clan(slug="alpha")
    api = Api(leader_of(clan))
    assert error(api.delete("alpha/members/%00")) == (404, "member_not_found")
    assert error(api.delete("alpha/bans/a%00b")) == (404, "member_not_found")
    assert error(api.post("alpha/bans", {"username": "a\x00b"})) == (404, "member_not_found")
    assert error(api.post("alpha/transfer", {"username": "a\x00b"})) == (404, "member_not_found")
    assert client.get("/api/users/a%00b/profile").status_code == 404
