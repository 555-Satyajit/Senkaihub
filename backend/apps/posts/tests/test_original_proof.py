"""Verified OC: private proof uploads, submitting them, and the admin's review (#66)."""

import json
from io import BytesIO

import pytest
from botocore.exceptions import EndpointConnectionError
from django.contrib.auth.models import Permission
from django.contrib.messages import get_messages
from django.db import IntegrityError, transaction
from django.test import Client
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from apps.media import services, storage
from apps.media.models import MediaUpload
from apps.media.tasks import purge_discarded_banners_task
from apps.media.tests.images import image_bytes
from apps.moderation.models import IntegritySignal
from apps.moderation.services import record_signal
from apps.posts.models import OriginalProof, Post, PostCategory
from apps.posts.proof_services import review_proof
from apps.posts.services import delete_post, exclude_post, hold_post
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

UPLOADS = "/api/media/proof-uploads"
QUEUE = "/admin/moderation/queue/"


@pytest.fixture(autouse=True)
def r2(fake_r2, settings):
    settings.R2_BUCKET_NAME = "public"
    settings.R2_PRIVATE_BUCKET = "private"
    return fake_r2


@pytest.fixture
def artist():
    return UserFactory()


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Art", slug="art")


@pytest.fixture
def post(artist, category):
    return Post.objects.create(
        author=artist,
        category=category,
        title="Mine",
        image_url="https://media.test/posts/1/a.webp",
    )


def client_for(user):
    client = Client()
    client.force_login(user)
    return client


def send(client, url, **body):
    return client.post(url, json.dumps(body), content_type="application/json")


@pytest.fixture
def upload(r2, django_capture_on_commit_callbacks):
    """Runs one proof upload through the API and returns its final status body."""

    def upload(user, data=None):
        data = data or image_bytes((900, 900))
        client = client_for(user)
        slot = send(client, UPLOADS, content_type="image/png", size=len(data)).json()
        r2.private[MediaUpload.objects.get(pk=slot["id"]).source_key] = data
        with django_capture_on_commit_callbacks(execute=True):
            client.post(f"{UPLOADS}/{slot['id']}/confirm")
        return client.get(f"{UPLOADS}/{slot['id']}").json()

    return upload


@pytest.fixture
def submit(upload, artist, post):
    def submit(images=1, **body):
        ids = [upload(artist)["id"] for _ in range(images)]
        return send(
            client_for(artist), f"/api/posts/{post.public_id}/proof", upload_ids=ids, **body
        )

    return submit


@pytest.fixture
def moderator():
    user = UserFactory(is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename="change_integritysignal"))
    client = client_for(user)
    client.user = user
    return client


def test_proof_files_stay_in_the_private_bucket_and_have_no_url(upload, artist, r2):
    body = upload(artist)
    assert set(body) == {"id", "status", "error_code", "error_message"}
    assert (body["status"], r2.objects) == ("ready", {})
    row = MediaUpload.objects.get()
    assert set(r2.private) == {row.result_key, row.thumb_key}  # the original is gone
    assert row.result_key == f"proofs/{artist.id}/{row.id.hex}.webp"
    assert r2.meta[row.result_key]["cache_control"] == "private, no-store"


@pytest.mark.parametrize("bucket", ["", "public"])
def test_without_a_private_bucket_proofs_are_refused(artist, settings, bucket):
    settings.R2_PRIVATE_BUCKET = bucket
    res = send(client_for(artist), UPLOADS, content_type="image/png", size=10)
    assert (res.status_code, res.json()["code"]) == (503, "proofs_unavailable")
    assert not MediaUpload.objects.exists()


def test_real_storage_calls_never_fall_back_to_the_public_bucket(monkeypatch, settings):
    monkeypatch.undo()  # the real storage module, without FakeR2
    settings.R2_BUCKET_NAME = "public"
    calls = []

    class S3:
        def __getattr__(self, name):
            return lambda *args, **kw: calls.append(kw.get("Bucket") or kw["Params"]["Bucket"])

    monkeypatch.setattr(storage, "_client", S3)

    def run_all():
        storage.presigned_put_url(
            "k", content_type="image/png", content_length=1, expires_in=1, private=True
        )
        storage.presigned_private_url("k", expires_in=1)
        storage.upload("k", b"", content_type="image/webp", cache_control="", private=True)
        storage.delete("k", private=True)

    settings.R2_PRIVATE_BUCKET = "private"
    run_all()
    assert calls == ["private"] * 4
    for unsafe in ("", "public"):
        settings.R2_PRIVATE_BUCKET = unsafe
        for call in (
            lambda: storage.presigned_private_url("k", expires_in=1),
            lambda: storage.download("k", max_bytes=1, private=True),
            lambda: storage.upload("k", b"", content_type="", cache_control="", private=True),
            lambda: storage.delete("k", private=True),
        ):
            with pytest.raises(storage.PrivateBucketMissing):
                call()
    assert calls == ["private"] * 4


def test_proofs_have_their_own_quota_and_run_no_scanners(upload, artist, settings, monkeypatch):
    monkeypatch.setattr(services, "scan_post_upload", lambda *args: pytest.fail("scanned"))
    settings.PROOF_UPLOADS_PER_HOUR = 1
    assert upload(artist)["status"] == "ready"
    client = client_for(artist)
    assert send(client, UPLOADS, content_type="image/png", size=10).status_code == 429
    url = "/api/media/post-uploads"
    assert send(client, url, content_type="image/png", size=10).status_code == 201
    assert not IntegritySignal.objects.exists()


def test_a_proof_upload_is_not_a_post_image(upload, artist, category):
    body = {"title": "A", "category_slug": "art", "image_upload_id": upload(artist)["id"]}
    res = send(client_for(artist), "/api/posts/", **body)
    assert (res.status_code, res.json()["code"]) == (400, "invalid_image_upload")
    assert (
        client_for(artist).get(f"/api/media/post-uploads/{body['image_upload_id']}").status_code
        == 404
    )


def test_submit_and_read_back(submit, artist, post):
    client = client_for(artist)
    url = f"/api/posts/{post.public_id}/proof"
    assert client.get(url).json() == {"proof": None}
    res = submit(images=3, note="  Layers from Krita ")
    assert res.status_code == 201
    assert set(res.json()) == {"status", "created_at", "reviewed_at"}
    assert client.get(url).json()["proof"]["status"] == "pending"
    proof = OriginalProof.objects.get()
    assert (proof.note, proof.uploads.count()) == ("Layers from Krita", 3)
    assert not proof.uploads.filter(claimed_at=None).exists()
    again = submit()
    assert (again.status_code, again.json()["code"]) == (409, "proof_pending")
    with pytest.raises(IntegrityError), transaction.atomic():
        OriginalProof.objects.create(post=post)


def test_only_the_author_can_submit_or_look(upload, post):
    other = UserFactory()
    url = f"/api/posts/{post.public_id}/proof"
    res = send(client_for(other), url, upload_ids=[upload(other)["id"]])
    assert (res.status_code, res.json()["code"]) == (404, "not_found")
    assert client_for(other).get(url).status_code == 404
    assert Client().get(url).status_code == 401


@pytest.mark.parametrize(
    "fields", [{"provenance": "repost"}, {"provenance": "ai_assisted"}, {"image_url": ""}]
)
def test_only_original_image_posts(submit, post, fields):
    Post.objects.filter(pk=post.pk).update(**fields)
    res = submit()
    assert (res.status_code, res.json()["code"]) == (422, "proof_not_allowed")
    assert MediaUpload.objects.filter(claimed_at=None).count() == 1  # still usable


def test_uploads_must_be_ready_unused_and_ones_own(upload, artist, post):
    client, url = client_for(artist), f"/api/posts/{post.public_id}/proof"
    pending = send(client, UPLOADS, content_type="image/png", size=10).json()["id"]
    mine = upload(artist)["id"]
    for bad in (upload(UserFactory())["id"], pending, "00000000-0000-0000-0000-000000000000"):
        res = send(client, url, upload_ids=[mine, bad])
        assert (res.status_code, res.json()["code"]) == (400, "invalid_proof_upload")
    assert not OriginalProof.objects.exists()
    assert send(client, url, upload_ids=[]).status_code == 422
    assert send(client, url, upload_ids=[mine] * 4).status_code == 422
    assert send(client, url, upload_ids=[mine], note="x" * 301).status_code == 422


def test_approval_shows_the_badge_and_ends_submitting(submit, post, moderator):
    submit()
    feed = lambda: Client().get("/api/posts/").json()["items"][0]["is_verified_oc"]  # noqa: E731
    assert feed() is False
    response = moderator.post(
        QUEUE, {"proof_id": OriginalProof.objects.get().pk, "verdict": "approve"}
    )
    assert "Verified OC" in str(list(get_messages(response.wsgi_request))[-1])
    assert feed() is True
    assert Client().get(f"/api/posts/{post.public_id}").json()["is_verified_oc"] is True
    proof = OriginalProof.objects.get()
    assert (proof.status, proof.reviewed_by) == ("approved", moderator.user)
    res = submit()
    assert (res.status_code, res.json()["code"]) == (409, "proof_approved")


def test_rejection_deletes_the_files_and_allows_another_try(
    submit, post, r2, django_capture_on_commit_callbacks
):
    submit(images=2)
    proof = OriginalProof.objects.get()
    with django_capture_on_commit_callbacks(execute=True):
        review_proof(proof.pk, approve=False, by=UserFactory())
    assert r2.private == {}
    post.refresh_from_db()
    assert post.is_verified_oc is False
    assert set(proof.uploads.values_list("status", "result_key")) == {("discarded", "")}
    assert submit().status_code == 201


def test_a_failed_delete_is_retried_in_the_private_bucket(
    submit, r2, monkeypatch, django_capture_on_commit_callbacks
):
    submit()

    def down(key, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://r2.test")

    with monkeypatch.context() as outage:
        outage.setattr(storage, "delete", down)
        with django_capture_on_commit_callbacks(execute=True):
            review_proof(OriginalProof.objects.get().pk, approve=False, by=UserFactory())
    assert len(r2.private) == 2
    purge_discarded_banners_task()
    assert r2.private == {}


@pytest.mark.parametrize("how", ["author", "queryset", "account"])
@pytest.mark.parametrize("approved", [True, False])
def test_deleting_the_post_deletes_the_files(
    submit, artist, post, r2, how, approved, django_capture_on_commit_callbacks
):
    submit()
    if approved:
        review_proof(OriginalProof.objects.get().pk, approve=True, by=UserFactory())
    assert len(r2.private) == 2
    with django_capture_on_commit_callbacks(execute=True):
        if how == "author":
            delete_post(artist, post.public_id)
        elif how == "queryset":
            Post.objects.all().delete()
        else:
            artist.delete()
    assert r2.private == {} and not OriginalProof.objects.exists()


def test_unused_proof_uploads_are_purged(upload, artist, r2, django_capture_on_commit_callbacks):
    upload(artist)
    MediaUpload.objects.update(created_at="2026-01-01T00:00:00Z")
    with django_capture_on_commit_callbacks(execute=True):
        purge_discarded_banners_task()
    assert r2.private == {}


@pytest.mark.parametrize("processed", [True, False])
def test_deleting_the_account_deletes_unsubmitted_proofs(
    upload, artist, r2, processed, django_capture_on_commit_callbacks
):
    if processed:
        upload(artist)
    else:  # uploaded, but the tab was closed before confirming
        slot = send(client_for(artist), UPLOADS, content_type="image/png", size=9).json()
        r2.private[MediaUpload.objects.get(pk=slot["id"]).source_key] = b"original"
    assert r2.private
    with django_capture_on_commit_callbacks(execute=True):
        artist.delete()
    assert r2.private == {}


def test_after_an_exclusion_the_answer_does_not_mention_it(submit, post, artist):
    submit()
    review_proof(OriginalProof.objects.get().pk, approve=True, by=UserFactory())
    before = submit().json()
    exclude_post(post, "admin")
    assert submit().json() == before
    assert before["code"] == "proof_approved" and "verified" not in before["message"]


def test_exclusion_takes_the_badge_for_good_but_a_hold_does_not(submit, post):
    submit()
    admin = UserFactory()
    review_proof(OriginalProof.objects.get().pk, approve=True, by=admin)
    hold_post(post, "reports")
    post.refresh_from_db()
    assert post.is_verified_oc is True
    exclude_post(post, "admin")
    post.refresh_from_db()
    assert post.is_verified_oc is False


def test_an_excluded_post_cannot_be_approved(submit, post, moderator):
    exclude_post(post, "admin")
    assert submit().status_code == 201  # the author isn't told
    proof = OriginalProof.objects.get()
    response = moderator.post(QUEUE, {"proof_id": proof.pk, "verdict": "approve"})
    assert "excluded" in str(list(get_messages(response.wsgi_request))[-1])
    post.refresh_from_db()
    proof.refresh_from_db()
    assert (post.is_verified_oc, proof.status) == (False, "pending")


def test_reviewing_leaves_signals_and_the_hold_alone(submit, post, moderator):
    submit()
    signal = record_signal(kind="report", severity="medium", post=post)
    hold_post(post, "reports")
    data = {"proof_id": OriginalProof.objects.get().pk, "verdict": "approve"}
    moderator.post(QUEUE, data)
    signal.refresh_from_db()
    post.refresh_from_db()
    assert (signal.status, post.apex_status) == ("open", "held")
    response = moderator.post(QUEUE, data)  # a double click
    assert "already reviewed" in str(list(get_messages(response.wsgi_request))[-1])


def test_the_queue_shows_proofs_last_with_expiring_links(submit, category, moderator, settings):
    submit(note="<b>layers</b>")
    low = Post.objects.create(author=UserFactory(), category=category, title="Low")
    record_signal(kind="report", severity="low", post=low)

    def titles(**params):
        response = moderator.get(QUEUE, params)
        return [row["post"].title for row in response.context["rows"]]

    assert titles() == ["Low", "Mine"]
    assert titles(kind="proof") == ["Mine"]
    assert titles(kind="report") == ["Low"]
    assert titles(severity="low") == ["Low"]
    assert titles(kind="proof", severity="low") == []
    html = moderator.get(QUEUE, {"kind": "proof"}).content.decode()
    assert html.count("https://r2.test/private/proofs/") == 2
    assert "expires=300" in html and "&lt;b&gt;layers" in html
    assert "Approve proof" in html and "Confirm and exclude" not in html


def test_admins_who_can_only_look_get_no_links_and_cannot_review(submit):
    submit()
    user = UserFactory(is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename="view_integritysignal"))
    client = client_for(user)
    html = client.get(QUEUE).content.decode()
    assert "1 process image" in html
    assert "r2.test" not in html and "Approve proof" not in html
    data = {"proof_id": OriginalProof.objects.get().pk, "verdict": "approve"}
    assert client.post(QUEUE, data).status_code == 403


def test_the_queue_still_opens_without_the_private_bucket(submit, moderator, settings):
    submit()
    settings.R2_PRIVATE_BUCKET = ""
    html = moderator.get(QUEUE).content.decode()
    assert "Some images can’t be shown" in html


def test_ai_tags_in_a_proof_are_shown_to_the_admin(upload, artist, post, moderator):
    tags = PngInfo()
    tags.add_text("parameters", "Steps: 20, Sampler: Euler")
    out = BytesIO()
    Image.new("RGB", (400, 400), "red").save(out, "PNG", pnginfo=tags)
    upload_id = upload(artist, out.getvalue())["id"]
    send(client_for(artist), f"/api/posts/{post.public_id}/proof", upload_ids=[upload_id])
    assert "AI tags: Stable Diffusion WebUI" in moderator.get(QUEUE).content.decode()
    assert not IntegritySignal.objects.exists()
