"""The daily task that erases accounts after the 30 days: what goes, what stays, and going on after
a failure. Coming back after a ban is in apps/moderation/tests/test_kept_records.py."""

from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from botocore.exceptions import BotoCoreError
from django.apps import apps
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.chat.models import ChatMessage, ChatMessageReport
from apps.chat.tests.helpers import main_room, say
from apps.clans.models import Clan
from apps.clans.tests.factories import ClanMembershipFactory, make_clan
from apps.exports.models import DataExport
from apps.media import storage
from apps.media.models import MediaUpload
from apps.media.services import purge_leftover_files
from apps.moderation.member_report_services import resolve_member_report
from apps.moderation.models import ClanReport, IntegritySignal, MemberReport, Report
from apps.moderation.report_services import report_weight
from apps.notifications.models import Notification
from apps.posts import services as posts
from apps.posts import shard_store
from apps.posts.apex_selectors import get_hall_of_fame
from apps.posts.models import (
    HallOfFameEntry,
    OriginalProof,
    PollOption,
    Post,
    PostBookmark,
    PostComment,
    SoulShard,
)
from apps.posts.tasks import flush_comment_soul_shards_task, flush_soul_shards_task
from apps.posts.tests.factories import PostFactory
from apps.users import erase_services, selectors
from apps.users.deletion_services import keep_account
from apps.users.models import Block, Follow, FollowRequest, User
from apps.users.tasks import erase_deleted_accounts_task
from apps.users.tests.factories import UserFactory
from apps.wars.models import War, WarDuel, WarEntry, WarMatch, WarSeason, WarTheme, WarVote
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db

MEDIA = "https://media.test"
# Long and odd enough that finding it anywhere means that it is theirs.
GONE_ID = 918273645
GONE_WORDS = (str(GONE_ID), "gone_rin", "gone@rin.test", "googlegone", "Gone Rin", "gonetitle")


def _due(**fields) -> User:
    return UserFactory(deletion_requested_at=timezone.now() - timedelta(days=31), **fields)


def _erase(capture) -> int:
    with capture(execute=True):
        return erase_deleted_accounts_task()


def _upload(owner, kind, bucket: dict, **fields) -> MediaUpload:
    upload = MediaUpload(owner=owner, kind=kind, status="ready", claimed_at=timezone.now())
    upload.result_key = f"{kind}s/{owner.pk}/{upload.pk.hex}.webp"
    upload.thumb_key = f"{kind}s/{owner.pk}/{upload.pk.hex}_thumb.webp"
    for name, value in fields.items():
        setattr(upload, name, value)
    upload.save()
    bucket[upload.result_key] = bucket[upload.thumb_key] = b"image"
    return upload


def _post_with_image(author, r2, **fields) -> Post:
    upload = _upload(author, "post", r2.objects)
    return PostFactory(
        author=author,
        image_upload=upload,
        image_url=f"{MEDIA}/{upload.result_key}",
        thumbnail_url=f"{MEDIA}/{upload.thumb_key}",
        **fields,
    )


def _leftovers() -> list[str]:
    """Every column of every table that still has the person in it."""
    found = []
    for model in apps.get_models(include_auto_created=True):
        for row in model._base_manager.values():
            found += [
                f"{model.__name__}.{name}: {value}"
                for name, value in row.items()
                if any(word.lower() in str(value).lower() for word in GONE_WORDS)
            ]
    return found


def _in_cache(valkey) -> list[str]:
    everything = [f"{key} {value}" for key, value in valkey.data.items()]
    everything += [f"{key} {cache.get(key.split(':', 2)[2])}" for key in list(cache._cache)]
    # These run out within minutes: limits on commenting, and "this profile changed just now".
    short = ("comment_rl:", "comment_dup:", "profile:gone_rin:ver")
    return [
        entry
        for entry in everything
        if any(word in entry for word in GONE_WORDS) and not any(key in entry for key in short)
    ]


def _fill(rin: User, friend: User, r2, valkey) -> dict:
    """Something of theirs everywhere, next to the same of somebody else's."""
    now = timezone.now()
    clan = make_clan(slug="alpha")
    for person in (rin, friend):
        ClanMembershipFactory(clan=clan, user=person)
    Clan.objects.filter(pk=clan.pk).update(member_count=3)
    EmailAddress.objects.create(user=rin, email=rin.email)
    SocialAccount.objects.create(user=rin, provider="google", uid="googlegone", extra_data={})
    Client().force_login(rin)
    Follow.objects.create(follower=rin, following=friend)
    Follow.objects.create(follower=friend, following=rin)
    FollowRequest.objects.create(sender=rin, target=UserFactory())
    Block.objects.create(blocker=rin, blocked=UserFactory())

    theirs = _post_with_image(rin, r2, title="gonetitle", is_spoiler=True)
    old = f"{MEDIA}/posts/{rin.pk}/old.webp"  # from before uploads were recorded
    r2.objects[f"posts/{rin.pk}/old.webp"] = b"image"
    PostFactory(author=rin, title="gonetitle too", image_url=old)
    proof = OriginalProof.objects.create(post=theirs)
    proof.uploads.add(_upload(rin, "proof", r2.private))
    friends = _post_with_image(friend, r2)
    _upload(rin, "banner", r2.objects)
    crest = _upload(rin, "clan_crest", r2.objects)
    Clan.objects.filter(pk=clan.pk).update(
        crest_upload=crest, crest_url=f"{MEDIA}/{crest.result_key}"
    )
    export = DataExport.objects.create(user=rin, status="ready", expires_at=now)
    r2.private[export.key] = b"zip"

    yes = PollOption.objects.create(post=friends, text="Yes")
    first = posts.add_comment(friend, friends.public_id, "first")
    answer = posts.add_comment(rin, friends.public_id, "I am gonetitle", reply_to_id=first.pk)
    posts.add_comment(friend, friends.public_id, "and me", reply_to_id=answer.pk)
    on_theirs = posts.add_comment(friend, theirs.public_id, "nice")
    for person in (rin, friend):
        posts.vote_poll(person, friends.public_id, yes.pk)
        posts.toggle_soul_shard(person, friends.public_id)
        posts.toggle_bookmark(person, friends.public_id)
    posts.toggle_soul_shard(friend, theirs.public_id)
    posts.toggle_comment_soul_shard(rin, first.pk)
    posts.toggle_comment_soul_shard(rin, on_theirs.pk)
    flush_soul_shards_task()
    flush_comment_soul_shards_task()

    message, kept_message = (
        say(main_room(clan), rin, "gonetitle"),
        say(main_room(clan), friend, "x"),
    )
    ChatMessageReport.objects.create(message=message, reporter=friend, body_snapshot="gonetitle")
    ChatMessageReport.objects.create(message=kept_message, reporter=rin, body_snapshot="x")
    MemberReport.objects.create(
        reporter=friend, person=rin, about="comment", comment=answer, comment_snapshot="gonetitle"
    )
    MemberReport.objects.create(reporter=rin, person=friend, about="person", reason="spam")
    Report.objects.create(reporter=rin, post=friends, reason="spam")
    ClanReport.objects.create(reporter=rin, clan=clan, reason="spam")
    Signal = IntegritySignal
    Signal.objects.create(kind="nsfw", severity="high", post=theirs, subject_user=rin)
    Signal.objects.create(
        kind="duplicate_image", severity="high", post=friends, details={"by": rin.username}
    )
    Signal.objects.create(
        kind="shard_anomaly",
        severity="medium",
        post=friends,
        details={
            "checks": ["ring", "ip"],
            "ring": {"accounts": 2, "users": [7, rin.pk]},
            "ip": {"clusters": [[rin.pk, 8]]},
        },
    )
    Notification.objects.create(
        recipient=friend, kind="leader_changed", clan=clan, data={"leader_id": rin.pk}
    )
    for thing in (rin, theirs):
        LogEntry.objects.create(
            user=friend,
            content_type=ContentType.objects.get_for_model(thing),
            object_id=str(thing.pk),
            object_repr=str(thing),
            action_flag=CHANGE,
        )
    Post.objects.filter(pk=friends.pk).update(apex_status_reason=f"admin {rin.username}: fine")
    for rank, post in ((1, theirs), (2, friends)):
        HallOfFameEntry.objects.create(
            period_type="weekly", period_key="2026-W10", rank=rank, post=post, author=post.author,
            score=5, shards=4, comments=3, clan=clan, clan_name=clan.name, clan_tag=clan.tag,
            snapshot={
                "title": post.title, "image_url": post.image_url,
                "thumbnail_url": post.thumbnail_url, "is_spoiler": post.is_spoiler,
                "category_slug": post.category.slug, "category_name": post.category.name,
                "author_username": post.author.username,
                "author_display_name": post.author.display_name, "author_avatar_url": "",
            },
        )  # fmt: skip
    get_hall_of_fame(viewer=friend, period_key="2026-W10")  # cached, with the name
    selectors.public_profile(rin.username)
    return {
        "clan": clan, "friends": friends, "theirs": theirs, "first": first, "yes": yes,
    }  # fmt: skip


def _war(rin: User, friend: User, r2) -> WarDuel:
    now = timezone.now()
    war = War.objects.create(
        season=WarSeason.objects.create(number=1, starts_at=now, ends_at=now + timedelta(days=60)),
        theme=WarTheme.objects.create(title="Rain"),
        number=1,
        status=War.Status.PUBLISHED,
        starts_at=now - timedelta(days=50),
        registration_closes_at=now - timedelta(days=49),
        submissions_close_at=now - timedelta(days=46),
        voting_closes_at=now - timedelta(days=44),
        results_at=now - timedelta(days=43),
    )
    clans = make_clan(), make_clan()
    entries = [
        WarEntry.objects.create(war=war, clan=clan, artist=artist, slot=1)
        for clan, artist in zip(clans, (rin, friend), strict=True)
    ]
    r2.objects["wars/blind.webp"] = b"image"
    WarEntry.objects.filter(pk=entries[0].pk).update(blind_image_url=f"{MEDIA}/wars/blind.webp")
    match = WarMatch.objects.create(war=war, clan_a=clans[0], clan_b=clans[1], result="a")
    duel = WarDuel.objects.create(
        match=match, slot=1, entry_a=entries[0], entry_b=entries[1], result="a"
    )
    WarVote.objects.create(duel=duel, voter=rin, choice="a", ip_hash="abc")
    return duel


@pytest.fixture
def rin():
    return UserFactory(
        pk=GONE_ID, username="gone_rin", email="gone@rin.test", display_name="Gone Rin"
    )


@pytest.fixture
def friend():
    return UserFactory(username="kuro")


def _ask_31_days_ago(user: User) -> None:
    User.objects.filter(pk=user.pk).update(
        deletion_requested_at=timezone.now() - timedelta(days=31)
    )


@pytest.fixture
def erased(rin, friend, fake_r2, fake_valkey, settings, django_capture_on_commit_callbacks):
    settings.R2_PRIVATE_BUCKET = "private"
    with django_capture_on_commit_callbacks(execute=True):
        made = _fill(rin, friend, fake_r2, fake_valkey)
    made["duel"] = _war(rin, friend, fake_r2)
    assert len(_leftovers()) > 30 and _in_cache(fake_valkey)  # so the search does find things
    _ask_31_days_ago(rin)
    assert _erase(django_capture_on_commit_callbacks) == 1
    flush_soul_shards_task()
    flush_comment_soul_shards_task()
    return made


def test_nothing_of_them_is_left(erased, fake_r2, fake_valkey):
    assert _leftovers() == []
    assert _in_cache(fake_valkey) == []
    files = [*fake_r2.objects, *fake_r2.private]
    assert [key for key in files if str(GONE_ID) in key] == []
    assert fake_r2.private == {} and "wars/blind.webp" not in fake_r2.objects
    assert not Session.objects.exists()


def test_what_others_have_stays_and_is_counted_right(erased, friend, fake_r2):
    post, first = erased["friends"], erased["first"]
    post.refresh_from_db()
    first.refresh_from_db()
    friend.refresh_from_db()
    erased["yes"].refresh_from_db()
    assert (post.likes_count, post.comments_count, erased["yes"].votes_count) == (1, 2, 1)
    assert (first.like_count, first.reply_count) == (0, 0)
    assert friend.shards_earned == 0  # both comment shards were theirs
    assert [c.content for c in PostComment.objects.order_by("pk")] == ["first", "and me"]
    assert selectors.follow_counts(friend.pk) == (0, 0)
    assert list(PostBookmark.objects.values_list("user", flat=True)) == [friend.pk]
    assert [m.body for m in ChatMessage.objects.all()] == ["x"]
    assert storage.key_from_public_url(post.image_url) in fake_r2.objects
    erased["clan"].refresh_from_db()
    assert erased["clan"].member_count == 2


def test_the_clan_keeps_its_crest(erased, fake_r2):
    clan = erased["clan"]
    clan.refresh_from_db()
    key = storage.key_from_public_url(clan.crest_url)
    assert fake_r2.objects[key] == b"image"
    assert (clan.crest_upload.owner, clan.crest_upload.result_key) == (None, key)
    purge_leftover_files()
    assert key in fake_r2.objects


def test_results_stay_without_the_name(erased, friend):
    first, second = get_hall_of_fame(viewer=friend, period_key="2026-W10")["entries"]
    assert (first["rank"], first["score"], first["shards"]) == (1, 5, 4)
    assert first["snapshot"] == {
        "is_spoiler": True,
        "category_slug": erased["theirs"].category.slug,
        "category_name": erased["theirs"].category.name,
    }
    assert first["clan"]["name"] == erased["clan"].name
    assert second["snapshot"]["author_username"] == "kuro"
    duel = erased["duel"]
    duel.refresh_from_db()
    assert (duel.result, duel.entry_a.artist, duel.entry_b.artist) == ("a", None, friend)
    vote = WarVote.objects.get()
    assert (vote.voter, vote.choice, vote.ip_hash) == (None, "a", "")


def test_reports_about_them_go_and_their_own_stay_without_a_name(erased, friend):
    assert [(r.person, r.reporter) for r in MemberReport.objects.all()] == [(friend, None)]
    assert [(r.body_snapshot, r.reporter) for r in ChatMessageReport.objects.all()] == [("x", None)]
    assert [r.reporter for r in (*Report.objects.all(), *ClanReport.objects.all())] == [None, None]
    duplicate, anomaly = IntegritySignal.objects.order_by("pk")
    assert duplicate.details == {"by": "a deleted account"}
    assert anomaly.details["ring"] == {"accounts": 2, "users": [7]}
    assert anomaly.details["ip"] == {"clusters": [[8]]}
    erased["friends"].refresh_from_db()
    assert erased["friends"].apex_status_reason == "admin a deleted account: fine"


def test_an_erased_reporter_does_not_silence_the_others():
    """SQL's NOT IN finds nothing at all once there is a null in the list."""
    post = PostFactory()
    dismissed = IntegritySignal.objects.create(
        kind="report", severity="medium", post=post, status="dismissed"
    )
    Report.objects.create(reporter=None, post=post, reason="spam", signal=dismissed)
    Report.objects.create(reporter=UserFactory(trust_level=2), post=post, reason="spam")
    assert report_weight(Report.objects.filter(post=post), post) == 1


def test_deciding_on_a_report_whose_reporter_is_gone(admin_client):
    report = MemberReport.objects.create(
        reporter=None, person=UserFactory(), about="person", reason="spam"
    )
    assert resolve_member_report(report.pk, confirmed=True, by=UserFactory())
    for model in ("moderation_memberreport", "moderation_report", "chat_chatmessagereport"):
        assert admin_client.get(reverse(f"admin:{model}_changelist")).status_code == 200


@pytest.mark.parametrize(("days", "stays"), [(None, True), (29, True), (30, False), (31, False)])
def test_only_after_the_thirty_days(days, stays):
    asked = days and timezone.now() - timedelta(days=days)
    user = UserFactory(deletion_requested_at=asked)
    assert erase_deleted_accounts_task() == (0 if stays else 1)
    assert User.objects.filter(pk=user.pk).exists() is stays


def test_kept_on_day_29_it_has_everything(django_capture_on_commit_callbacks):
    user = UserFactory(deletion_requested_at=timezone.now() - timedelta(days=29))
    post, friend = PostFactory(author=user), UserFactory()
    SoulShard.objects.create(post=PostFactory(), user=user)
    Follow.objects.create(follower=friend, following=user)
    _erase(django_capture_on_commit_callbacks)
    keep_account(user)
    user.refresh_from_db()
    assert user.deletion_requested_at is None
    assert Post.objects.filter(pk=post.pk).exists()
    assert SoulShard.objects.filter(user=user).exists()
    assert selectors.follow_counts(user.pk) == (1, 0)


def test_too_late_to_keep_it_on_day_31():
    user = _due()
    with pytest.raises(RuleViolation) as refused:
        keep_account(user)
    assert refused.value.code == "deletion_final"


def test_a_file_that_will_not_go_is_tried_again(
    fake_r2, monkeypatch, settings, django_capture_on_commit_callbacks
):
    settings.R2_PRIVATE_BUCKET = "private"
    user = _due()
    posts_made = [_post_with_image(user, fake_r2) for _ in range(3)]
    export = DataExport.objects.create(user=user, status="ready", expires_at=timezone.now())
    fake_r2.private[export.key] = b"zip"
    stuck = posts_made[1].image_upload.result_key
    delete = storage.delete

    def fail_for_one(key, *, private=False):
        if key in (stuck, export.key):
            raise BotoCoreError
        delete(key, private=private)

    monkeypatch.setattr(storage, "delete", fail_for_one)
    assert _erase(django_capture_on_commit_callbacks) == 0
    # Nothing that knows a file is gone before the file is.
    assert list(fake_r2.objects) == [stuck] and list(fake_r2.private) == [export.key]
    assert MediaUpload.objects.get(result_key=stuck).owner == user
    assert DataExport.objects.get().user == user

    monkeypatch.setattr(storage, "delete", delete)
    assert _erase(django_capture_on_commit_callbacks) == 1
    assert fake_r2.objects == fake_r2.private == {}
    assert not User.objects.filter(pk=user.pk).exists()
    assert not MediaUpload.objects.exists() and not DataExport.objects.exists()


def test_it_goes_on_after_stopping_halfway(monkeypatch, django_capture_on_commit_callbacks):
    user, author = _due(), UserFactory()
    liked = [PostFactory(author=author) for _ in range(3)]
    for post in liked:
        SoulShard.objects.create(post=post, user=user, counts_for_apex=True)
    Post.objects.update(likes_count=1, apex_shards_count=1)
    User.objects.filter(pk=author.pk).update(shards_earned=3)
    take_back = erase_services.post_erasing._take_back_shard

    def fail_at_the_last(user, post_id):
        if post_id == liked[2].pk:
            raise RuntimeError
        take_back(user, post_id)

    monkeypatch.setattr(erase_services.post_erasing, "_take_back_shard", fail_at_the_last)
    assert _erase(django_capture_on_commit_callbacks) == 0
    author.refresh_from_db()
    assert author.shards_earned == 1  # what was done counts already

    monkeypatch.setattr(erase_services.post_erasing, "_take_back_shard", take_back)
    assert _erase(django_capture_on_commit_callbacks) == 1
    author.refresh_from_db()
    assert author.shards_earned == 0
    assert set(Post.objects.values_list("likes_count", "apex_shards_count")) == {(0, 0)}
    assert _erase(django_capture_on_commit_callbacks) == 0  # nobody is left


def test_one_broken_account_does_not_stop_the_others(
    monkeypatch, caplog, django_capture_on_commit_callbacks
):
    users = [_due() for _ in range(3)]
    erase = erase_services.delete_sessions

    def fail_for_the_second(user):
        if user.pk == users[1].pk:
            raise RuntimeError("broken")
        erase(user)

    monkeypatch.setattr(erase_services, "delete_sessions", fail_for_the_second)
    assert _erase(django_capture_on_commit_callbacks) == 2
    assert list(User.objects.filter(pk__in=[u.pk for u in users])) == [users[1]]
    assert f"Could not erase account {users[1].pk}" in caplog.text


def test_a_picture_somebody_else_uses_stays(fake_r2, django_capture_on_commit_callbacks):
    """Addresses could be typed in once, so an old post may show another person's file."""
    user, other = _due(), UserFactory()
    shared, theirs = "posts/1/shared.webp", _post_with_image(other, fake_r2)
    fake_r2.objects[shared] = b"image"
    PostFactory(author=other, image_url=f"{MEDIA}/{shared}")
    for url in (f"{MEDIA}/{shared}", theirs.image_url, "https://elsewhere.test/a.png"):
        PostFactory(author=user, image_url=url)
    before = dict(fake_r2.objects)
    assert _erase(django_capture_on_commit_callbacks) == 1
    assert fake_r2.objects == before


def test_shards_that_only_valkey_knows_go_too(fake_valkey, django_capture_on_commit_callbacks):
    user, post = _due(), PostFactory()
    fake_valkey.sadd(shard_store.post_key(post.pk), shard_store.SEEDED, user.pk)
    _erase(django_capture_on_commit_callbacks)
    assert shard_store.members(fake_valkey, shard_store.post_key(post.pk)) == set()
