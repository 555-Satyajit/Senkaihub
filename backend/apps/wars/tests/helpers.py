from datetime import UTC, datetime, timedelta

from django.test import Client

from apps.clans.models import Clan
from apps.clans.tests.factories import add_user, make_clan
from apps.flags.models import FeatureFlag
from apps.flags.services import invalidate_flags_cache
from apps.media.models import MediaUpload
from apps.media.tests.images import image_bytes
from apps.posts.models import Post, PostCategory
from apps.users.tests.factories import UserFactory
from apps.wars.models import War, WarDuel, WarEntry, WarRegistration, WarTheme, WarVote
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

    def enter(self, upload, **fields):
        data = {
            "title": "Art",
            "category_slug": "fan-art",
            "image_upload_id": str(upload.pk),
            **fields,
        }
        return self.send("post", "current/entries", data)

    def take_back(self):
        return self.send("delete", "current/entries/mine")

    def entries(self):
        return self.get("current/entries").json()

    def choose(self, *entries):
        ids = [getattr(entry, "pk", entry) for entry in entries]
        return self.send("put", "current/lineup", {"entry_ids": ids})

    def ballot(self, *skip):
        return self.get("current/ballot", **({"skip": ",".join(skip)} if skip else {}))

    def vote(self, duel_id, choice="left"):
        return self.send("post", f"duels/{duel_id}/vote", {"choice": choice})


def drawing_category() -> PostCategory:
    return PostCategory.objects.get_or_create(
        slug="fan-art", defaults={"name": "Fan Art", "is_war_eligible": True}
    )[0]


def ready_upload(owner, **fields) -> MediaUpload:
    upload = MediaUpload(owner=owner, kind="post", content_type="image/png", status="ready")
    upload.result_key = f"posts/{owner.pk}/{upload.pk.hex}.webp"
    upload.thumb_key = f"posts/{owner.pk}/{upload.pk.hex}_thumb.webp"
    for name, value in fields.items():
        setattr(upload, name, value)
    upload.save()
    return upload


def add_entry(war: War, clan: Clan, artist=None, *, r2=None, slot=None, **post_fields) -> WarEntry:
    """An entry as enter_war leaves it. With `r2` its image file exists too."""
    artist = artist or add_user(clan)
    key = f"posts/{artist.pk}/{artist.username}.webp"
    if r2 is not None:
        r2.objects[key] = image_bytes((300, 200), "WEBP")
    fields = {"title": f"Art by {artist.username}", "image_url": f"https://media.test/{key}"}
    post = Post.objects.create(
        author=artist,
        clan=clan,
        category=drawing_category(),
        audience="sealed",
        **{**fields, **post_fields},
    )
    return WarEntry.objects.create(war=war, clan=clan, artist=artist, post=post, slot=slot)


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


def voter(**fields):
    """Somebody outside every clan who may vote."""
    return UserFactory(**{"trust_level": 1, **fields})


def add_votes(duel: WarDuel, *, a: int = 0, b: int = 0, **fields) -> None:
    WarVote.objects.bulk_create(
        WarVote(duel=duel, voter=voter(), choice=choice, **fields)
        for choice, count in (("a", a), ("b", b))
        for _ in range(count)
    )


def set_flag(enabled: bool) -> None:
    FeatureFlag.objects.update_or_create(
        key="clans.wars", defaults={"name": "Clan wars", "is_enabled": enabled}
    )
    invalidate_flags_cache()
