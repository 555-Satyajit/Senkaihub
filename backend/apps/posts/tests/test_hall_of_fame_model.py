import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, RequestFactory

from apps.posts.admin import HallOfFameEntryAdmin
from apps.posts.apex_services import build_hof_snapshot
from apps.posts.models import HallOfFameEntry, Post, PostCategory

User = get_user_model()

SNAPSHOT_KEYS = {
    "post_public_id",
    "title",
    "thumbnail_url",
    "image_url",
    "blur_data_url",
    "is_spoiler",
    "category_slug",
    "category_name",
    "author_username",
    "author_display_name",
    "author_avatar_url",
}


@pytest.fixture
def hof_post(db):
    user = User.objects.create_user(
        username="champion",
        email="champion@example.com",
        password="pw",
        display_name="Apex Champion",
        avatar_url="https://media.test/avatars/champ.webp",
    )
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    return Post.objects.create(
        author=user,
        category=cat,
        title="Winning Piece",
        image_url="https://media.test/posts/1/win.webp",
        thumbnail_url="https://media.test/posts/1/win_thumb.webp",
        blur_data_url="data:image/webp;base64,abc",
        include_in_gallery=True,
    )


@pytest.mark.django_db
def test_build_hof_snapshot_returns_all_keys(hof_post):
    snap = build_hof_snapshot(hof_post)
    assert set(snap.keys()) == SNAPSHOT_KEYS
    assert snap["post_public_id"] == str(hof_post.public_id)
    assert snap["title"] == "Winning Piece"
    assert snap["category_slug"] == "fan-art"
    assert snap["author_username"] == "champion"
    assert snap["author_display_name"] == "Apex Champion"
    assert snap["author_avatar_url"] == "https://media.test/avatars/champ.webp"


@pytest.mark.django_db
def test_hof_entry_survives_post_and_author_deletion(hof_post):
    snap = build_hof_snapshot(hof_post)
    entry = HallOfFameEntry.objects.create(
        period_type=HallOfFameEntry.PERIOD_WEEKLY,
        period_key="2026-W50",
        scope="all",
        rank=1,
        post=hof_post,
        author=hof_post.author,
        score=99.5,
        shards=42,
        comments=7,
        snapshot=snap,
    )
    assert str(entry) == "weekly 2026-W50 [all] #1"

    author = hof_post.author
    hof_post.delete()
    entry.refresh_from_db()
    assert entry.post is None
    assert entry.snapshot == snap

    author.delete()
    entry.refresh_from_db()
    assert entry.author is None
    assert entry.snapshot == snap


@pytest.mark.django_db
def test_hof_unique_slot_constraint(hof_post):
    HallOfFameEntry.objects.create(
        period_type=HallOfFameEntry.PERIOD_WEEKLY,
        period_key="2026-W50",
        scope="all",
        rank=1,
        post=hof_post,
        author=hof_post.author,
        score=50.0,
        snapshot=build_hof_snapshot(hof_post),
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        HallOfFameEntry.objects.create(
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W50",
            scope="all",
            rank=1,
            post=None,
            author=None,
            score=49.0,
            snapshot={},
        )


@pytest.mark.django_db
def test_hof_unique_post_per_period_constraint(hof_post):
    HallOfFameEntry.objects.create(
        period_type=HallOfFameEntry.PERIOD_MONTHLY,
        period_key="2026-12",
        scope="fan-art",
        rank=1,
        post=hof_post,
        author=hof_post.author,
        score=80.0,
        snapshot=build_hof_snapshot(hof_post),
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        HallOfFameEntry.objects.create(
            period_type=HallOfFameEntry.PERIOD_MONTHLY,
            period_key="2026-12",
            scope="fan-art",
            rank=2,
            post=hof_post,
            author=hof_post.author,
            score=70.0,
            snapshot=build_hof_snapshot(hof_post),
        )


@pytest.mark.django_db
@pytest.mark.parametrize("bad_rank", [0, 11])
def test_hof_rank_check_constraint(hof_post, bad_rank):
    with pytest.raises(IntegrityError), transaction.atomic():
        HallOfFameEntry.objects.create(
            period_type=HallOfFameEntry.PERIOD_YEARLY,
            period_key="2026",
            scope="all",
            rank=bad_rank,
            post=hof_post,
            author=hof_post.author,
            score=10.0,
            snapshot=build_hof_snapshot(hof_post),
        )


@pytest.mark.django_db
def test_hof_admin_changelist_loads_and_uses_model_permissions(hof_post):
    entry = HallOfFameEntry.objects.create(
        period_type=HallOfFameEntry.PERIOD_WEEKLY,
        period_key="2026-W50",
        scope="all",
        rank=1,
        post=hof_post,
        author=hof_post.author,
        score=55.0,
        snapshot=build_hof_snapshot(hof_post),
    )
    superuser = User.objects.create_superuser(
        username="hof_admin", email="hof_admin@example.com", password="pw"
    )
    staff_no_perm = User.objects.create_user(
        username="hof_staff_ro",
        email="hof_staff_ro@example.com",
        password="pw",
        is_staff=True,
    )
    client = Client()
    client.force_login(superuser)
    res = client.get("/admin/posts/halloffameentry/")
    assert res.status_code == 200
    assert b"Winning Piece" in res.content

    model_admin = HallOfFameEntryAdmin(HallOfFameEntry, AdminSite())
    req = RequestFactory().get("/admin/posts/halloffameentry/")
    req.user = superuser
    assert model_admin.has_add_permission(req) is True
    assert model_admin.has_change_permission(req, entry) is True
    assert model_admin.has_delete_permission(req, entry) is True

    req.user = staff_no_perm
    assert model_admin.has_add_permission(req) is False
    assert model_admin.has_change_permission(req, entry) is False
    assert model_admin.has_delete_permission(req, entry) is False
