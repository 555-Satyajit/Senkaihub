from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.clans.models import Clan, ClanInvite
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.moderation.models import ClanReport, IntegritySignal
from apps.notifications.models import Notification
from apps.users.models import User
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


def _report(user=None, **fields):
    client = Client()
    if user:
        client.force_login(user)
    body = {"clan_slug": "alpha", "reason": "offensive", **fields}
    return client.post("/api/moderation/clan-reports", body, content_type="application/json")


def _code(response):
    return response.status_code, response.json()["code"]


def test_report_is_recorded_outside_the_post_queue(clan):
    user = UserFactory()
    response = _report(user, note="  The crest  ")
    assert response.status_code == 201
    report = ClanReport.objects.get()
    assert response.json() == {"id": report.pk}
    assert (report.reporter, report.clan, report.note) == (user, clan, "The crest")
    assert report.status == "open"
    assert not IntegritySignal.objects.exists()


def test_refusals(clan):
    user = UserFactory()
    assert _report().status_code == 401
    assert _code(_report(user, clan_slug="nope")) == (404, "clan_not_found")
    assert _report(user, reason="ugly").status_code == 422
    assert _code(_report(user, note="x" * 501)) == (400, "note_too_long")
    Clan.objects.update(status="suspended")
    assert _code(_report(user)) == (404, "clan_not_found")


def test_one_open_report_per_person(clan):
    user = UserFactory()
    _report(user)
    assert _code(_report(user, reason="spam")) == (409, "already_reported")
    assert _report(UserFactory()).status_code == 201
    ClanReport.objects.update(status="dismissed")
    assert _report(user).status_code == 201


def test_ten_a_day():
    user = UserFactory()
    clans = [make_clan() for _ in range(11)]
    assert all(_report(user, clan_slug=c.slug).status_code == 201 for c in clans[:10])
    assert _code(_report(user, clan_slug=clans[10].slug)) == (429, "too_many_reports")
    ClanReport.objects.update(created_at=timezone.now() - timedelta(hours=25))
    assert _report(user, clan_slug=clans[10].slug).status_code == 201


def _staff(*codenames):
    user = UserFactory(is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    return user


def _resolve(client, staff, action):
    client.force_login(staff)
    ids = list(ClanReport.objects.values_list("pk", flat=True))
    url = reverse("admin:moderation_clanreport_changelist")
    client.post(url, {"action": action, "_selected_action": ids})
    return ClanReport.objects.get()


@pytest.mark.parametrize(
    ("action", "status"), [("confirm_reports", "confirmed"), ("dismiss_reports", "dismissed")]
)
def test_admin_resolves_once(client, clan, action, status):
    _report(UserFactory())
    first = _staff("view_clanreport", "change_clanreport")
    _resolve(client, first, action)
    report = _resolve(client, _staff("view_clanreport", "change_clanreport"), "dismiss_reports")
    assert (report.status, report.resolved_by) == (status, first)
    assert report.resolved_at is not None


def test_viewing_reports_doesnt_allow_resolving_them(client, clan):
    _report(UserFactory())
    assert _resolve(client, _staff("view_clanreport"), "confirm_reports").status == "open"


def test_deleting_a_user_takes_their_invites_and_notifications(client, clan):
    user = add_user(make_clan())
    _report(user)
    ClanInvite.objects.create(
        clan=clan,
        created_by=leader_of(clan),
        invitee=user,
        code="abc",
        expires_at=timezone.now() + timedelta(days=1),
    )
    Notification.objects.create(recipient=user, kind="clan_invited", clan=clan)
    client.force_login(_staff("view_user", "delete_user"))
    url = reverse("admin:users_user_delete", args=[user.pk])
    assert client.post(url, {"post": "yes"}).status_code == 302
    assert not User.objects.filter(pk=user.pk).exists()
    assert not (ClanInvite.objects.exists() or Notification.objects.exists())
    assert ClanReport.objects.get().reporter is None  # what they reported stays, without them
