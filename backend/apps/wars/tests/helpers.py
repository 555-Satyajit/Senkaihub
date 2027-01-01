from datetime import UTC, datetime, timedelta

from django.test import Client

from apps.clans.models import Clan
from apps.clans.tests.factories import add_user, make_clan
from apps.wars.models import War, WarRegistration, WarTheme
from apps.wars.schedule import advance_wars

MONDAY = datetime(2027, 1, 4, tzinfo=UTC)
TUESDAY = MONDAY + timedelta(days=1)
FRIDAY = MONDAY + timedelta(days=4)
SUNDAY = MONDAY + timedelta(days=6)
WEEK = timedelta(days=7)


class Clock:
    """Stands in for timezone.now, so that a test can walk through a war."""

    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def go(self, moment: datetime, *, runs: int = 1) -> None:
        """Jump there and let the task run."""
        self.now = moment
        for _ in range(runs):
            advance_wars()


class WarApi:
    """Calls /api/wars as one user, or signed out when there is none."""

    def __init__(self, user=None):
        self.client = Client()
        if user is not None:
            self.client.force_login(user)

    def get(self, path: str = "current", **params):
        return self.client.get(f"/api/wars/{path}", params)

    def send(self, method: str, path: str, data=None):
        return getattr(self.client, method)(
            f"/api/wars/{path}", data or {}, content_type="application/json"
        )

    def register(self):
        return self.send("post", "current/registration")

    def withdraw(self):
        return self.send("delete", "current/registration")


def big_clan(size: int = 5, **fields) -> Clan:
    """A clan with enough members for a war."""
    clan = make_clan(**fields)
    for _ in range(size - 1):
        add_user(clan)
    clan.refresh_from_db()
    return clan


def enter_clans(war: War, *clans: Clan) -> None:
    for clan in clans:
        WarRegistration.objects.create(war=war, clan=clan)


def opponents(war: War) -> set[frozenset]:
    """Every match as a set of clan ids; a bye has one."""
    return {
        frozenset(pk for pk in pair if pk is not None)
        for pair in war.matches.values_list("clan_a", "clan_b")
    }


def add_themes(count: int = 2) -> list[WarTheme]:
    return [WarTheme.objects.create(title=f"Theme {n}") for n in range(count)]
