import base64
import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

from apps.media.tests.images import image_bytes
from apps.posts.models import Post, PostCategory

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
