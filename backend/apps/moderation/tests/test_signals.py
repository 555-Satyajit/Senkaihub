import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import Permission
from django.contrib.messages.storage.fallback import FallbackStorage
from django.test import Client, RequestFactory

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


# --- Review follow-ups -----------------------------------------------------------------


def test_record_signal_with_post_and_upload_reuses_the_upload_signal(upload, post):
    first = record_signal(kind=Kind.NSFW, severity=Severity.HIGH, upload=upload, dedupe_key="k")
    second = record_signal(
        kind=Kind.NSFW,
        severity=Severity.HIGH,
        upload=upload,
        post=post,
        details={"score": 0.9},
        dedupe_key="k",
    )
    assert second.pk == first.pk
    first.refresh_from_db()
    assert (first.post_id, first.details) == (post.id, {"score": 0.9})
    assert IntegritySignal.objects.count() == 1


def test_record_signal_prefers_the_post_row_when_both_exist(upload, post):
    on_post = record_signal(kind=Kind.NSFW, severity=Severity.LOW, post=post, dedupe_key="k")
    on_upload = record_signal(kind=Kind.NSFW, severity=Severity.LOW, upload=upload, dedupe_key="k")
    again = record_signal(
        kind=Kind.NSFW, severity=Severity.LOW, post=post, upload=upload, dedupe_key="k"
    )
    assert again.pk == on_post.pk
    on_upload.refresh_from_db()
    assert on_upload.post_id is None


def test_attach_upload_signals_keeps_both_rows_on_a_dedupe_collision(upload, post):
    on_post = record_signal(
        kind=Kind.NSFW, severity=Severity.LOW, post=post, details={"a": 1}, dedupe_key="k"
    )
    colliding = record_signal(
        kind=Kind.NSFW, severity=Severity.HIGH, upload=upload, details={"b": 2}, dedupe_key="k"
    )
    free = record_signal(
        kind=Kind.AI_METADATA, severity=Severity.LOW, upload=upload, dedupe_key="k"
    )

    assert attach_upload_signals(upload, post) == 2

    on_post.refresh_from_db()
    colliding.refresh_from_db()
    free.refresh_from_db()
    assert (on_post.dedupe_key, on_post.details) == ("k", {"a": 1})
    assert colliding.post_id == post.id
    assert (colliding.dedupe_key, colliding.details) == ("", {"b": 2, "dedupe_key": "k"})
    assert (free.post_id, free.dedupe_key) == (post.id, "k")
    assert attach_upload_signals(upload, post) == 0


def test_a_failing_receiver_rolls_back_and_a_retry_succeeds(post, resolved_calls):
    signal = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)

    def boom(sender, integrity_signal, **kwargs):
        raise RuntimeError("receiver failed")

    integrity_signal_resolved.connect(boom)
    try:
        with pytest.raises(RuntimeError):
            resolve_signal(signal, by=None, confirmed=True)
    finally:
        integrity_signal_resolved.disconnect(boom)

    fresh = IntegritySignal.objects.get(pk=signal.pk)
    assert (fresh.status, fresh.resolved_at) == (IntegritySignal.Status.OPEN, None)

    resolve_signal(fresh, by=None, confirmed=True)
    fresh.refresh_from_db()
    assert fresh.status == IntegritySignal.Status.CONFIRMED
    assert [s.pk for s in resolved_calls] == [signal.pk, signal.pk]  # failed try + retry


def test_resolving_a_deleted_signal_is_not_found(post, resolved_calls):
    signal = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    IntegritySignal.objects.filter(pk=signal.pk).delete()
    with pytest.raises(RuleViolation) as exc:
        resolve_signal(signal, by=None, confirmed=True)
    assert (exc.value.code, exc.value.status) == ("not_found", 404)
    assert resolved_calls == []


def test_django_reserves_the_signal_kwarg():
    """Why the event uses `integrity_signal=`: send(signal=...) collides with Django's own kwarg."""

    def receiver(sender, **kwargs):
        pass

    integrity_signal_resolved.connect(receiver)
    try:
        with pytest.raises(TypeError, match="multiple values for keyword argument 'signal'"):
            integrity_signal_resolved.send(sender=IntegritySignal, signal=object())
    finally:
        integrity_signal_resolved.disconnect(receiver)


class _Form:
    def __init__(self, cleaned):
        self.changed_data = list(cleaned)
        self.cleaned_data = cleaned


def test_note_save_does_not_undo_a_concurrent_resolution(post, resolved_calls):
    signal = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    stale = IntegritySignal.objects.get(pk=signal.pk)  # the admin form loads the open signal...
    resolve_signal(signal, by=None, confirmed=True)  # ...another admin confirms it...
    stale.resolution_note = "later note"
    model_admin = IntegritySignalAdmin(IntegritySignal, AdminSite())
    model_admin.save_model(None, stale, _Form({"resolution_note": "later note"}), change=True)

    signal.refresh_from_db()
    assert signal.status == IntegritySignal.Status.CONFIRMED
    assert signal.resolution_note == "later note"
    assert len(resolved_calls) == 1


ADMIN_URL = "/admin/moderation/integritysignal/"


def _staff_client(*perms):
    user = UserFactory(is_staff=True)
    codenames = [f"{p}_integritysignal" for p in perms]
    user.user_permissions.set(
        Permission.objects.filter(content_type__app_label="moderation", codename__in=codenames)
    )
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.parametrize("action", ["confirm_signals", "dismiss_signals"])
def test_admin_actions_need_change_permission(post, resolved_calls, action):
    signal = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    body = {"action": action, "_selected_action": [signal.pk]}

    denied = _staff_client("view").post(ADMIN_URL, body)
    assert denied.status_code in (200, 302)
    signal.refresh_from_db()
    assert signal.status == IntegritySignal.Status.OPEN
    assert resolved_calls == []

    allowed = _staff_client("view", "change").post(ADMIN_URL, body)
    assert allowed.status_code == 302
    signal.refresh_from_db()
    assert signal.status != IntegritySignal.Status.OPEN
    assert resolved_calls == [signal]


def test_admin_never_adds_or_deletes_signals(post):
    signal = record_signal(kind=Kind.REPORT, severity=Severity.LOW, post=post)
    client = _staff_client("view", "change", "add", "delete")
    assert client.get(f"{ADMIN_URL}add/").status_code == 403
    assert client.post(f"{ADMIN_URL}{signal.pk}/delete/", {"post": "yes"}).status_code == 403
    assert IntegritySignal.objects.filter(pk=signal.pk).exists()
