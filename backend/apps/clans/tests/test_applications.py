from datetime import timedelta

import pytest
from django.conf import settings as django_settings
from django.utils import timezone

from apps.clans.models import Clan, ClanApplication, ClanEvent, ClanMembership
from apps.clans.tasks import expire_applications_task
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanMembershipFactory, add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha", role_titles={"member": "Knight"})


@pytest.fixture
def application(clan):
    return ClanApplication.objects.create(clan=clan, user=UserFactory(), message="Hi")


@pytest.fixture
def officer(clan):
    return add_user(clan, "officer")


def _decide(actor, application, answer, slug="alpha"):
    return Api(actor).post(f"{slug}/applications/{application.id}/{answer}")


def test_accept(clan, application, officer):
    other = ClanApplication.objects.create(clan=make_clan(), user=application.user)
    res = _decide(officer, application, "accept")
    assert res.status_code == 200
    data = res.json()
    assert (data["username"], data["role"], data["title"]) == (
        application.user.username, "member", "Knight",
    )  # fmt: skip
    application.refresh_from_db()
    assert (application.status, application.decided_by) == ("accepted", officer)
    other.refresh_from_db()
    assert other.status == "cancelled"
    clan.refresh_from_db()
    assert clan.member_count == clan.memberships.count() == 3
    events = ClanEvent.objects.order_by("id").values_list("kind", "actor", "target")
    person = application.user_id
    assert list(events) == [
        ("joined", officer.id, person),
        ("application_accepted", officer.id, person),
    ]


def test_reject(clan, application, officer):
    assert _decide(officer, application, "reject").status_code == 204
    application.refresh_from_db()
    assert (application.status, application.decided_by) == ("rejected", officer)
    assert application.decided_at is not None
    assert not ClanMembership.objects.filter(user=application.user).exists()
    assert ClanEvent.objects.get().kind == "application_rejected"
    assert error(Api(application.user).post("alpha/join")) == (429, "reapply_too_soon")


@pytest.mark.parametrize("answer", ["accept", "reject"])
@pytest.mark.parametrize("status", ["accepted", "rejected", "cancelled", "expired"])
def test_closed_applications_cannot_be_decided(application, officer, answer, status):
    ClanApplication.objects.update(status=status)
    assert error(_decide(officer, application, answer)) == (409, "application_closed")


@pytest.mark.parametrize("answer", ["accept", "reject"])
def test_expired_applications_cannot_be_decided_before_the_job_runs(application, officer, answer):
    ClanApplication.objects.update(created_at=timezone.now() - timedelta(days=15))
    assert error(_decide(officer, application, answer)) == (409, "application_closed")


@pytest.mark.parametrize("role", ["leader", "co_leader", "officer", "member"])
def test_who_may_review(clan, application, role):
    actor = leader_of(clan) if role == "leader" else add_user(clan, role)
    responses = [Api(actor).get("alpha/applications"), _decide(actor, application, "reject")]
    if role == "member":
        assert [error(res) for res in responses] == [(403, "insufficient_role")] * 2
    else:
        assert [res.status_code for res in responses] == [200, 204]


def test_officers_of_another_clan_see_nothing(clan, application):
    make_clan(slug="beta")
    stranger = leader_of(Clan.objects.get(slug="beta"))
    not_found = (404, "application_not_found")
    assert error(Api(stranger).get("alpha/applications")) == not_found
    for answer in ("accept", "reject"):
        assert error(_decide(stranger, application, answer)) == not_found
        assert error(_decide(stranger, application, answer, slug="beta")) == not_found
    application.refresh_from_db()
    assert application.status == "pending"
    assert error(Api().get("alpha/applications")) == (401, "not_authenticated")


def test_applicant_who_joined_elsewhere(application, officer):
    ClanMembershipFactory(user=application.user)
    assert error(_decide(officer, application, "accept")) == (409, "already_in_clan")
    application.refresh_from_db()
    assert application.status == "cancelled"  # kept although the request failed


def test_accepting_into_a_full_clan_keeps_the_application(application, officer, settings):
    settings.CLAN_MAX_MEMBERS = 2
    assert error(_decide(officer, application, "accept")) == (409, "clan_full")
    application.refresh_from_db()
    assert application.status == "pending"


def test_suspended_clan_can_be_read_but_not_changed(clan, application, officer):
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert Api(officer).get("alpha/applications").status_code == 200
    for answer in ("accept", "reject"):
        assert error(_decide(officer, application, answer)) == (403, "clan_suspended")


def test_list_is_oldest_first_in_pages(clan, officer, django_assert_num_queries):
    now = timezone.now()
    for n in range(23):
        row = ClanApplication.objects.create(clan=clan, user=UserFactory(username=f"fan{n}"))
        # Pairs share a time, so the id has to break ties.
        ClanApplication.objects.filter(pk=row.pk).update(
            created_at=now - timedelta(hours=30 - n // 2)
        )
    old = ClanApplication.objects.create(clan=clan, user=UserFactory())
    ClanApplication.objects.filter(pk=old.pk).update(created_at=now - timedelta(days=15))

    api = Api(officer)
    first = api.get("alpha/applications").json()
    second = api.get("alpha/applications", cursor=first["next_cursor"]).json()
    names = [item["user"]["username"] for item in first["items"] + second["items"]]
    assert names == [f"fan{n}" for n in range(23)]
    assert second["next_cursor"] is None
    assert set(first["items"][0]) == {"id", "user", "message", "created_at"}
    assert error(api.get("alpha/applications", cursor="nope")) == (400, "invalid_cursor")
    with django_assert_num_queries(5):  # session, user, clan, membership, applications
        api.get("alpha/applications")


def test_daily_job_expires_old_applications(clan, application):
    fresh = ClanApplication.objects.create(clan=clan, user=UserFactory())
    rejected = ClanApplication.objects.create(clan=clan, user=UserFactory(), status="rejected")
    ClanApplication.objects.exclude(pk=fresh.pk).update(
        created_at=timezone.now() - timedelta(days=15)
    )
    expire_applications_task()
    expire_applications_task()
    states = dict(ClanApplication.objects.values_list("pk", "status"))
    assert states == {application.pk: "expired", fresh.pk: "pending", rejected.pk: "rejected"}


def test_daily_job_is_scheduled():
    entry = django_settings.CELERY_BEAT_SCHEDULE["clans-expire-applications"]
    assert entry["task"] == expire_applications_task.name
    assert (entry["schedule"].hour, entry["schedule"].minute) == ({3}, {30})
