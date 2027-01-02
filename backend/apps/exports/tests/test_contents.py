"""What is in the ZIP: everything of its owner, and nothing private of anybody else."""

import io
import json
import zipfile
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.chat.models import ChatMessageReport
from apps.chat.tests.helpers import main_room, say
from apps.clans.models import ClanApplication, ClanBan, ClanEvent
from apps.clans.tests.factories import add_user, make_clan
from apps.exports import contents, services
from apps.exports.models import DataExport
from apps.media.models import MediaUpload
from apps.moderation.models import IntegritySignal, MemberReport, Strike
from apps.notifications.models import Notification, NotificationChoice, PushSubscription
from apps.posts.models import OriginalProof, PollVote, Post, PostBookmark, PostComment, SoulShard
from apps.posts.tests.factories import PostFactory
from apps.tracker.models import UserProgress
from apps.tracker.tests.factories import SeriesFactory
from apps.users.models import Block, Follow, FollowRequest
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def links_to_users() -> set[str]:
    user = get_user_model()
    return {
        f"{model._meta.label}.{field.name}"
        for model in apps.get_models(include_auto_created=True)
        for field in model._meta.get_fields()
        if field.concrete and field.related_model is user
    }


def test_every_link_to_a_user_is_exported_or_left_out_on_purpose():
    exported = [link for section in contents.SECTIONS.values() for link in section.links]
    assert len(exported) == len(set(exported))
    assert not set(exported) & set(contents.LEFT_OUT)
    # Fails for a new model or field: add it to a section, or to LEFT_OUT with the reason.
    assert set(exported) | set(contents.LEFT_OUT) == links_to_users()


def test_every_column_of_the_account_is_exported_or_left_out_on_purpose():
    columns = {field.name for field in get_user_model()._meta.concrete_fields}
    assert set(contents.ACCOUNT_FIELDS) | set(contents.ACCOUNT_FIELDS_LEFT_OUT) == columns


def export_of(user, fake_r2) -> tuple[dict, dict[str, bytes]]:
    """The data and the other files in the ZIP."""
    export = DataExport.objects.create(user=user)
    services.build_export(export.pk)
    with zipfile.ZipFile(io.BytesIO(fake_r2.private[export.key])) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    return json.loads(files.pop("data.json")), files


def upload_of(user, name: str, fake_r2, kind=MediaUpload.Kind.POST, **fields) -> MediaUpload:
    files = fake_r2.private if kind == MediaUpload.Kind.PROOF else fake_r2.objects
    files[f"{name}.webp"] = name.encode()
    return MediaUpload.objects.create(
        owner=user, kind=kind, status="ready", result_key=f"{name}.webp", **fields
    )


@pytest.fixture
def private_bucket(settings, fake_r2):
    settings.R2_PRIVATE_BUCKET = "private-test"
    return fake_r2


def test_it_holds_what_the_person_wrote_chose_and_did(private_bucket):
    clan = make_clan(slug="alpha")
    me = add_user(clan, username="rin", bio="My bio")
    other = UserFactory(username="other")
    image = upload_of(me, "drawing", private_bucket)
    proof = upload_of(me, "sketch", private_bucket, MediaUpload.Kind.PROOF)
    post = PostFactory(author=me, title="My post", caption="My caption", image_upload=image)
    OriginalProof.objects.create(post=post, note="Drawn in June").uploads.add(proof)
    theirs = PostFactory(author=other)
    PostComment.objects.create(post=theirs, author=me, content="My comment")
    say(main_room(clan), me, "My message")
    PostBookmark.objects.create(user=me, post=theirs)
    SoulShard.objects.create(user=me, post=theirs)
    Follow.objects.create(follower=me, following=other)
    Follow.objects.create(follower=other, following=me)
    FollowRequest.objects.create(sender=me, target=UserFactory(username="asked"))
    Block.objects.create(blocker=me, blocked=UserFactory(username="annoying"))
    UserProgress.objects.create(user=me, series=SeriesFactory(title="Frieren"), unit=7)
    NotificationChoice.objects.create(user=me, group="comments", choice="off")
    ClanApplication.objects.create(clan=make_clan(slug="beta"), user=me, message="Let me in")

    data, files = export_of(me, private_bucket)
    assert (data["account"]["username"], data["account"]["bio"]) == ("rin", "My bio")
    assert data["account"]["email"] == me.email
    [own_post] = data["posts"]
    assert (own_post["title"], own_post["caption"]) == ("My post", "My caption")
    assert own_post["notes_to_prove_it_is_original"] == ["Drawn in June"]
    assert files[own_post["image"]] == b"drawing"
    assert sorted(files.values()) == [b"drawing", b"sketch"]
    assert [comment["content"] for comment in data["comments"]] == ["My comment"]
    assert [(m["body"], m["clan"]) for m in data["messages"]] == [("My message", "alpha")]
    assert [person["username"] for person in data["following"]] == ["other"]
    assert [person["username"] for person in data["followers"]] == ["other"]
    assert [person["username"] for person in data["follow_requests_sent"]] == ["asked"]
    assert [person["username"] for person in data["blocked_accounts"]] == ["annoying"]
    assert [saved["post"] for saved in data["saved_posts"]] == [str(theirs.public_id)]
    assert [given["post"] for given in data["soul_shards_given"]["posts"]] == [
        str(theirs.public_id)
    ]
    assert [(p["series"], p["unit"]) for p in data["progress"]] == [("Frieren", 7)]
    assert data["settings"]["notifications"] == [{"group": "comments", "choice": "off"}]
    assert [a["message"] for a in data["clans"]["applications"]] == ["Let me in"]
    assert data["missing_images"] == []


SECRET = "s3cret"


def test_it_holds_nothing_private_of_others(private_bucket):
    """Everything that others wrote or did around this person has SECRET in it."""
    clan = make_clan(slug="alpha")
    me = add_user(clan, username="rin")
    reporter = add_user(clan, username=f"{SECRET}_reporter", email=f"{SECRET}@example.com")
    blocker = UserFactory(username=f"{SECRET}_blocker")
    leaving = UserFactory(username=f"{SECRET}_leaving", deletion_requested_at=timezone.now())
    Block.objects.create(blocker=blocker, blocked=me)
    Follow.objects.create(follower=leaving, following=me)

    post = PostFactory(author=me, title="Mine")
    theirs = PostFactory(author=reporter, title=SECRET, caption=SECRET)
    option = theirs.poll_options.create(text=SECRET)
    PollVote.objects.create(post=theirs, option=option, user=me)
    PostBookmark.objects.create(user=me, post=theirs)
    their_comment = PostComment.objects.create(post=post, author=reporter, content=SECRET)
    mine = PostComment.objects.create(
        post=theirs, author=me, content="A reply", reply_to=their_comment
    )
    upload_of(reporter, SECRET, private_bucket)

    room = main_room(clan)
    their_message = say(room, reporter, SECRET)
    my_message = say(room, me, "An answer", reply_to=their_message)
    ChatMessageReport.objects.create(
        message=my_message, reporter=reporter, reason="spam", body_snapshot="An answer"
    )
    ChatMessageReport.objects.create(
        message=their_message, reporter=me, reason="spam", body_snapshot=SECRET
    )
    MemberReport.objects.create(
        reporter=reporter, about="person", person=me, reason="spam", note=SECRET
    )
    MemberReport.objects.create(
        reporter=me,
        about="comment",
        person=reporter,
        comment=their_comment,
        comment_snapshot=SECRET,
        reason="spam",
        note="My note",
        status="confirmed",
    )
    Strike.objects.create(
        user=me, reason=SECRET, expires_at=timezone.now() + timedelta(days=90), issued_by=reporter
    )
    IntegritySignal.objects.create(
        kind=IntegritySignal.Kind.values[0], subject_user=me, details={"why": SECRET}
    )
    ClanBan.objects.create(clan=make_clan(slug="beta"), user=me, reason=SECRET, banned_by=reporter)
    ClanEvent.objects.create(
        clan=clan, actor=me, target=reporter, kind="kicked", details={"note": SECRET}
    )
    Notification.objects.create(
        recipient=me, actor=reporter, post=theirs, kind="reply", data={"text": SECRET}
    )
    PushSubscription.objects.create(
        user=me,
        endpoint=f"https://push.test/{SECRET}",
        p256dh=SECRET,
        auth=SECRET,
        session_expires_at=timezone.now(),
    )

    data, files = export_of(me, private_bucket)
    assert files == {}
    # The sections are there, so this isn't green because they are empty.
    assert [c["content"] for c in data["comments"]] == [mine.content]
    assert [m["body"] for m in data["messages"]] == ["An answer"]
    assert [r["note"] for r in data["reports_made"]["people_and_comments"]] == ["My note"]
    assert len(data["reports_made"]["messages"]) == len(data["notifications"]) == 1
    assert len(data["poll_votes"]) == len(data["saved_posts"]) == 1
    text = json.dumps(data)
    for word in (SECRET, "confirmed", "strike", "trust"):
        assert word not in text.lower()


def test_a_file_that_is_gone_does_not_stop_the_rest(private_bucket):
    me = UserFactory()
    gone, kept = (upload_of(me, name, private_bucket) for name in ("gone", "kept"))
    del private_bucket.objects["gone.webp"]
    data, files = export_of(me, private_bucket)
    assert data["missing_images"] == [contents.image_path(gone)]
    assert list(files) == [contents.image_path(kept)]
    assert Post.objects.count() == 0
