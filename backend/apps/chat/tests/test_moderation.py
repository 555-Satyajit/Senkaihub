"""Deleting, muting and reporting, and what is left of a message afterwards."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.chat.message_services import erase_deleted_messages
from apps.chat.models import ChatMessage, ChatMessageReport, ChatReadState, ChatRoom
from apps.chat.tests.helpers import ChatApi, main_room, make_room, say
from apps.clans.models import ClanMembership
from apps.clans.role_services import kick_member
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user
from apps.users.models import User
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def room(clan):
    return main_room(clan)


# --- Deleting ------------------------------------------------------------------------------------


def test_who_may_delete_what(clan, room, leader, co_leader, officer, member):
    def attempt(actor, author):
        response = ChatApi(actor).delete(say(room, author).pk)
        return response.status_code

    assert {attempt(user, user) for user in (leader, co_leader, officer, member)} == {204}
    assert attempt(officer, member) == attempt(co_leader, officer) == attempt(leader, co_leader)
    assert attempt(officer, member) == 204
    assert attempt(member, add_user(clan)) == 403
    assert attempt(officer, add_user(clan, "officer")) == 403
    assert attempt(officer, leader) == 403


def test_deleting_what_somebody_who_left_said(clan, room, leader, officer, member):
    message = say(room, member)
    kick_member(leader, clan.slug, member.username)
    assert error(ChatApi(member).delete(message.pk)) == (404, "message_not_found")
    assert ChatApi(officer).delete(message.pk).status_code == 204


def test_deleting_twice_keeps_the_first(room, leader, member):
    message = say(room, member)
    ChatApi(member).delete(message.pk)
    assert ChatApi(leader).delete(message.pk).status_code == 204
    message.refresh_from_db()
    assert message.deleted_by == member


def test_deleted_text_is_nowhere(clan, room, leader, member, published):
    message = say(room, member, "marker-regret")
    reply = say(room, leader, "what?", reply_to=message)
    api = ChatApi(member)
    api.delete(message.pk)
    pages = [api.messages(room.pk), api.messages(room.pk, after=0)]
    rows = {item["id"]: item for item in pages[0].json()["items"]}
    assert rows[message.pk]["deleted"] and rows[message.pk]["body"] is None
    assert rows[reply.pk]["reply_to"] == {
        "id": message.pk,
        "author": rows[message.pk]["author"],
        "body": None,
        "deleted": True,
    }
    reply.delete()  # so that the deleted one is the last
    pages.append(api.rooms(clan))
    assert pages[-1].json()["rooms"][0]["last_message"]["deleted"]
    assert not any("marker-regret" in page.content.decode() for page in pages)


def test_erasing_after_thirty_days(room, leader, member):
    long_ago = timezone.now() - timedelta(days=31)
    old = say(room, member, "old", deleted_at=long_ago)
    reported = say(room, member, "reported", deleted_at=long_ago)
    recent = say(room, member, "recent", deleted_at=timezone.now())
    kept = say(room, member, "kept")
    report = ChatMessageReport.objects.create(
        message=reported, reporter=leader, reason="spam", body_snapshot="reported"
    )

    def bodies():
        return [ChatMessage.objects.get(pk=m.pk).body for m in (old, reported, recent, kept)]

    assert erase_deleted_messages() == 1
    assert bodies() == ["", "reported", "recent", "kept"]
    ChatMessageReport.objects.update(status="dismissed")
    assert erase_deleted_messages() == 1
    assert bodies() == ["", "", "recent", "kept"]
    report.refresh_from_db()
    assert report.body_snapshot == "reported"


# --- Muting --------------------------------------------------------------------------------------


def _members(viewer, clan) -> dict:
    return {
        row["username"]: row["muted_until"]
        for row in Api(viewer).get(f"{clan.slug}/members").json()
    }


def test_mute_and_unmute(clan, room, officer, member):
    response = ChatApi(officer).mute(clan, member, hours=24)
    until = ClanMembership.objects.get(user=member).muted_until
    assert response.status_code == 200
    assert response.json()["username"] == member.username
    assert timedelta(hours=23) < until - timezone.now() <= timedelta(hours=24)
    api = ChatApi(member)
    assert error(api.send(room.pk)) == (403, "muted")
    assert api.messages(room.pk).status_code == 200
    assert ChatApi(officer).unmute(clan, member).status_code == 204
    assert api.send(room.pk).status_code == 200


def test_a_mute_ends(clan, room, member):
    ClanMembership.objects.filter(user=member).update(muted_until=timezone.now())
    assert ChatApi(member).send(room.pk).status_code == 200
    assert ChatApi(member).rooms(clan).json()["muted_until"] is None


def test_who_sees_a_mute(clan, room, leader, officer, member):
    ChatApi(officer).mute(clan, member)
    assert ChatApi(member).rooms(clan).json()["muted_until"]
    assert ChatApi(officer).rooms(clan).json()["muted_until"] is None  # only one's own
    for viewer in (officer, leader, member):
        assert _members(viewer, clan)[member.username]
    for viewer in (add_user(clan), UserFactory(), None):
        assert _members(viewer, clan)[member.username] is None


def test_who_may_mute_whom(clan, leader, co_leader, officer, member):
    assert error(ChatApi(member).mute(clan, officer)) == (403, "insufficient_role")
    assert error(ChatApi(officer).mute(clan, co_leader)) == (403, "insufficient_role")
    assert error(ChatApi(officer).mute(clan, officer)) == (400, "cannot_target_self")
    assert error(ChatApi(officer).mute(clan, UserFactory())) == (404, "member_not_found")
    assert error(ChatApi(UserFactory()).mute(clan, member)) == (403, "not_a_member")
    assert ChatApi(leader).mute(clan, member, hours=2).status_code == 422
    assert ChatApi(leader).mute(clan, co_leader).status_code == 200


def test_joining_again_clears_a_mute(clan, room, leader, member):
    ChatApi(leader).mute(clan, member)
    ClanMembership.objects.get(user=member).delete()
    ClanMembership.objects.create(clan=clan, user=member)
    assert ChatApi(member).send(room.pk).status_code == 200


def test_a_muted_member_who_becomes_leader_can_speak(clan, room, leader, member):
    """Nobody could lift it."""
    ChatApi(leader).mute(clan, member)
    Api(leader).post(f"{clan.slug}/transfer", {"username": member.username})
    assert ChatApi(member).send(room.pk).status_code == 200


# --- Reports -------------------------------------------------------------------------------------


def test_report_keeps_the_text(room, leader, member):
    message = say(room, member, "marker-bad")
    assert ChatApi(leader).report(message.pk, "harassment").status_code == 204
    ChatApi(member).delete(message.pk)
    ChatMessage.objects.update(deleted_at=timezone.now() - timedelta(days=31))
    erase_deleted_messages()
    member.delete()
    report = ChatMessageReport.objects.get()
    assert (report.message, report.body_snapshot, report.reason) == (
        None,
        "marker-bad",
        "harassment",
    )


def test_one_open_report_per_person_and_message(room, leader, officer, member):
    message = say(room, member)
    assert ChatApi(leader).report(message.pk).status_code == 204
    assert error(ChatApi(leader).report(message.pk, "other")) == (409, "already_reported")
    assert ChatApi(officer).report(message.pk).status_code == 204
    ChatMessageReport.objects.update(status="dismissed")
    assert ChatApi(leader).report(message.pk).status_code == 204


def test_daily_limit(room, leader, member, settings):
    settings.CHAT_REPORTS_PER_DAY = 2
    api = ChatApi(leader)
    for _ in range(2):
        assert api.report(say(room, member).pk).status_code == 204
    assert error(api.report(say(room, member).pk)) == (429, "too_many_reports")
    ChatMessageReport.objects.update(created_at=timezone.now() - timedelta(hours=25))
    assert api.report(say(room, member).pk).status_code == 204


def test_report_needs_a_known_reason_and_access(clan, room, leader, member):
    assert ChatApi(leader).report(say(room, member).pk, "boring").status_code == 422
    secret = say(make_room(clan, min_role="officer"), leader)
    assert error(ChatApi(member).report(secret.pk)) == (404, "message_not_found")


# --- The admin -----------------------------------------------------------------------------------


@pytest.fixture
def admin(client):
    client.force_login(UserFactory(is_staff=True, is_superuser=True))
    return client


def test_admin_can_delete_a_user_with_chat_rows(clan, room, leader, member, admin):
    mine, other = say(room, member, "mine"), say(room, leader)
    say(room, leader, reply_to=mine)
    ChatApi(member).read(room.pk, other.pk)
    ChatApi(member).report(other.pk)
    ChatApi(leader).report(mine.pk)
    url = reverse("admin:users_user_delete", args=[member.pk])
    assert admin.post(url, {"post": "yes"}).status_code == 302
    assert not User.objects.filter(pk=member.pk).exists()
    assert ChatMessage.objects.filter(room=room).count() == 2
    # Both stay: what they reported without their name.
    reports = ChatMessageReport.objects.order_by("pk").values_list("body_snapshot", "reporter")
    assert list(reports) == [(other.body, None), ("mine", leader.pk)]


@pytest.mark.parametrize("model", [ChatRoom, ChatMessage, ChatReadState, ChatMessageReport])
def test_admin_pages_open_and_delete_nothing(room, leader, member, admin, model):
    message = say(room, member)
    ChatApi(leader).read(room.pk, message.pk)
    ChatApi(leader).report(message.pk)
    row = model.objects.first()
    name = f"admin:chat_{model._meta.model_name}"
    assert admin.get(reverse(f"{name}_changelist"), {"q": ""}).status_code == 200
    assert admin.get(reverse(f"{name}_change", args=[row.pk])).status_code == 200
    delete_url = reverse(f"{name}_delete", args=[row.pk])
    assert admin.post(delete_url, {"post": "yes"}).status_code == 403
    assert model.objects.filter(pk=row.pk).exists()


def test_admin_decides_reports_and_deletes_messages(room, leader, member, admin):
    message = say(room, member)
    ChatApi(leader).report(message.pk)
    report = ChatMessageReport.objects.get()
    url = reverse("admin:chat_chatmessagereport_changelist")
    for action in ("delete_messages", "confirm_reports", "dismiss_reports"):
        admin.post(url, {"action": action, "_selected_action": [report.pk]})
    message.refresh_from_db()
    report.refresh_from_db()
    assert message.deleted_at is not None
    assert report.status == "confirmed"  # dismissing came too late
    assert report.resolved_by is not None
