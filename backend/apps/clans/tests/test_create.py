from datetime import timedelta

import pytest
from django.utils import timezone

from apps.clans import services
from apps.clans.models import Clan, ClanApplication, ClanEvent, ClanMembership
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import (
    ClanFactory,
    ClanFocusFactory,
    ClanMembershipFactory,
    make_clan,
)
from apps.flags.models import FeatureFlag
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

VALID = {"name": "Blue Lock", "tag": "blu"}


@pytest.fixture
def user():
    ClanFocusFactory(slug="art")
    ClanFocusFactory()
    return UserFactory(trust_level=1)


def _create(user, **data):
    return Api(user).post(data={**VALID, **data})


def test_create_makes_the_caller_the_leader(user):
    res = _create(
        user,
        name="  Blue   Lock ",
        motto="Be the\nbest",
        description="Line one\nline two",
        focus="art",
        join_policy="open",
        role_titles={"leader": "Captain", "member": "  "},
    )
    assert res.status_code == 201
    data = res.json()
    assert data.pop("created_at")
    assert data == {
        "slug": "blue-lock",
        "name": "Blue Lock",
        "tag": "BLU",
        "is_suspended": False,
        "crest_url": "",
        "banner_url": "",
        "motto": "Be the best",
        "description": "Line one\nline two",
        "focus": {"slug": "art", "name": "Art"},
        "join_policy": "open",
        "member_count": 1,
        "max_members": 50,
        "season_vp": None,
        "season_rank": None,
        "awards": [],
        "role_titles": {"leader": "Captain"},
        "leader": {"username": user.username, "display_name": "", "avatar_url": ""},
        "viewer": {
            "role": "leader",
            "permissions": data["viewer"]["permissions"],
            "has_pending_application": False,
        },
    }
    assert "disband" in data["viewer"]["permissions"]
    event = ClanEvent.objects.get()
    assert (event.kind, event.actor) == ("created", user)


def test_defaults(user):
    data = _create(user).json()
    assert data["focus"]["slug"] == "general"
    assert (data["join_policy"], data["role_titles"]) == ("approval", {})


def test_create_cancels_pending_applications(user):
    application = ClanApplication.objects.create(clan=make_clan(), user=user)
    assert _create(user).status_code == 201
    application.refresh_from_db()
    assert application.status == "cancelled"
    assert application.decided_at is not None


def test_auth():
    assert error(_create(None)) == (401, "not_authenticated")
    assert error(_create(UserFactory(onboarded_at=None))) == (403, "onboarding_required")


@pytest.mark.parametrize("flag", ["clans", "clans.create"])
def test_flags_turn_creating_off(user, flag):
    FeatureFlag.objects.create(key=flag, name=flag, is_enabled=False)
    assert error(_create(user)) == (400, "FEATURE_DISABLED")


@pytest.mark.parametrize("name", ["ab", "x" * 41, "   a   ", "!!!!", "\u200b\u200b\u200b\u200b"])
def test_invalid_name(user, name):
    res = _create(user, name=name)
    assert error(res) == (400, "invalid_name")
    assert list(res.json()["fields"]) == ["name"]


@pytest.mark.parametrize("tag", ["a", "abcdef", "a b", "a-b", "éa", ""])
def test_invalid_tag(user, tag):
    res = _create(user, tag=tag)
    assert error(res) == (400, "invalid_tag")
    assert list(res.json()["fields"]) == ["tag"]


@pytest.mark.parametrize(
    ("field", "value", "reported"),
    [
        ("name", "f u c k off", "name"),
        ("tag", "sh1t", "tag"),
        ("motto", "what the fuck", "motto"),
        ("description", "Pure\nsh_it", "description"),
        ("role_titles", {"officer": "Bitch"}, "role_titles.officer"),
    ],
)
def test_blocked_terms(user, field, value, reported):
    res = _create(user, **{field: value})
    assert error(res) == (400, "not_allowed")
    assert list(res.json()["fields"]) == [reported]


def test_ordinary_sentences_are_not_blocked(user):
    # Without spaces this contains a blocked term ("was hit").
    sentence = "We watch whatever was hit last season"
    res = _create(user, motto=sentence, description=sentence)
    assert res.status_code == 201
    assert res.json()["motto"] == sentence


def test_text_is_stored_plain(user):
    data = _create(
        user, name="Tom & Jerry", motto="We <3 manga", description="<script>alert(1)</script>Hi"
    ).json()
    assert data["name"] == "Tom & Jerry"
    assert data["motto"] == "We <3 manga"
    assert data["description"] == "Hi"


@pytest.mark.parametrize(
    ("field", "limit"), [("motto", 160), ("description", 1000), ("role_titles", 30)]
)
def test_text_limits_apply_after_cleaning(user, field, limit):
    def value(length):
        text = f"<b>{'&' * length}</b>"
        return {"member": text} if field == "role_titles" else text

    res = _create(user, **{field: value(limit + 1)})
    assert error(res) == (422, "validation_error")
    assert list(res.json()["fields"])[0].startswith(field)
    assert _create(user, **{field: value(limit)}).status_code == 201


def test_unknown_role_title_is_refused(user):
    assert error(_create(user, role_titles={"king": "King"})) == (422, "validation_error")


@pytest.mark.usefixtures("clan_focus")
def test_trust_level_is_needed_but_not_mentioned():
    res = _create(UserFactory(trust_level=0))
    assert error(res) == (403, "cannot_create_clan")
    assert "trust" not in res.json()["message"].lower()


def test_already_in_clan(user):
    ClanMembershipFactory(user=user)
    assert error(_create(user)) == (409, "already_in_clan")


def test_cooldown_after_creating_another_clan(user):
    clan = ClanFactory(created_by=user, status="disbanded")
    assert error(_create(user)) == (429, "create_cooldown")
    Clan.objects.filter(pk=clan.pk).update(created_at=timezone.now() - timedelta(days=7, hours=1))
    assert _create(user).status_code == 201


def test_name_and_tag_taken_in_any_case(user):
    ClanFactory(name="BLUE lock", slug="x", tag="AAA")
    ClanFactory(name="Other", slug="y", tag="BLU")
    assert error(_create(user)) == (409, "name_taken")
    assert error(_create(user, name="Free")) == (409, "tag_taken")


def _disbanded(days_ago):
    return ClanFactory(
        name="Blue Lock",
        slug="blue-lock",
        tag="BLU",
        status="disbanded",
        disbanded_at=timezone.now() - timedelta(days=days_ago),
    )


def test_invisible_characters_dont_make_a_name_different(user):
    make_clan(name="Akatsuki")
    response = _create(user, name="Akatsu\u200bki", tag="AKA2")
    assert error(response) == (409, "name_taken")


def test_disbanded_names_stay_reserved_for_90_days(user):
    old = _disbanded(89)
    assert error(_create(user)) == (409, "name_taken")
    assert error(_create(user, name="Other")) == (409, "tag_taken")

    Clan.objects.filter(pk=old.pk).update(disbanded_at=timezone.now() - timedelta(days=91))
    res = _create(user)
    assert res.status_code == 201
    assert res.json()["slug"] == "blue-lock"
    # The page now belongs to the new clan.
    assert Api().get("blue-lock").json()["leader"]["username"] == user.username


@pytest.mark.parametrize(
    ("name", "existing", "expected"),
    [
        ("Blue Lock", [], "blue-lock"),
        ("Blue Lock", ["blue-lock"], "blue-lock-blu"),
        ("Blue Lock", ["blue-lock", "blue-lock-blu"], "blue-lock-blu-2"),
        ("Blue Lock", ["blue-lock", "blue-lock-blu", "blue-lock-blu-2"], "blue-lock-blu-3"),
        ("進撃の巨人", [], "blu"),
        ("進撃の巨人", ["blu"], "blu-2"),
        ("Wars", [], "wars-blu"),
        ("me!", [], "me-blu"),
    ],
)
def test_slug(user, name, existing, expected):
    for n, slug in enumerate(existing):
        ClanFactory(slug=slug, tag=f"X{n}")
    assert _create(user, name=name).json()["slug"] == expected


def test_a_reserved_tag_is_never_the_whole_slug(user):
    assert _create(user, name="進撃の巨人", tag="me").json()["slug"] == "me-2"


@pytest.mark.parametrize(
    ("existing", "code"),
    [
        ({"name": "blue lock", "slug": "x", "tag": "XX"}, "name_taken"),
        ({"name": "Other", "slug": "x", "tag": "BLU"}, "tag_taken"),
    ],
)
def test_losing_a_race_names_the_right_conflict(user, monkeypatch, existing, code):
    """The other clan commits after our checks, so only the database refuses the insert."""
    ClanFactory(**existing)
    real = {name: getattr(services, name) for name in ("check_name_free", "_check_tag_free")}

    def blind_once(name):
        calls = []

        def check(*args, **kwargs):
            calls.append(1)
            if len(calls) > 1:
                real[name](*args, **kwargs)

        monkeypatch.setattr(services, name, check)

    for name in real:
        blind_once(name)
    assert error(_create(user)) == (409, code)
    assert Clan.objects.count() == 1


def test_losing_a_race_for_the_slug_tries_the_next_one(user, monkeypatch):
    ClanFactory(name="Blue-Lock", slug="blue-lock", tag="XX")
    slugs = iter(["blue-lock", "blue-lock-blu"])
    monkeypatch.setattr(services, "_free_slug", lambda name, tag: next(slugs))
    assert _create(user).json()["slug"] == "blue-lock-blu"


def test_losing_a_race_for_the_membership(user, monkeypatch):
    ClanMembershipFactory(user=user)
    monkeypatch.setattr(services, "_check_may_create", lambda user: None)
    assert error(_create(user)) == (409, "already_in_clan")
    assert ClanMembership.objects.filter(user=user).count() == 1
    assert not Clan.objects.filter(name="Blue Lock").exists()
