import base64
import json
from importlib import import_module

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from apps.media.models import MediaUpload
from apps.media.tests.images import image_bytes
from apps.moderation.models import IntegritySignal
from apps.moderation.queue_services import decide_signal
from apps.moderation.services import record_signal
from apps.posts.apex_keys import APEX_GALLERY_CACHE_VER_KEY
from apps.posts.models import HallOfFameEntry, Post, PostCategory
from apps.posts.schemas import PostCreateIn
from apps.posts.services import create_post, delete_post
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

User = get_user_model()
MEDIA = "https://media.test"
TINY_WEBP_DATA_URL = "data:image/webp;base64," + base64.b64encode(
    image_bytes(size=(16, 16), fmt="WEBP")
).decode("ascii")


@pytest.fixture
def category(db):
    return PostCategory.objects.create(
        name="Fan Art & Illustrations", slug="fan-art", is_active=True, order=1
    )


def _signed_in(username: str):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="pw",
        onboarded_at=timezone.now(),
    )
    client = Client()
    client.force_login(user)
    return client, user


@pytest.fixture
def authed_client(db):
    return _signed_in("tester")


def _create(client, category, **fields):
    body = {"title": "Art", "caption": "", "category_slug": category.slug, **fields}
    return client.post("/api/posts/", data=json.dumps(body), content_type="application/json")


@pytest.mark.django_db
def test_create_post_requires_auth(category):
    client = Client()
    res = client.post(
        "/api/posts/",
        data=json.dumps({"title": "Hello", "caption": "World", "category_slug": category.slug}),
        content_type="application/json",
    )
    assert res.status_code == 401


@pytest.mark.django_db
def test_create_text_post_success(authed_client, category):
    client, user = authed_client
    res = client.post(
        "/api/posts/",
        data=json.dumps(
            {
                "title": "My First Post",
                "caption": "Some thoughts on Solo Leveling.",
                "category_slug": category.slug,
            }
        ),
        content_type="application/json",
    )
    assert res.status_code == 201
    data = res.json()
    assert data["title"] == "My First Post"
    assert data["clan_name"] == ""
    assert Post.objects.filter(author=user, public_id=data["public_id"]).exists()


@pytest.mark.django_db
def test_create_post_with_poll_and_spoiler(authed_client, category):
    client, _ = authed_client
    res = client.post(
        "/api/posts/",
        data=json.dumps(
            {
                "title": "Best Hashira?",
                "caption": "Vote below!",
                "category_slug": category.slug,
                "clan_name": "Shadow Monarchs",
                "is_spoiler": True,
                "spoiler_threshold": "Episode 12",
                "poll_options": ["Tengen", "Shinobu", "Muichiro"],
                "poll_duration": "3 days",
            }
        ),
        content_type="application/json",
    )
    assert res.status_code == 201
    data = res.json()
    assert len(data["poll_options"]) == 3
    assert data["poll_duration"] == "3 days"
    assert data["is_spoiler"] is True
    assert data["spoiler_threshold"] == "Episode 12"


@pytest.mark.django_db
def test_create_post_rejects_empty_title(authed_client, category):
    client, _ = authed_client
    res = client.post(
        "/api/posts/",
        data=json.dumps({"title": "   ", "caption": "Body", "category_slug": category.slug}),
        content_type="application/json",
    )
    assert res.status_code == 422


@pytest.mark.django_db
def test_create_post_rejects_invalid_category(authed_client):
    client, _ = authed_client
    res = client.post(
        "/api/posts/",
        data=json.dumps({"title": "Valid", "caption": "Body", "category_slug": "nonexistent"}),
        content_type="application/json",
    )
    assert res.status_code == 400


@pytest.mark.django_db
def test_get_categories_returns_active_only(db):
    PostCategory.objects.create(name="Active Cat", slug="active-cat", is_active=True, order=1)
    PostCategory.objects.create(name="Hidden Cat", slug="hidden-cat", is_active=False, order=2)
    client = Client()
    res = client.get("/api/posts/categories")
    assert res.status_code == 200
    slugs = [c["slug"] for c in res.json()]
    assert "active-cat" in slugs
    assert "hidden-cat" not in slugs


@pytest.fixture
def two_artists(db, settings):
    settings.R2_PUBLIC_BASE_URL = MEDIA
    return _signed_in("artist_a"), _signed_in("artist_b")


@pytest.mark.django_db
def test_create_post_with_own_uploaded_image(two_artists, category):
    (client_a, a), _ = two_artists
    res = _create(
        client_a,
        category,
        image_url=f"{MEDIA}/posts/{a.id}/abc.webp",
        thumbnail_url=f"{MEDIA}/posts/{a.id}/abc_thumb.webp",
        blur_data_url=TINY_WEBP_DATA_URL,
    )
    assert res.status_code == 201


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["image_url", "thumbnail_url"])
def test_create_post_rejects_another_users_image(two_artists, category, field):
    (_, a), (client_b, b) = two_artists
    own = {
        "image_url": f"{MEDIA}/posts/{b.id}/mine.webp",
        "thumbnail_url": f"{MEDIA}/posts/{b.id}/mine_thumb.webp",
    }
    own[field] = f"{MEDIA}/posts/{a.id}/abc.webp"
    res = _create(client_b, category, **own)
    assert res.status_code == 400
    assert not Post.objects.filter(author=b).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "blur",
    [
        "https://evil.test/x.webp",
        "data:image/png;base64,iVBORw0KGgo=",
        "data:image/webp;base64," + "A" * 4097,
        "data:image/webp;base64,!!!!",
    ],
)
def test_create_post_rejects_bad_blur_data_url(authed_client, category, blur):
    client, _ = authed_client
    res = _create(client, category, caption="Hi", blur_data_url=blur)
    assert res.status_code == 400
    assert res.json()["code"] == "invalid_blur_placeholder"


@pytest.mark.django_db(transaction=True)
def test_categories_include_is_gallery_eligible_and_admin_changelist_clears_cache():
    cache.clear()
    cat = PostCategory.objects.create(
        name="Cosplay",
        slug="cosplay",
        is_active=True,
        is_gallery_eligible=False,
        order=1,
    )
    client = Client()
    r1 = client.get("/api/posts/categories")
    assert r1.status_code == 200
    items1 = {c["slug"]: c for c in r1.json()}
    assert items1["cosplay"]["is_gallery_eligible"] is False
    ver_before = cache.get(APEX_GALLERY_CACHE_VER_KEY)

    admin_user = User.objects.create_superuser(
        username="cat_admin", email="cat_admin@example.com", password="pw"
    )
    admin_client = Client()
    admin_client.force_login(admin_user)
    post_res = admin_client.post(
        "/admin/posts/postcategory/",
        data={
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
            "form-0-id": str(cat.pk),
            "form-0-is_active": "on",
            "form-0-is_gallery_eligible": "on",
            "form-0-order": "1",
            "_save": "Save",
        },
    )
    assert post_res.status_code == 302

    r2 = client.get("/api/posts/categories")
    assert r2.status_code == 200
    items2 = {c["slug"]: c for c in r2.json()}
    assert items2["cosplay"]["is_gallery_eligible"] is True
    assert cache.get(APEX_GALLERY_CACHE_VER_KEY) is not None
    assert cache.get(APEX_GALLERY_CACHE_VER_KEY) != ver_before


@pytest.mark.django_db
def test_category_slug_all_is_reserved():
    cat = PostCategory(name="All", slug="all")
    with pytest.raises(ValidationError) as exc:
        cat.full_clean()
    assert "slug" in exc.value.message_dict

    with pytest.raises(IntegrityError), transaction.atomic():
        PostCategory.objects.create(name="All", slug="all")


@pytest.mark.django_db
def test_create_post_include_in_gallery_success(authed_client, settings):
    settings.R2_PUBLIC_BASE_URL = MEDIA
    client, user = authed_client
    eligible = PostCategory.objects.create(
        name="Fan Art", slug="fan-art-eligible", is_active=True, is_gallery_eligible=True, order=1
    )
    res = _create(
        client,
        eligible,
        image_url=f"{MEDIA}/posts/{user.id}/art.webp",
        include_in_gallery=True,
    )
    assert res.status_code == 201
    data = res.json()
    assert data["include_in_gallery"] is True
    assert data["category"]["is_gallery_eligible"] is True
    assert Post.objects.get(public_id=data["public_id"]).include_in_gallery is True


@pytest.mark.django_db
def test_create_post_include_in_gallery_rejects_ineligible_category(
    authed_client, category, settings
):
    settings.R2_PUBLIC_BASE_URL = MEDIA
    client, user = authed_client
    res = _create(
        client,
        category,
        image_url=f"{MEDIA}/posts/{user.id}/art.webp",
        include_in_gallery=True,
    )
    assert res.status_code == 422
    assert res.json()["code"] == "gallery_not_eligible"
    assert (
        res.json()["message"]
        == "Only image posts in Apex Gallery categories can enter the gallery."
    )


@pytest.mark.django_db
def test_create_post_include_in_gallery_rejects_missing_image(authed_client):
    client, _ = authed_client
    eligible = PostCategory.objects.create(
        name="Fan Art No Img", slug="fan-art-no-img", is_active=True, is_gallery_eligible=True
    )
    res = _create(
        client,
        eligible,
        caption="Text only post",
        include_in_gallery=True,
    )
    assert res.status_code == 422
    assert res.json()["code"] == "gallery_not_eligible"
    assert (
        res.json()["message"]
        == "Only image posts in Apex Gallery categories can enter the gallery."
    )


@pytest.mark.django_db
def test_create_post_include_in_gallery_idempotent_replay(authed_client, settings):
    cache.clear()
    settings.R2_PUBLIC_BASE_URL = MEDIA
    client, user = authed_client
    eligible = PostCategory.objects.create(
        name="Fan Art Idem", slug="fan-art-idem", is_active=True, is_gallery_eligible=True
    )
    body = json.dumps(
        {
            "title": "Idem Art",
            "caption": "",
            "category_slug": eligible.slug,
            "image_url": f"{MEDIA}/posts/{user.id}/idem.webp",
            "include_in_gallery": True,
        }
    )
    headers = {"HTTP_IDEMPOTENCY_KEY": "gallery-idem-key-1"}
    r1 = client.post("/api/posts/", data=body, content_type="application/json", **headers)
    r2 = client.post("/api/posts/", data=body, content_type="application/json", **headers)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["public_id"] == r2.json()["public_id"]
    assert r2.json()["include_in_gallery"] is True


# --- Provenance + source_url (#45) ----------------------------------------------------


@pytest.mark.django_db
def test_create_post_defaults_to_original_provenance(authed_client, category):
    client, _ = authed_client
    res = _create(client, category, caption="Mine")
    assert res.status_code == 201
    assert res.json()["provenance"] == "original"
    assert res.json()["source_url"] == ""


@pytest.mark.django_db
def test_create_repost_without_source_url_is_422(authed_client, category):
    client, _ = authed_client
    res = _create(client, category, caption="Found this", provenance="repost")
    assert res.status_code == 422
    assert res.json()["code"] == "source_url_required"
    assert res.json()["message"] == "Reposts need a link to the original."
    assert not Post.objects.exists()


@pytest.mark.django_db
def test_create_repost_with_pixiv_source_is_201(authed_client, category):
    client, _ = authed_client
    url = "https://www.pixiv.net/en/artworks/12345678"
    res = _create(client, category, caption="Credit", provenance="repost", source_url=url)
    assert res.status_code == 201
    assert res.json()["provenance"] == "repost"
    assert res.json()["source_url"] == url
    post = Post.objects.get()
    assert (post.provenance, post.source_url) == ("repost", url)


@pytest.mark.django_db
def test_create_post_rejects_unknown_provenance(authed_client, category):
    client, _ = authed_client
    res = _create(client, category, caption="x", provenance="stolen")
    assert res.status_code == 422
    assert res.json()["code"] == "validation_error"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:3000/posts/abc",  # our frontend host (FRONTEND_URL in tests)
        "https://media.test/posts/1/a.webp",  # our R2 public host
        "https://cdn.media.test/a.webp",  # subdomain of our R2 host
        "ftp://www.pixiv.net/artworks/1",
        "javascript:alert(1)",
        "https://",
        "pixiv.net/artworks/1",
        "https://www.pixiv.net@evil.example/artworks/1",
        "https://www.pixiv.net/" + "a" * 500,
        "https://exa mple.com/x",
    ],
)
def test_create_post_rejects_bad_source_urls(authed_client, category, settings, url):
    settings.R2_PUBLIC_BASE_URL = MEDIA
    settings.FRONTEND_URL = "http://localhost:3000"
    client, _ = authed_client
    res = _create(client, category, caption="x", provenance="repost", source_url=url)
    assert res.status_code == 422
    assert res.json()["code"] == "invalid_source_url"


@pytest.mark.django_db
def test_source_url_is_optional_credit_for_other_provenances(authed_client, category):
    client, _ = authed_client
    url = "https://x.com/artist/status/1"
    res = _create(client, category, caption="x", provenance="ai_assisted", source_url=url)
    assert res.status_code == 201
    assert res.json()["source_url"] == url
    res = _create(client, category, caption="y", provenance="ai_generated")
    assert res.status_code == 201


@pytest.mark.django_db
def test_create_post_idempotent_replay_returns_provenance_fields(authed_client, category):
    client, _ = authed_client
    body = json.dumps(
        {
            "title": "Credit",
            "caption": "Repost",
            "category_slug": category.slug,
            "provenance": "repost",
            "source_url": "https://www.pixiv.net/en/artworks/1",
        }
    )
    headers = {"HTTP_IDEMPOTENCY_KEY": "provenance-idem-key"}
    r1 = client.post("/api/posts/", data=body, content_type="application/json", **headers)
    r2 = client.post("/api/posts/", data=body, content_type="application/json", **headers)
    assert r1.status_code == r2.status_code == 201
    assert r1.json()["public_id"] == r2.json()["public_id"]
    assert r2.json()["provenance"] == "repost"
    assert r2.json()["source_url"] == "https://www.pixiv.net/en/artworks/1"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url",
    [
        "https://\uff53enkaihub.com/art/1",  # fullwidth "s" resolves to senkaihub.com
        "https://WWW.SENKAIHUB.COM./art/1",
        "https://pub-\uff522.r2.dev/posts/1/a.webp",
    ],
)
def test_source_url_lookalike_hosts_of_our_own_are_rejected(authed_client, category, settings, url):
    settings.FRONTEND_URL = "https://senkaihub.com"
    settings.R2_PUBLIC_BASE_URL = "https://pub-r2.r2.dev"
    client, _ = authed_client
    res = _create(client, category, caption="x", provenance="repost", source_url=url)
    assert res.status_code == 422
    assert res.json()["code"] == "invalid_source_url"


# --- image_upload_id ---


@pytest.fixture
def media(settings):
    settings.R2_PUBLIC_BASE_URL = MEDIA


def _upload(owner, **fields) -> MediaUpload:
    upload = MediaUpload(
        owner=owner,
        kind=MediaUpload.Kind.POST,
        status=MediaUpload.Status.READY,
        content_type="image/png",
        blur_data_url=TINY_WEBP_DATA_URL,
    )
    upload.result_key = f"posts/{owner.id}/{upload.id.hex}.webp"
    upload.thumb_key = f"posts/{owner.id}/{upload.id.hex}_thumb.webp"
    for name, value in fields.items():
        setattr(upload, name, value)
    upload.save()
    return upload


def _error(res) -> tuple[int, str]:
    return res.status_code, res.json()["code"]


@pytest.mark.django_db
def test_own_ready_upload_becomes_the_posts_image(authed_client, category, media):
    client, user = authed_client
    upload = _upload(user)
    res = _create(client, category, image_upload_id=str(upload.id))
    assert res.status_code == 201
    body = res.json()
    assert body["image_url"] == f"{MEDIA}/{upload.result_key}"
    assert body["thumbnail_url"] == f"{MEDIA}/{upload.thumb_key}"
    assert body["blur_data_url"] == TINY_WEBP_DATA_URL
    assert Post.objects.get(public_id=body["public_id"]).image_upload == upload


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [
        {"status": "pending"},
        {"status": "processing"},
        {"status": "failed"},
        {"status": "discarded"},
        {"kind": "banner"},
    ],
)
def test_unusable_uploads_are_rejected(authed_client, category, media, fields):
    client, user = authed_client
    upload = _upload(user, **fields)
    res = _create(client, category, image_upload_id=str(upload.id))
    assert _error(res) == (400, "invalid_image_upload")
    assert not Post.objects.exists()


@pytest.mark.django_db
def test_another_users_or_unknown_upload_is_rejected(authed_client, category, media):
    client, _ = authed_client
    _, other = _signed_in("other")
    for upload_id in (_upload(other).id, "00000000-0000-4000-8000-000000000000"):
        res = _create(client, category, image_upload_id=str(upload_id))
        assert _error(res) == (400, "invalid_image_upload")


@pytest.mark.django_db
def test_an_upload_is_single_use_even_after_its_post_is_deleted(authed_client, category, media):
    client, user = authed_client
    upload = _upload(user)
    first = _create(client, category, image_upload_id=str(upload.id))
    again = _create(client, category, image_upload_id=str(upload.id))
    assert (first.status_code, _error(again)) == (201, (400, "invalid_image_upload"))

    delete_post(user, first.json()["public_id"])
    after_delete = _create(client, category, image_upload_id=str(upload.id))
    assert _error(after_delete) == (400, "invalid_image_upload")


@pytest.mark.django_db
def test_a_rejected_post_does_not_use_up_its_upload(authed_client, category, media):
    client, user = authed_client
    upload = _upload(user)
    bad = _create(client, category, image_upload_id=str(upload.id), is_spoiler=True)
    assert bad.status_code == 422
    assert _create(client, category, image_upload_id=str(upload.id)).status_code == 201


@pytest.mark.django_db
@pytest.mark.parametrize(
    "legacy",
    [
        {"image_url": f"{MEDIA}/posts/1/a.webp"},
        {"thumbnail_url": f"{MEDIA}/posts/1/a_thumb.webp"},
        {"blur_data_url": TINY_WEBP_DATA_URL},
    ],
)
def test_upload_id_and_legacy_image_fields_conflict(authed_client, category, media, legacy):
    client, user = authed_client
    upload = _upload(user)
    res = _create(client, category, image_upload_id=str(upload.id), **legacy)
    assert _error(res) == (422, "image_conflict")
    # Empty strings, which the current form sends, are not a conflict.
    res = _create(client, category, image_upload_id=str(upload.id), image_url="", blur_data_url="")
    assert res.status_code == 201


@pytest.mark.django_db
@pytest.mark.parametrize("key", ["result_key", "thumb_key"])
@pytest.mark.parametrize("field", ["image_url", "thumbnail_url"])
def test_pipeline_images_cannot_come_in_as_legacy_urls(authed_client, category, media, field, key):
    client, user = authed_client
    upload = _upload(user)
    fields = {"image_url": f"{MEDIA}/posts/{user.id}/{'0' * 32}.webp"}
    fields[field] = f"{MEDIA}/{getattr(upload, key)}"
    assert _error(_create(client, category, **fields)) == (400, "invalid_image_upload")


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["image_url", "thumbnail_url"])
@pytest.mark.parametrize(
    "rewrite",
    [
        lambda url: f"{url}?v=1",
        lambda url: f"{url}#x",
        lambda url: f"{url[:-10]}\\{url[-10:]}",
        lambda url: f"{url[:-10]}\t{url[-10:]}",
        lambda url: f"{url[:-6]}%{ord(url[-6]):x}{url[-5:]}",
        lambda url: url.replace("/posts/", "/posts/./"),
    ],
    ids=["query", "fragment", "backslash", "tab", "escaped", "dot-segment"],
)
def test_legacy_urls_must_be_written_exactly_as_issued(
    authed_client, category, media, field, rewrite
):
    client, user = authed_client
    upload = _upload(user)
    fields = {"image_url": f"{MEDIA}/posts/{user.id}/{'0' * 32}.webp"}
    fields[field] = rewrite(f"{MEDIA}/{upload.result_key}")
    assert _create(client, category, **fields).status_code == 400
    assert not Post.objects.exists()


@pytest.mark.django_db
def test_upload_signals_follow_the_image_onto_the_post(authed_client, category, media):
    client, user = authed_client
    upload = _upload(user)
    signal = record_signal(
        kind=IntegritySignal.Kind.AI_METADATA, severity="medium", upload=upload, dedupe_key="ai"
    )
    res = _create(client, category, image_upload_id=str(upload.id))
    signal.refresh_from_db()
    assert str(signal.post.public_id) == res.json()["public_id"]


@pytest.mark.django_db
def test_failing_to_attach_signals_creates_no_post(authed_client, category, media, monkeypatch):
    _, user = authed_client
    upload = _upload(user)

    def boom(*args):
        raise RuntimeError

    monkeypatch.setattr("apps.posts.services.attach_upload_signals", boom)
    data = PostCreateIn(title="Art", category_slug=category.slug, image_upload_id=upload.id)
    with pytest.raises(RuntimeError):
        create_post(user, data)
    upload.refresh_from_db()
    assert upload.claimed_at is None
    assert not Post.objects.exists()


@pytest.mark.django_db
def test_gallery_opt_in_accepts_the_uploads_image(authed_client, category, media):
    client, user = authed_client
    PostCategory.objects.filter(pk=category.pk).update(is_gallery_eligible=True)
    fields = {"image_upload_id": str(_upload(user).id), "include_in_gallery": True}
    res = _create(client, category, **fields)
    assert (res.status_code, res.json()["include_in_gallery"]) == (201, True)


@pytest.mark.django_db
def test_replaying_an_upload_post_returns_the_same_body(authed_client, category, media):
    client, user = authed_client
    body = {
        "title": "Art",
        "category_slug": category.slug,
        "image_upload_id": str(_upload(user).id),
    }
    first, replay = (
        client.post(
            "/api/posts/",
            data=json.dumps(body),
            content_type="application/json",
            headers={"Idempotency-Key": "k1"},
        )
        for _ in range(2)
    )
    assert (first.status_code, replay.status_code) == (201, 201)
    assert first.json() == replay.json()
    assert Post.objects.count() == 1


@pytest.mark.django_db
def test_two_posts_can_never_share_an_upload(authed_client, category, media):
    _, user = authed_client
    upload = _upload(user)
    data = PostCreateIn(title="Art", category_slug=category.slug, image_upload_id=upload.id)
    post = create_post(user, data)
    with pytest.raises(RuleViolation):
        create_post(user, data)
    # The database refuses it too, whatever the service does.
    with pytest.raises(IntegrityError), transaction.atomic():
        Post.objects.create(
            author=user, category=category, title="Copy", image_upload=post.image_upload
        )


@pytest.mark.django_db
def test_backfill_claims_uploads_that_posts_and_snapshots_already_use(category):
    user = UserFactory()
    by_url, by_thumb, by_snapshot, unused = (_upload(user) for _ in range(4))
    banner = _upload(user, kind=MediaUpload.Kind.BANNER)
    Post.objects.create(
        author=user, category=category, title="A", image_url=f"{MEDIA}/{by_url.result_key}?v=1"
    )
    Post.objects.create(
        author=user, category=category, title="B", thumbnail_url=f"{MEDIA}/{by_thumb.thumb_key}"
    )
    HallOfFameEntry.objects.create(
        period_type="weekly",
        period_key="2026-W50",
        rank=1,
        score=1,
        snapshot={"image_url": f"{MEDIA}/{by_snapshot.result_key}"},
    )

    migration = import_module("apps.posts.migrations.0015_claim_uploads_in_use")
    migration.claim_uploads_in_use(apps, None)

    claimed = MediaUpload.objects.filter(claimed_at__isnull=False)
    assert set(claimed) == {by_url, by_thumb, by_snapshot}
    assert set(MediaUpload.objects.filter(claimed_at__isnull=True)) == {unused, banner}


# --- AI metadata on the upload ---

AI_METADATA = {"generator": "ComfyUI", "evidence": ["png:prompt"], "assisted": False}


def _ai_upload(owner) -> MediaUpload:
    upload = _upload(owner, ai_metadata=AI_METADATA)
    record_signal(
        kind="ai_metadata",
        severity="medium",
        upload=upload,
        subject_user=owner,
        details=AI_METADATA,
        dedupe_key="ai_metadata",
    )
    return upload


@pytest.mark.django_db
def test_an_original_with_ai_tags_is_posted_but_held(authed_client, category, media):
    client, user = authed_client
    res = _create(client, category, image_upload_id=str(_ai_upload(user).id))
    assert res.status_code == 201
    post = Post.objects.get(public_id=res.json()["public_id"])
    assert (post.apex_status, post.apex_status_reason) == ("held", "ai_metadata_conflict")
    signals = {signal.kind: signal for signal in post.integrity_signals.all()}
    assert set(signals) == {"ai_metadata", "provenance_conflict"}
    conflict = signals["provenance_conflict"]
    assert (conflict.severity, conflict.subject_user) == ("medium", user)
    assert conflict.details == {"declared": "original", "generator": "ComfyUI"}
    # Still in the feed, like any held post.
    feed = client.get("/api/posts/").json()["items"]
    assert [item["public_id"] for item in feed] == [str(post.public_id)]


@pytest.mark.django_db
@pytest.mark.parametrize("provenance", ["ai_generated", "ai_assisted", "repost"])
def test_declared_ai_work_and_reposts_are_not_held(authed_client, category, media, provenance):
    client, user = authed_client
    source = {"source_url": "https://example.com/art"} if provenance == "repost" else {}
    res = _create(
        client,
        category,
        image_upload_id=str(_ai_upload(user).id),
        provenance=provenance,
        **source,
    )
    assert res.status_code == 201
    post = Post.objects.get(public_id=res.json()["public_id"])
    assert post.apex_status == "eligible"
    assert [signal.kind for signal in post.integrity_signals.all()] == ["ai_metadata"]


@pytest.mark.django_db
@pytest.mark.parametrize("confirm_first", [False, True])
def test_dismissing_the_last_ai_signal_releases_the_post(
    authed_client, category, media, confirm_first
):
    client, user = authed_client
    res = _create(client, category, image_upload_id=str(_ai_upload(user).id))
    post = Post.objects.get(public_id=res.json()["public_id"])
    first, second = post.integrity_signals.order_by("pk")
    decide_signal(first, by=user, confirmed=confirm_first)
    post.refresh_from_db()
    assert post.apex_status == "held"
    decide_signal(second, by=user, confirmed=False)
    post.refresh_from_db()
    assert post.apex_status == ("held" if confirm_first else "eligible")
