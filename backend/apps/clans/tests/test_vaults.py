"""Opening, listing and archiving spoiler vaults, and posting in them."""

import pytest
from django.core.cache import cache
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.clans.models import Clan, ClanVault
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanVaultFactory, add_user, leader_of, make_clan
from apps.flags.models import FeatureFlag
from apps.flags.services import FLAGS_CACHE_KEY
from apps.posts.models import Post, PostCategory
from apps.posts.tests.factories import PostFactory
from apps.tracker.tests.factories import SeriesFactory, watched
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def vault(clan):
    return ClanVaultFactory(clan=clan, series=SeriesFactory(title="Frieren"))


@pytest.fixture
def member(clan):
    return add_user(clan)


def vault_post(vault, author, unit, **fields) -> Post:
    return PostFactory(
        author=author, clan=vault.clan, audience="clan", vault=vault, unlock_unit=unit, **fields
    )


def turn_off_vaults() -> None:
    FeatureFlag.objects.update_or_create(
        key="clans.vaults", defaults={"name": "Vaults", "is_enabled": False}
    )
    cache.delete(FLAGS_CACHE_KEY)


# Opening and archiving


@pytest.mark.parametrize("role", ["leader", "co_leader"])
def test_opening_a_vault(clan, role):
    user = leader_of(clan) if role == "leader" else add_user(clan, role)
    series = SeriesFactory(title="Frieren", total_units=28)
    watched(user, series, 4)
    response = Api(user).post("alpha/vaults", {"series_id": series.pk})
    assert response.status_code == 201
    vault = ClanVault.objects.get()
    assert (vault.clan, vault.series, vault.created_by) == (clan, series, user)
    assert response.json() == {
        "id": vault.pk,
        "series": {
            "id": series.pk,
            "title": "Frieren",
            "title_native": "",
            "kind": "anime",
            "subtype": "",
            "status": "unknown",
            "genres": [],
            "popularity_rank": None,
            "poster_url": "",
            "blur_data_url": "",
            "accent_color": "",
            "total_units": 28,
            "total_confirmed": False,
        },
        "my_unit": 4,
        "unlocked_count": 0,
        "locked_count": 0,
    }


def test_one_open_vault_per_series(clan, vault):
    api, data = Api(leader_of(clan)), {"series_id": vault.series_id}
    assert error(api.post("alpha/vaults", data)) == (409, "vault_exists")
    with pytest.raises(IntegrityError), transaction.atomic():
        ClanVaultFactory(clan=clan, series=vault.series)
    assert api.delete(f"alpha/vaults/{vault.pk}").status_code == 204
    assert api.post("alpha/vaults", data).status_code == 201
    # Another clan has its own.
    other = make_clan(slug="beta")
    assert Api(leader_of(other)).post("beta/vaults", data).status_code == 201


@pytest.mark.parametrize("series_id", [0, 999, 2**63])
def test_opening_a_vault_for_an_unknown_series(clan, series_id):
    response = Api(leader_of(clan)).post("alpha/vaults", {"series_id": series_id})
    assert error(response) == (404, "series_not_found")


def test_series_no_longer_offered_get_no_new_vault(clan):
    data = {"series_id": SeriesFactory(is_active=False).pk}
    assert error(Api(leader_of(clan)).post("alpha/vaults", data)) == (404, "series_not_found")


@pytest.mark.parametrize("role", ["officer", "member"])
def test_who_cannot_manage_vaults(clan, vault, role):
    api = Api(add_user(clan, role))
    data = {"series_id": SeriesFactory().pk}
    assert error(api.post("alpha/vaults", data)) == (403, "insufficient_role")
    assert error(api.delete(f"alpha/vaults/{vault.pk}")) == (403, "insufficient_role")


def test_outsiders_get_404_everywhere(clan, vault):
    path = f"alpha/vaults/{vault.pk}"
    for user in (UserFactory(), leader_of(make_clan(slug="beta"))):
        api = Api(user)
        for response in (
            api.get("alpha/vaults"),
            api.get(f"{path}/posts"),
            api.post("alpha/vaults", {"series_id": vault.series_id}),
            api.delete(path),
        ):
            assert error(response) == (404, "vault_not_found")
    # Nor through their own clan's address.
    beta = Api(leader_of(Clan.objects.get(slug="beta")))
    assert error(beta.get(f"beta/vaults/{vault.pk}/posts")) == (404, "vault_not_found")
    assert error(beta.delete(f"beta/vaults/{vault.pk}")) == (404, "vault_not_found")
    for response in (Api().get("alpha/vaults"), Api().get(f"{path}/posts"), Api().delete(path)):
        assert response.status_code == 401
    vault.refresh_from_db()
    assert vault.archived_at is None


@pytest.mark.parametrize("vault_id", [0, 999, 2**63])
def test_unknown_vaults(clan, vault_id):
    api = Api(leader_of(clan))
    assert error(api.get(f"alpha/vaults/{vault_id}/posts")) == (404, "vault_not_found")
    assert error(api.delete(f"alpha/vaults/{vault_id}")) == (404, "vault_not_found")


def test_a_suspended_clan_can_read_but_not_change(clan, vault, member):
    Clan.objects.update(status="suspended")
    api = Api(leader_of(clan))
    assert len(api.get("alpha/vaults").json()) == 1
    assert api.get(f"alpha/vaults/{vault.pk}/posts").status_code == 200
    data = {"series_id": SeriesFactory().pk}
    assert error(api.post("alpha/vaults", data)) == (403, "clan_suspended")
    assert error(api.delete(f"alpha/vaults/{vault.pk}")) == (403, "clan_suspended")


def test_archiving_closes_it_and_keeps_the_posts(clan, vault, member):
    post = vault_post(vault, member, 1)
    api, path = Api(leader_of(clan)), f"alpha/vaults/{vault.pk}"
    assert api.delete(path).status_code == 204
    assert error(api.delete(path)) == (404, "vault_not_found")
    assert error(Api(member).get(f"{path}/posts")) == (404, "vault_not_found")
    assert api.get("alpha/vaults").json() == []
    assert Post.objects.get() == post


def test_a_series_cannot_take_its_vaults_with_it(vault, admin_client):
    with pytest.raises(ProtectedError):
        vault.series.delete()
    path = f"/admin/tracker/series/{vault.series_id}/delete/"
    admin_client.post(path, {"post": "yes"})
    assert ClanVault.objects.filter(pk=vault.pk).exists()


def test_the_admin_offers_no_way_to_delete_a_vault(vault, admin_client):
    assert admin_client.get("/admin/clans/clanvault/", {"q": "Frieren"}).status_code == 200
    path = f"/admin/clans/clanvault/{vault.pk}"
    assert admin_client.get(f"{path}/change/").status_code == 200
    assert admin_client.post(f"{path}/delete/", {"post": "yes"}).status_code == 403
    admin_client.post(
        "/admin/clans/clanvault/",
        {"action": "delete_selected", "_selected_action": vault.pk, "post": "yes"},
    )
    assert ClanVault.objects.filter(pk=vault.pk).exists()


# Listing


def _posts(user, vault, **params) -> dict:
    response = Api(user).get(f"{vault.clan.slug}/vaults/{vault.pk}/posts", **params)
    assert response.status_code == 200
    return response.json()


def test_counts_and_locked_groups(clan, vault, member):
    author = add_user(clan)
    for unit in (1, 5, 5, 5, 12):
        vault_post(vault, author, unit)
    own = vault_post(vault, member, 24, title="Mine")
    watched(member, vault.series, 1)

    card = Api(member).get("alpha/vaults").json()[0]
    assert (card["my_unit"], card["unlocked_count"], card["locked_count"]) == (1, 2, 4)
    page = _posts(member, vault)
    assert page["items"][0]["public_id"] == str(own.public_id)
    assert (page["items"][0]["vault_id"], page["items"][0]["unlock_unit"]) == (vault.pk, 24)
    assert len(page["items"]) == 2
    assert page["locked"] == [{"unlock_unit": 5, "count": 3}, {"unlock_unit": 12, "count": 1}]

    # The author's own are never locked for them, whatever their progress.
    card = Api(author).get("alpha/vaults").json()[0]
    assert (card["my_unit"], card["unlocked_count"], card["locked_count"]) == (0, 5, 1)
    assert _posts(author, vault)["locked"] == [{"unlock_unit": 24, "count": 1}]


def test_a_total_confirmed_below_a_post_still_lets_it_open(clan, vault, member):
    author, series = add_user(clan), vault.series
    vault_post(vault, author, 12)
    post = vault_post(vault, author, 13)
    watched(member, series, 11)

    def confirm(total: int) -> None:
        series.total_units, series.total_confirmed = total, True
        series.save()

    def detail():
        return Api(member).client.get(f"/api/posts/{post.public_id}")

    confirm(12)
    assert _posts(member, vault)["locked"] == [{"unlock_unit": 12, "count": 2}]
    assert detail().status_code == 403
    assert detail().json()["vault"]["unlock_unit"] == 12
    watched(member, series, 12)
    assert _posts(member, vault)["locked"] == []
    assert detail().status_code == 200

    confirm(24)
    assert _posts(member, vault)["locked"] == [{"unlock_unit": 13, "count": 1}]
    assert detail().json()["vault"]["unlock_unit"] == 13


def test_vaults_are_listed_by_title_with_their_own_counts(clan, member):
    author = add_user(clan)
    for title, units in (("Trigun", [2, 3]), ("Akira", [1]), ("Mushishi", [])):
        vault = ClanVaultFactory(clan=clan, series=SeriesFactory(title=title))
        watched(member, vault.series, 2)
        for unit in units:
            vault_post(vault, author, unit)
    cards = Api(member).get("alpha/vaults").json()
    assert [
        (card["series"]["title"], card["unlocked_count"], card["locked_count"]) for card in cards
    ] == [("Akira", 1, 0), ("Mushishi", 0, 0), ("Trigun", 1, 1)]


def test_pages_hold_every_open_post_once(clan, vault, member):
    author = add_user(clan)
    for _ in range(45):
        vault_post(vault, author, 1)
    vault_post(vault, author, 2)
    watched(member, vault.series, 1)
    seen, cursor = [], None
    while True:
        page = _posts(member, vault, **({"cursor": cursor} if cursor else {}))
        seen += [item["public_id"] for item in page["items"]]
        assert page["locked"] == [{"unlock_unit": 2, "count": 1}]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == len(set(seen)) == 45
    bad = Api(member).get(f"alpha/vaults/{vault.pk}/posts", cursor="x")
    assert error(bad) == (400, "invalid_cursor")


def test_a_big_vault_takes_no_more_queries(clan, vault, member):
    author, category = add_user(clan), PostCategory.objects.create(name="Talk", slug="talk")
    watched(member, vault.series, 5)
    api = Api(member)

    def count_queries() -> list[int]:
        counts = []
        for path in ("alpha/vaults", f"alpha/vaults/{vault.pk}/posts"):
            with CaptureQueriesContext(
                connection,
            ) as queries:
                assert api.get(path).status_code == 200
            counts.append(len(queries))
        return counts

    def add(number: int) -> None:
        Post.objects.bulk_create(
            Post(
                author=author,
                category=category,
                clan=clan,
                audience="clan",
                vault=vault,
                unlock_unit=n % 10 + 1,
                title="x",
            )
            for n in range(number)
        )

    add(2)
    count_queries()  # fills the cache of feature flags
    few = count_queries()
    add(198)
    assert vault.posts.count() == 200
    assert count_queries() == few
    assert max(few) <= 14


# Posting


def _create(user, vault=None, **fields):
    PostCategory.objects.get_or_create(slug="talk", defaults={"name": "Talk"})
    body = {"title": "Hi", "caption": "Text", "category_slug": "talk", **fields}
    if vault is not None:
        body = {"vault_id": vault.pk, "unlock_unit": 3, **body}
    return Api(user).client.post("/api/posts/", body, content_type="application/json")


def test_a_post_takes_its_clan_and_audience_from_the_vault(clan, vault, member):
    response = _create(member, vault)
    assert response.status_code == 201
    data = response.json()
    assert (data["vault_id"], data["unlock_unit"]) == (vault.pk, 3)
    assert (data["audience"], data["clan"]["slug"]) == ("clan", "alpha")
    post = Post.objects.get()
    assert (post.clan, post.audience, post.vault, post.unlock_unit) == (clan, "clan", vault, 3)
    assert _create(member, vault, clan_slug="alpha", audience="clan").status_code == 201


@pytest.mark.parametrize(
    "fields",
    [{"audience": "public"}, {"clan_slug": "beta"}, {"clan_slug": "beta", "audience": "clan"}],
)
def test_a_request_that_contradicts_the_vault(vault, member, fields):
    assert error(_create(member, vault, **fields)) == (400, "vault_mismatch")
    assert not Post.objects.exists()


@pytest.mark.parametrize("unit", [None, 0, -1, 10_001, 10**30])
def test_invalid_unlock_units(vault, member, unit):
    refused = _create(member, vault, unlock_unit=unit)
    assert error(refused) == (400, "invalid_unlock_unit")
    assert "unlock_unit" in refused.json()["fields"]


def test_only_a_confirmed_total_limits_the_unlock_unit(clan, member):
    hint = ClanVaultFactory(clan=clan, series=SeriesFactory(total_units=12))
    assert _create(member, hint, unlock_unit=13).status_code == 201
    exact = ClanVaultFactory(clan=clan, series=SeriesFactory(total_units=12, total_confirmed=True))
    assert _create(member, exact, unlock_unit=12).status_code == 201
    assert error(_create(member, exact, unlock_unit=13)) == (400, "invalid_unlock_unit")


def test_an_unlock_unit_needs_a_vault(member):
    assert error(_create(member, unlock_unit=3)) == (400, "invalid_unlock_unit")


def test_vault_posts_never_enter_the_gallery(vault, member):
    refused = _create(member, vault, include_in_gallery=True)
    assert error(refused) == (400, "clan_only_not_in_gallery")
    mine = vault_post(vault, member, 1)
    response = Api(member).client.patch(
        f"/api/posts/{mine.public_id}",
        {"include_in_gallery": True},
        content_type="application/json",
    )
    assert error(response) == (400, "clan_only_not_in_gallery")


def test_who_cannot_post_in_a_vault(clan, vault, member):
    for user in (UserFactory(), leader_of(make_clan())):
        assert error(_create(user, vault)) == (404, "vault_not_found")
    assert error(_create(member, vault_id=2**63, unlock_unit=1)) == (404, "vault_not_found")
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert error(_create(member, vault)) == (403, "clan_suspended")
    Clan.objects.filter(pk=clan.pk).update(status="active")
    ClanVault.objects.update(archived_at=timezone.now())
    assert error(_create(member, vault)) == (404, "vault_not_found")


def test_a_vault_post_is_complete_in_the_database_too(clan, vault, member):
    for fields in (
        {"vault": vault, "audience": "clan"},
        {"unlock_unit": 3, "audience": "clan"},
        {"vault": vault, "unlock_unit": 0, "audience": "clan"},
        {"vault": vault, "unlock_unit": 3, "audience": "public"},
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            PostFactory(author=member, clan=clan, **fields)


def test_everything_is_off_with_the_flag(clan, vault, member):
    post = vault_post(vault, leader_of(clan), 5)
    turn_off_vaults()
    api = Api(leader_of(clan))
    for response in (
        api.get("alpha/vaults"),
        api.get(f"alpha/vaults/{vault.pk}/posts"),
        api.post("alpha/vaults", {"series_id": SeriesFactory().pk}),
        api.delete(f"alpha/vaults/{vault.pk}"),
        _create(member, vault),
    ):
        assert error(response) == (400, "FEATURE_DISABLED")
    assert _create(member).status_code == 201
    # The locked page would link to a vault nobody can open.
    assert Api(member).client.get(f"/api/posts/{post.public_id}").status_code == 404


# What officers do with vault posts


def test_vault_posts_cannot_be_pinned(clan, vault, member):
    officer = add_user(clan, "officer")
    watched(officer, vault.series, 5)
    post = vault_post(vault, member, 5)
    path = f"alpha/posts/{post.public_id}/pin"
    assert error(Api(officer).put(path)) == (400, "vault_post_not_pinnable")
    watched(officer, vault.series, 4)
    assert error(Api(officer).put(path)) == (404, "post_not_found")
    Post.objects.update(clan_pinned_at=timezone.now())  # even if one somehow is
    for user in (officer, member):
        assert Api(user).get("alpha/pinned").json() == []


def test_removing_a_post_takes_it_out_of_the_vault(clan, vault, member):
    officer = add_user(clan, "officer")
    post = vault_post(vault, member, 5)
    path = f"alpha/posts/{post.public_id}"
    assert error(Api(officer).delete(path)) == (404, "post_not_found")  # behind
    watched(officer, vault.series, 5)
    assert Api(officer).delete(path).status_code == 204
    post.refresh_from_db()
    assert (post.clan, post.vault, post.unlock_unit, post.audience) == (None, None, None, "clan")
    card = Api(officer).get("alpha/vaults").json()[0]
    assert (card["unlocked_count"], card["locked_count"]) == (0, 0)
    event = clan.events.get(kind="post_removed")
    assert event.target is None  # the log would name the author to officers who are behind
    assert Api(member).client.get(f"/api/posts/{post.public_id}").status_code == 200
    assert Api(officer).client.get(f"/api/posts/{post.public_id}").status_code == 404
