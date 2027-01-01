import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.posts.models import PollOption, Post, PostCategory
from apps.users.tests.factories import UserFactory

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
def test_an_unfinished_account_does_not_get_its_own_private_posts(cat):
    owner = UserFactory(is_private=True, date_of_birth=None)
    post = Post.objects.create(author=owner, category=cat, title="Secret", caption="Hidden")
    client = Client()
    client.force_login(owner)
    assert client.get("/api/posts/").json()["items"] == []
    assert client.get(f"/api/posts/{post.public_id}").status_code == 404
    assert client.get(f"/api/users/{owner.username}/profile").status_code == 403


@pytest.mark.django_db
def test_private_account_posts_hidden_from_non_followers(cat):
    priv_user = UserFactory(username="priv", is_private=True)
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
    user = UserFactory(
        username="u2",
        email="u2@example.com",
        password="pw",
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


@pytest.mark.django_db
def test_feed_and_detail_return_include_in_gallery():
    eligible = PostCategory.objects.create(
        name="Original Art", slug="original-art", is_active=True, is_gallery_eligible=True
    )
    user = UserFactory(
        username="artist1",
        email="artist1@example.com",
        password="pw",
    )
    post = Post.objects.create(
        author=user,
        category=eligible,
        title="Gallery Piece",
        image_url="https://media.test/posts/1/piece.webp",
        include_in_gallery=True,
    )

    client = Client()
    feed_res = client.get("/api/posts/")
    assert feed_res.status_code == 200
    item = feed_res.json()["items"][0]
    assert item["include_in_gallery"] is True
    assert item["category"]["is_gallery_eligible"] is True

    detail_res = client.get(f"/api/posts/{post.public_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["include_in_gallery"] is True


@pytest.mark.django_db
def test_patch_post_include_in_gallery_validation_and_toggle(cat):
    eligible = PostCategory.objects.create(
        name="Cosplay Gallery", slug="cosplay-gallery", is_active=True, is_gallery_eligible=True
    )
    author = UserFactory(
        username="author_g",
        email="author_g@example.com",
        password="pw",
    )
    other = UserFactory(
        username="other_g",
        email="other_g@example.com",
        password="pw",
    )
    eligible_img_post = Post.objects.create(
        author=author,
        category=eligible,
        title="With Image",
        image_url="https://media.test/posts/1/ok.webp",
        include_in_gallery=False,
    )
    eligible_text_post = Post.objects.create(
        author=author,
        category=eligible,
        title="No Image",
        caption="Text only",
        include_in_gallery=False,
    )
    ineligible_img_post = Post.objects.create(
        author=author,
        category=cat,
        title="Non Eligible Cat",
        image_url="https://media.test/posts/1/non.webp",
        include_in_gallery=False,
    )

    client = Client()
    client.force_login(author)

    # Toggle on & off for eligible image post
    r_on = client.patch(
        f"/api/posts/{eligible_img_post.public_id}",
        data=json.dumps({"include_in_gallery": True}),
        content_type="application/json",
    )
    assert r_on.status_code == 200
    assert r_on.json()["include_in_gallery"] is True

    r_off = client.patch(
        f"/api/posts/{eligible_img_post.public_id}",
        data=json.dumps({"include_in_gallery": False}),
        content_type="application/json",
    )
    assert r_off.status_code == 200
    assert r_off.json()["include_in_gallery"] is False

    # Rejects opt-in when post has no image
    r_no_img = client.patch(
        f"/api/posts/{eligible_text_post.public_id}",
        data=json.dumps({"include_in_gallery": True}),
        content_type="application/json",
    )
    assert r_no_img.status_code == 422

    # Always allows opt-out even on non-image / ineligible posts
    r_no_img_off = client.patch(
        f"/api/posts/{eligible_text_post.public_id}",
        data=json.dumps({"include_in_gallery": False}),
        content_type="application/json",
    )
    assert r_no_img_off.status_code == 200
    assert r_no_img_off.json()["include_in_gallery"] is False

    # Rejects opt-in on ineligible category
    r_inelig = client.patch(
        f"/api/posts/{ineligible_img_post.public_id}",
        data=json.dumps({"include_in_gallery": True}),
        content_type="application/json",
    )
    assert r_inelig.status_code == 422
    assert r_inelig.json()["code"] == "gallery_not_eligible"

    # Rejects opt-in when an eligible category has been deactivated
    inactive_eligible = PostCategory.objects.create(
        name="Archived Art", slug="archived-art", is_active=False, is_gallery_eligible=True
    )
    inactive_cat_post = Post.objects.create(
        author=author,
        category=inactive_eligible,
        title="Inactive Cat Post",
        image_url="https://media.test/posts/1/inactive.webp",
        include_in_gallery=False,
    )
    r_inactive = client.patch(
        f"/api/posts/{inactive_cat_post.public_id}",
        data=json.dumps({"include_in_gallery": True}),
        content_type="application/json",
    )
    assert r_inactive.status_code == 422
    assert r_inactive.json()["code"] == "gallery_not_eligible"

    # Non-owner cannot edit
    other_client = Client()
    other_client.force_login(other)
    r_other = other_client.patch(
        f"/api/posts/{eligible_img_post.public_id}",
        data=json.dumps({"include_in_gallery": True}),
        content_type="application/json",
    )
    assert r_other.status_code == 404
