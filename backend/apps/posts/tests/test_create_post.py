import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.posts.models import Post, PostCategory

User = get_user_model()


@pytest.fixture
def category(db):
    return PostCategory.objects.create(
        name="Fan Art & Illustrations", slug="fan-art", is_active=True, order=1
    )


@pytest.fixture
def authed_client(db):
    user = User.objects.create_user(username="tester", email="tester@example.com", password="pw")
    client = Client()
    client.force_login(user)
    return client, user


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
