import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

from apps.posts.models import PollOption, Post, PostCategory

User = get_user_model()


@pytest.fixture
def cat(db):
    return PostCategory.objects.create(name="Anime", slug="anime", is_active=True, order=1)


@pytest.mark.django_db
def test_feed_cursor_pagination(cat):
    user = User.objects.create_user(username="u1", email="u1@example.com", password="pw")
    for i in range(3):
        Post.objects.create(author=user, category=cat, title=f"Post {i}", caption="Body")

    client = Client()
    res1 = client.get("/api/posts/?limit=2")
    assert res1.status_code == 200
    d1 = res1.json()
    assert len(d1["items"]) == 2
    assert d1["next_cursor"] is not None

    res2 = client.get(f"/api/posts/?limit=2&cursor={d1['next_cursor']}")
    assert res2.status_code == 200
    d2 = res2.json()
    assert len(d2["items"]) == 1
    assert d2["next_cursor"] is None


@pytest.mark.django_db
def test_private_account_posts_hidden_from_non_followers(cat):
    priv_user = User.objects.create_user(
        username="priv", email="priv@example.com", password="pw", is_private=True
    )
    post = Post.objects.create(author=priv_user, category=cat, title="Secret", caption="Hidden")

    anon = Client()
    assert len(anon.get("/api/posts/").json()["items"]) == 0
    assert anon.get(f"/api/posts/{post.public_id}").status_code == 404

    owner = Client()
    owner.force_login(priv_user)
    assert len(owner.get("/api/posts/").json()["items"]) == 1
    assert owner.get(f"/api/posts/{post.public_id}").status_code == 200


@pytest.mark.django_db
def test_shard_vote_and_comment(cat):
    user = User.objects.create_user(
        username="u2", email="u2@example.com", password="pw", onboarded_at=timezone.now()
    )
    post = Post.objects.create(
        author=user, category=cat, title="Poll Post", caption="Vote!", poll_duration="1 day"
    )
    opt1 = PollOption.objects.create(post=post, text="A", order=0)
    opt2 = PollOption.objects.create(post=post, text="B", order=1)

    client = Client()
    client.force_login(user)

    # Shard toggle on & off
    r1 = client.post(f"/api/posts/{post.public_id}/shard")
    assert r1.status_code == 200
    assert r1.json() == {"sharded": True, "likes_count": 1}

    r2 = client.post(f"/api/posts/{post.public_id}/shard")
    assert r2.json() == {"sharded": False, "likes_count": 0}

    # Poll vote & switch
    v1 = client.post(
        f"/api/posts/{post.public_id}/vote",
        data=json.dumps({"option_id": opt1.id}),
        content_type="application/json",
    )
    assert v1.status_code == 200
    assert v1.json()["total_votes"] == 1

    v2 = client.post(
        f"/api/posts/{post.public_id}/vote",
        data=json.dumps({"option_id": opt2.id}),
        content_type="application/json",
    )
    assert v2.status_code == 200
    assert v2.json()["total_votes"] == 1

    # Comment
    c1 = client.post(
        f"/api/posts/{post.public_id}/comments",
        data=json.dumps({"content": "Nice post!"}),
        content_type="application/json",
    )
    assert c1.status_code == 201
    assert c1.json()["content"] == "Nice post!"
