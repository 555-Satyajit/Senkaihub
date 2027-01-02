"""Who is notified of what: each action tells each person once, and nobody about themselves."""

from unittest import mock

import pytest
from django.db import IntegrityError, transaction

from apps.clans import application_services, membership_services, role_services
from apps.clans.models import Clan, ClanApplication, ClanRole
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.notifications import services
from apps.notifications.models import Notification
from apps.posts.services import add_comment
from apps.posts.tests.factories import PostFactory
from apps.users.follow_services import follow, unfollow
from apps.users.models import Follow
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
Kind = Notification.Kind


@pytest.fixture
def sent(django_capture_on_commit_callbacks):
    """Runs an action as its own transaction; returns (recipient, kind) for what it created."""

    def run(action, *args, **kwargs):
        before = set(Notification.objects.values_list("pk", flat=True))
        with django_capture_on_commit_callbacks(execute=True):
            action(*args, **kwargs)
        new = Notification.objects.exclude(pk__in=before)
        return sorted((n.recipient_id, n.kind) for n in new)

    return run


def _to(*users, kind):
    return sorted((user.pk, kind) for user in users)


def _applicant(clan, sent):
    user = UserFactory()
    notified = sent(application_services.join_clan, user, clan.slug)
    return user, ClanApplication.objects.get(clan=clan, user=user), notified


def test_follow_notifies_once_ever(sent):
    fan, star = UserFactory(), UserFactory()
    assert sent(follow, fan, star.username) == _to(star, kind=Kind.FOLLOW)
    assert sent(follow, fan, star.username) == []
    unfollow(fan, star.username)
    assert sent(follow, fan, star.username) == []


def test_comment_and_reply(sent):
    post = PostFactory()
    fan, other = UserFactory(), UserFactory()
    assert sent(add_comment, fan, post.public_id, "Nice") == _to(post.author, kind=Kind.COMMENT)
    parent = post.comments.get()
    # A third person replies: the comment's author and the post's author hear of it differently.
    assert sent(add_comment, other, post.public_id, "Agreed", parent.pk) == sorted(
        _to(fan, kind=Kind.REPLY) + _to(post.author, kind=Kind.COMMENT)
    )
    # The post's author replies: only the comment's author.
    assert sent(add_comment, post.author, post.public_id, "Thanks", parent.pk) == _to(
        fan, kind=Kind.REPLY
    )


def test_reply_to_the_posts_author_notifies_them_once(sent):
    post, fan = PostFactory(), UserFactory()
    assert sent(add_comment, post.author, post.public_id, "First") == []
    parent = post.comments.get()
    assert sent(add_comment, fan, post.public_id, "Hi", parent.pk) == _to(
        post.author, kind=Kind.REPLY
    )


def test_application_goes_to_reviewers_only_and_once_a_day(sent):
    clan = make_clan()
    officer = add_user(clan, ClanRole.OFFICER)
    add_user(clan)
    applicant, _, notified = _applicant(clan, sent)
    assert notified == _to(leader_of(clan), officer, kind=Kind.CLAN_APPLICATION)
    application_services.cancel_application(applicant, clan.slug)
    assert sent(application_services.join_clan, applicant, clan.slug) == []


def test_accepted_and_rejected(sent):
    clan = make_clan()
    leader = leader_of(clan)
    first, application, _ = _applicant(clan, sent)
    assert sent(application_services.accept_application, leader, clan.slug, application.pk) == _to(
        first, kind=Kind.CLAN_ACCEPTED
    )
    second, application, _ = _applicant(clan, sent)
    assert sent(application_services.reject_application, leader, clan.slug, application.pk) == _to(
        second, kind=Kind.CLAN_REJECTED
    )
    assert Notification.objects.get(kind=Kind.CLAN_REJECTED).actor is None


def test_role_changed(sent):
    clan = make_clan()
    member = add_user(clan)
    change = (leader_of(clan), clan.slug, member.username, ClanRole.OFFICER)
    assert sent(role_services.change_role, *change) == _to(member, kind=Kind.CLAN_ROLE_CHANGED)
    assert sent(role_services.change_role, *change) == []  # already an officer


def test_kicked_or_banned_without_naming_the_officer(sent):
    clan = make_clan()
    leader, kicked, banned = leader_of(clan), add_user(clan), add_user(clan)
    assert sent(role_services.kick_member, leader, clan.slug, kicked.username) == _to(
        kicked, kind=Kind.CLAN_KICKED
    )
    assert sent(role_services.ban_user, leader, clan.slug, banned.username) == _to(
        banned, kind=Kind.CLAN_KICKED
    )
    assert sent(role_services.ban_user, leader, clan.slug, UserFactory().username) == []
    assert not Notification.objects.filter(actor__isnull=False).exists()


def test_leader_changed_goes_to_all_members(sent):
    clan = make_clan()
    old, new, member = leader_of(clan), add_user(clan), add_user(clan)
    assert sent(role_services.transfer_leadership, old, clan.slug, new.username) == _to(
        new, member, kind=Kind.CLAN_LEADER_CHANGED
    )


def test_disbanded_goes_to_all_members(sent):
    clan = make_clan()
    leader, member = leader_of(clan), add_user(clan)
    assert sent(role_services.disband, leader, clan.slug, confirm_name=clan.name) == _to(
        member, kind=Kind.CLAN_DISBANDED
    )


def test_last_member_leaving_notifies_nobody(sent):
    clan = make_clan()
    assert sent(membership_services.leave_clan, leader_of(clan), clan.slug) == []


def test_rollback_creates_none(sent):
    fan, star = UserFactory(), UserFactory()

    def rolled_back():
        with pytest.raises(RuntimeError), transaction.atomic():
            follow(fan, star.username)
            raise RuntimeError

    assert sent(rolled_back) == []


def test_skips_recipients_who_are_gone(sent):
    user, gone = UserFactory(), UserFactory()

    def action():
        services.notify([user.pk, gone.pk], Kind.FOLLOW)
        gone.delete()

    assert sent(action) == _to(user, kind=Kind.FOLLOW)


def test_one_bad_row_doesnt_cost_the_others(sent):
    first, second = UserFactory(), UserFactory()
    insert = services._insert

    def failing(rows):
        if any(row.recipient_id == first.pk for row in rows):
            raise IntegrityError
        insert(rows)

    with mock.patch.object(services, "_insert", failing):
        assert sent(services.notify, [first.pk, second.pk], Kind.FOLLOW) == _to(
            second, kind=Kind.FOLLOW
        )


def test_failure_is_logged_not_raised(sent, caplog):
    fan, star = UserFactory(), UserFactory()
    with mock.patch.object(services, "_insert", side_effect=RuntimeError):
        assert sent(follow, fan, star.username) == []
    assert "Could not create follow notifications" in caplog.text
    assert Follow.objects.filter(follower=fan, following=star).exists()


def test_deleting_the_subject_deletes_the_notification(sent):
    post, clan = PostFactory(), make_clan()
    sent(add_comment, UserFactory(), post.public_id, "Nice")
    sent(services.notify, [UserFactory().pk], Kind.CLAN_INVITED, clan=clan)
    post.delete()
    Clan.objects.filter(pk=clan.pk).delete()
    assert not Notification.objects.exists()
