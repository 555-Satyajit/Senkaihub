import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.messages.storage.fallback import FallbackStorage
from django.test import RequestFactory

from apps.media.models import MediaUpload
from apps.moderation.admin import IntegritySignalAdmin
from apps.moderation.models import IntegritySignal
from apps.moderation.selectors import open_signal_counts, open_signals_for_post
from apps.moderation.services import attach_upload_signals, record_signal, resolve_signal
from apps.moderation.signals import integrity_signal_resolved
from apps.posts.models import Post, PostCategory
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db

Kind = IntegritySignal.Kind
Severity = IntegritySignal.Severity


@pytest.fixture
def post():
    category = PostCategory.objects.create(name="Fan Art", slug="fan-art")
    return Post.objects.create(author=UserFactory(), category=category, title="A post")


@pytest.fixture
def upload():
    return MediaUpload.objects.create(
        owner=UserFactory(), kind=MediaUpload.Kind.BANNER, content_type="image/png", source_key="k"
    )


@pytest.fixture
def resolved_calls():
    calls = []

    def receiver(sender, integrity_signal, **kwargs):
        calls.append(integrity_signal)

    integrity_signal_resolved.connect(receiver)
    yield calls
    integrity_signal_resolved.disconnect(receiver)


def test_record_signal_twice_with_same_dedupe_key_creates_one_row_and_merges_details(post):
    first = record_signal(
        kind=Kind.DUPLICATE_IMAGE,
        severity=Severity.HIGH,
        post=post,
        details={"match": 1},
        dedupe_key="dhash:abc",
    )
    second = record_signal(
        kind=Kind.DUPLICATE_IMAGE,
        severity=Severity.HIGH,
        post=post,
        details={"distance": 3},
        dedupe_key="dhash:abc",
    )

    assert first.pk == second.pk
    assert IntegritySignal.objects.count() == 1
    assert IntegritySignal.objects.get().details == {"match": 1, "distance": 3}


def test_same_dedupe_key_on_another_kind_or_post_is_a_new_row(post):
    other = Post.objects.create(author=post.author, category=post.category, title="Other")
    record_signal(kind=Kind.NSFW, severity=Severity.LOW, post=post, dedupe_key="k")
    record_signal(kind=Kind.AI_METADATA, severity=Severity.LOW, post=post, dedupe_key="k")
    record_signal(kind=Kind.NSFW, severity=Severity.LOW, post=other, dedupe_key="k")
    assert IntegritySignal.objects.count() == 3


def test_record_signal_without_dedupe_key_always_creates(post):
    record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    assert IntegritySignal.objects.count() == 2


def test_record_signal_dedupes_per_upload(upload):
    a = record_signal(kind=Kind.NSFW, severity=Severity.HIGH, upload=upload, dedupe_key="nsfw")
    b = record_signal(kind=Kind.NSFW, severity=Severity.HIGH, upload=upload, dedupe_key="nsfw")
    assert a.pk == b.pk


def test_record_signal_rejects_unknown_kind_and_dedupe_without_target(post):
    with pytest.raises(ValueError):
        record_signal(kind="bogus", severity=Severity.LOW, post=post)
    with pytest.raises(ValueError):
        record_signal(kind=Kind.REPORT, severity=Severity.LOW, dedupe_key="k")


def test_attach_upload_signals_moves_them_onto_the_post(upload, post):
    record_signal(kind=Kind.NSFW, severity=Severity.HIGH, upload=upload, dedupe_key="nsfw")
    record_signal(kind=Kind.AI_METADATA, severity=Severity.MEDIUM, upload=upload)

    assert attach_upload_signals(upload, post) == 2
    assert set(IntegritySignal.objects.values_list("post_id", flat=True)) == {post.id}
    assert attach_upload_signals(upload, post) == 0


def test_resolve_signal_sends_integrity_signal_resolved_exactly_once(post, resolved_calls):
    admin_user = UserFactory(is_staff=True)
    signal = record_signal(kind=Kind.REPORT, severity=Severity.MEDIUM, post=post)

    resolve_signal(signal, by=admin_user, confirmed=True, note="  stolen from pixiv  ")

    assert resolved_calls == [signal]
    signal.refresh_from_db()
    assert signal.status == IntegritySignal.Status.CONFIRMED
    assert signal.resolved_by == admin_user
    assert signal.resolved_at is not None
    assert signal.resolution_note == "stolen from pixiv"

    with pytest.raises(RuleViolation) as exc:
        resolve_signal(signal, by=admin_user, confirmed=False)
    assert exc.value.status == 409
    assert len(resolved_calls) == 1


def test_resolve_signal_dismiss_and_note_length(post, resolved_calls):
    signal = record_signal(kind=Kind.NSFW, severity=Severity.LOW, post=post)
    with pytest.raises(RuleViolation):
        resolve_signal(signal, by=None, confirmed=False, note="x" * 501)
    assert resolved_calls == []

    resolve_signal(signal, by=None, confirmed=False)
    signal.refresh_from_db()
    assert signal.status == IntegritySignal.Status.DISMISSED


def test_deleting_a_post_keeps_its_signals(post):
    signal = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post, dedupe_key="r1")
    post.delete()
    signal.refresh_from_db()
    assert signal.post is None


def test_selectors_return_only_open_signals(post):
    open_one = record_signal(kind=Kind.NSFW, severity=Severity.LOW, post=post)
    record_signal(kind=Kind.NSFW, severity=Severity.LOW)
    record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    closed = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    resolve_signal(closed, by=None, confirmed=False)

    assert open_one in open_signals_for_post(post)
    assert closed not in open_signals_for_post(post)
    assert open_signal_counts() == {"nsfw": 2, "report": 1}


def test_admin_actions_resolve_open_signals_only(post, resolved_calls):
    admin_user = UserFactory(is_staff=True, is_superuser=True)
    a = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    b = record_signal(kind=Kind.NSFW, severity=Severity.LOW, post=post)
    resolve_signal(b, by=admin_user, confirmed=False)
    resolved_calls.clear()

    request = RequestFactory().post("/admin/")
    request.user = admin_user
    request.session = {}
    request._messages = FallbackStorage(request)
    model_admin = IntegritySignalAdmin(IntegritySignal, AdminSite())
    model_admin.confirm_signals(request, IntegritySignal.objects.all())

    a.refresh_from_db()
    b.refresh_from_db()
    assert a.status == IntegritySignal.Status.CONFIRMED
    assert b.status == IntegritySignal.Status.DISMISSED
    assert resolved_calls == [a]
    assert "resolution_note" not in model_admin.readonly_fields
