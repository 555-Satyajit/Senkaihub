"""Which notifications are pushed, to whom, with what text. The push service is faked."""

import json
from datetime import timedelta
from unittest import mock

import pytest
import requests
from django.db import transaction
from django.utils import timezone
from pywebpush import WebPushException

from apps.clans.models import Clan
from apps.clans.tests.factories import add_user, make_clan
from apps.flags.models import FeatureFlag
from apps.notifications import push_delivery, services, tasks
from apps.notifications.models import Notification, NotificationChoice, PushSubscription
from apps.notifications.push_text import push_text
from apps.posts.models import Post
from apps.posts.services import add_comment
from apps.posts.tests.factories import PostFactory
from apps.users.follow_services import follow
from apps.users.tests.factories import UserFactory
from config.celery import app as celery_app

pytestmark = pytest.mark.django_db
Kind = Notification.Kind


class FakePushService:
    """Takes the place of pywebpush. `answers` has a status or an error for an address."""

    def __init__(self):
        self.sent: list[dict] = []
        self.answers: dict[str, int | Exception] = {}

    def __call__(self, subscription_info, data, **options):
        endpoint = subscription_info["endpoint"]
        self.sent.append({"endpoint": endpoint, **json.loads(data), "options": options})
        answer = self.answers.get(endpoint, 201)
        if isinstance(answer, Exception):
            raise answer
        if answer > 202:
            response = requests.Response()
            response.status_code = answer
            raise WebPushException(f"Push failed: {endpoint}", response=response)

    def endpoints(self) -> list[str]:
        return [push["endpoint"] for push in self.sent]


@pytest.fixture(autouse=True)
def service(monkeypatch, settings):
    settings.VAPID_PUBLIC_KEY = "public"
    settings.VAPID_PRIVATE_KEY = "the-private-key"
    settings.VAPID_SUBJECT = "mailto:push@example.com"
    fake = FakePushService()
    monkeypatch.setattr(push_delivery, "webpush", fake)
    return fake


@pytest.fixture
def run(django_capture_on_commit_callbacks):
    """Runs an action and everything that follows its commit, as on the real site."""

    def call(action, *args, **kwargs):
        with django_capture_on_commit_callbacks(execute=True):
            action(*args, **kwargs)

    return call


def _device(user, name="a") -> PushSubscription:
    return PushSubscription.objects.create(
        user=user,
        endpoint=f"https://push.test/{user.pk}/{name}",
        p256dh="p",
        auth="a",
        session_expires_at=timezone.now() + timedelta(days=14),
    )


def _notification(user, kind=Kind.CLAN_KICKED, **fields) -> Notification:
    return Notification.objects.create(recipient=user, kind=kind, **fields)


def _send(notification, device):
    push_delivery.send_push(notification.pk, device.pk)


def _no_retries():
    return mock.patch.object(tasks.send_push_task, "retry", side_effect=RuntimeError("retry"))


def test_a_comment_reaches_every_device_of_the_author(run, service):
    post, fan = PostFactory(title="Dragon"), UserFactory(display_name="Aki")
    devices = [_device(post.author, "a"), _device(post.author, "b")]
    _device(fan)
    run(add_comment, fan, post.public_id, "Nice")
    assert sorted(service.endpoints()) == [device.endpoint for device in devices]
    push = service.sent[0]
    assert (push["title"], push["body"]) == ("Aki", "commented on your post “Dragon”")
    assert push["url"] == f"/post/{post.public_id}"
    assert push["id"] == Notification.objects.get().pk
    assert push["tag"] == push["options"]["headers"]["Topic"] == post.public_id.hex
    assert len(push["tag"]) == 32
    assert push["options"]["ttl"] == 24 * 60 * 60
    assert push["options"]["timeout"]


def test_rolled_back_and_duplicate_send_nothing(run, service):
    fan, star = UserFactory(), UserFactory()
    _device(star)
    NotificationChoice.objects.create(user=star, group="followers", choice="popup")

    def rolled_back():
        with pytest.raises(RuntimeError), transaction.atomic():
            follow(fan, star.username)
            raise RuntimeError

    run(rolled_back)
    assert service.sent == []
    for _ in range(2):
        run(services.notify, [star.pk], Kind.FOLLOW, actor=fan, dedupe_key=f"follow:{fan.pk}")
    assert len(service.sent) == 1


def test_read_or_old_is_not_sent(service):
    user = UserFactory()
    device = _device(user)
    _send(_notification(user, read_at=timezone.now()), device)
    old = _notification(user)
    Notification.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=2))
    _send(old, device)
    assert service.sent == []


def test_post_hidden_before_sending_is_not_sent(service):
    clan = make_clan()
    member = add_user(clan)
    post = PostFactory(clan=clan, audience=Post.Audience.CLAN)
    notification, device = _notification(member, Kind.REPLY, post=post), _device(member)
    member.clan_memberships.all().delete()
    _send(notification, device)
    assert service.sent == []


def test_device_that_moved_to_somebody_else_gets_nothing_of_the_last_person(service):
    old, new = UserFactory(), UserFactory()
    notification, device = _notification(old), _device(old)
    PushSubscription.objects.filter(pk=device.pk).update(user=new)
    _send(notification, device)
    assert service.sent == []


def test_nothing_is_sent_or_kept_waiting_after_the_session_ends(service):
    user = UserFactory()
    notification, device = _notification(user), _device(user)
    device.session_expires_at = timezone.now() + timedelta(hours=1)
    device.save()
    _send(notification, device)
    assert 3500 < service.sent[0]["options"]["ttl"] <= 3600
    device.session_expires_at = timezone.now()
    device.save()
    _send(notification, device)
    assert len(service.sent) == 1


def test_deactivated_user_gets_nothing(service):
    user = UserFactory(is_active=False)
    _send(_notification(user), _device(user))
    assert service.sent == []


@pytest.mark.parametrize("off", ["flag", "parent flag", "keys"])
def test_bell_works_while_push_is_off(run, service, settings, off):
    if off == "keys":
        settings.VAPID_PRIVATE_KEY = ""
    else:
        key = "notifications.push" if off == "flag" else "notifications"
        FeatureFlag.objects.update_or_create(key=key, defaults={"is_enabled": False})
    user = UserFactory()
    device = _device(user)
    run(services.notify, [user.pk], Kind.CLAN_KICKED)
    _send(Notification.objects.get(), device)
    assert service.sent == []


def test_bell_works_while_the_queue_is_down(run, caplog):
    user = UserFactory()
    with mock.patch.object(tasks.send_pushes_task, "delay", side_effect=OSError):
        run(services.notify, [user.pk], Kind.CLAN_KICKED)
    assert Notification.objects.filter(recipient=user).exists()
    assert "Could not queue pushes" in caplog.text
    assert "Could not create" not in caplog.text


@pytest.mark.parametrize("status", [404, 410])
def test_dead_device_is_removed_and_the_others_still_get_it(run, service, status):
    user = UserFactory()
    dead, alive = _device(user, "dead"), _device(user, "alive")
    service.answers[dead.endpoint] = status
    run(services.notify, [user.pk], Kind.CLAN_KICKED)
    assert sorted(service.endpoints()) == sorted([dead.endpoint, alive.endpoint])
    assert PushSubscription.objects.get() == alive


@pytest.mark.parametrize("answer", [429, 500, 503, requests.ConnectionError("https://push.test/")])
def test_busy_service_is_tried_again_later(service, answer, caplog):
    user = UserFactory()
    device, notification = _device(user), _notification(user)
    service.answers[device.endpoint] = answer
    with _no_retries() as retry, pytest.raises(RuntimeError):
        tasks.send_push_task.run(notification.pk, device.pk)
    assert retry.call_args.kwargs == {"countdown": 30}
    # The last try gives up quietly and keeps the device.
    tasks.send_push_task.push_request(retries=tasks.PUSH_RETRIES)
    try:
        tasks.send_push_task.run(notification.pk, device.pk)
    finally:
        tasks.send_push_task.pop_request()
    assert "Gave up" in caplog.text
    assert "push.test" not in caplog.text
    assert PushSubscription.objects.exists()


@pytest.mark.parametrize("answer", [302, 400, 403, 413, ValueError("the-private-key")])
def test_other_failures_are_logged_without_secrets(service, answer, caplog):
    user = UserFactory()
    device = _device(user)
    service.answers[device.endpoint] = answer
    _send(_notification(user), device)
    assert f"device {device.pk}" in caplog.text
    assert "push.test" not in caplog.text
    assert "the-private-key" not in caplog.text


def test_pushes_have_a_queue_of_their_own():
    route = celery_app.amqp.router.route({}, tasks.send_push_task.name)
    assert route["queue"].name == "push"
    # Queues that share a key would each get every task.
    keys = [queue.routing_key for queue in celery_app.amqp.queues.values()]
    assert len(keys) == len(set(keys))


def test_redirects_are_not_followed():
    response = requests.Response()
    response.status_code = 307
    response.headers["Location"] = "http://localhost/"
    with push_delivery._NoRedirects() as session:
        assert list(session.resolve_redirects(response, requests.Request())) == []


def _view(**fields) -> dict:
    return {
        "kind": Kind.FOLLOW,
        "actor": {"username": "aki", "display_name": "Aki"},
        "clan": {"slug": "alpha", "name": "Alpha"},
        "post": {"public_id": "p1", "title": "Dragon"},
        "role": None,
        "invite_code": None,
        "is_new_leader": False,
        "has_bye": False,
        "war_outcome": None,
        "about": "comment",
        "is_upheld": True,
        "reason": "spam",
        **fields,
    }


# The same cases as the frontend's notification-view.test.ts.
EXPECTED = {
    Kind.FOLLOW: ("Aki started following you", "/profile/aki"),
    Kind.FOLLOW_REQUEST: ("Aki asked to follow you", "/settings?section=private"),
    Kind.COMMENT: ("Aki commented on your post “Dragon”", "/post/p1"),
    Kind.REPLY: ("Aki replied to you on “Dragon”", "/post/p1"),
    Kind.CLAN_APPLICATION: ("Aki asked to join Alpha", "/clan/alpha?tab=manage"),
    Kind.CLAN_ACCEPTED: ("Alpha accepted your application. Welcome!", "/clan/alpha"),
    Kind.CLAN_REJECTED: ("Alpha turned down your application", "/clan/alpha"),
    Kind.CLAN_INVITED: ("Aki invited you to join Alpha", None),
    Kind.CLAN_ROLE_CHANGED: ("Alpha made you something new", "/clan/alpha"),
    Kind.CLAN_KICKED: ("Alpha removed you from the clan", "/clan/alpha"),
    Kind.CLAN_LEADER_CHANGED: ("Alpha has a new leader", "/clan/alpha"),
    Kind.CLAN_DISBANDED: ("Alpha was disbanded", None),
    Kind.WAR_MATCHED: (
        "Alpha has an opponent in this clan war. Time to draw!",
        "/clan/alpha?tab=wars",
    ),
    Kind.WAR_CANCELLED: ("Alpha has no war this week: it was cancelled", "/clan/alpha?tab=wars"),
    Kind.WAR_RESULT: ("Alpha finished its clan war", "/clan/alpha?tab=wars"),
    Kind.REPORT_DECIDED: ("SenkaiHub agreed with your report", None),
    Kind.CONTENT_REMOVED: (
        "SenkaiHub removed your comment for spam. You can appeal through Support",
        "/support",
    ),
    Kind.EXPORT_READY: ("SenkaiHub has your data ready to download", "/settings?section=data"),
}


@pytest.mark.parametrize("kind", Kind.values)
def test_every_kind_has_text(kind):
    text = push_text(_view(kind=kind))
    assert (f"{text['title']} {text['body']}", text["url"]) == EXPECTED[kind]
    # Nothing it is about can be shown any more.
    bare = push_text(_view(kind=kind, actor=None, clan=None, post=None))
    assert bare["title"] in ("Someone", "A clan", "SenkaiHub")
    still_open = {Kind.CONTENT_REMOVED: "/support", Kind.EXPORT_READY: "/settings?section=data"}
    assert bare["url"] == still_open.get(kind)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"kind": Kind.WAR_MATCHED, "has_bye": True}, "has no opponent in this clan war and gets"),
        ({"kind": Kind.WAR_RESULT, "war_outcome": "win"}, "won its clan war!"),
        ({"kind": Kind.CLAN_ROLE_CHANGED, "role": "officer"}, "made you an officer"),
        ({"kind": Kind.CLAN_LEADER_CHANGED, "is_new_leader": True}, "is yours to lead now"),
        ({"kind": Kind.CLAN_APPLICATION, "clan": None}, "asked to join your clan"),
        ({"kind": Kind.REPORT_DECIDED, "is_upheld": False}, "found nothing against the rules in"),
        (
            {"kind": Kind.CONTENT_REMOVED, "about": "message", "reason": "other"},
            "removed your message for breaking the community guidelines.",
        ),
    ],
)
def test_details_of_the_text(fields, expected):
    assert push_text(_view(**fields))["body"].startswith(expected)


def test_invite_links_to_its_own_page():
    text = push_text(_view(kind=Kind.CLAN_INVITED, invite_code="a/b"))
    assert text["url"] == "/invite/a%2Fb"


def test_suspended_clan_is_named_to_its_members_only(service):
    clan = make_clan()
    member, outsider = add_user(clan), UserFactory()
    Clan.objects.filter(pk=clan.pk).update(status=Clan.Status.SUSPENDED)
    for user in (member, outsider):
        _send(_notification(user, Kind.CLAN_REJECTED, clan=clan), _device(user))
    assert [push["title"] for push in service.sent] == [clan.name, "A clan"]


def test_long_text_stays_under_the_limit(service):
    author = UserFactory()
    post = PostFactory(author=author, title="語" * 200)
    actor = UserFactory(display_name="🔥" * 50)
    _send(_notification(author, Kind.COMMENT, post=post, actor=actor), _device(author))
    push = service.sent[0]
    assert "…”" in push["body"]
    del push["options"]
    assert len(json.dumps(push, ensure_ascii=False).encode()) < 3000
