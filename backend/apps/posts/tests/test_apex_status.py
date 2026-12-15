import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.messages.storage.fallback import FallbackStorage
from django.test import Client, RequestFactory

from apps.posts.admin import PostAdmin
from apps.posts.apex_status import apex_allowed_q
from apps.posts.models import Post, PostCategory
from apps.posts.services import exclude_post, hold_post, release_post
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

ELIGIBLE, HELD, EXCLUDED = Post.ApexStatus.ELIGIBLE, Post.ApexStatus.HELD, Post.ApexStatus.EXCLUDED


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Fan Art", slug="fan-art")


def _post(category, status=ELIGIBLE, **fields) -> Post:
    return Post.objects.create(
        author=UserFactory(), category=category, title="Art", apex_status=status, **fields
    )


def test_new_posts_are_eligible(category):
    post = Post.objects.create(author=UserFactory(), category=category, title="Art")
    assert post.apex_status == ELIGIBLE
    assert post.apex_status_changed_at is None


@pytest.mark.parametrize(
    ("start", "action", "end", "changed"),
    [
        (ELIGIBLE, "hold", HELD, True),
        (HELD, "hold", HELD, False),
        (EXCLUDED, "hold", EXCLUDED, False),
        (HELD, "release", ELIGIBLE, True),
        (ELIGIBLE, "release", ELIGIBLE, False),
        (EXCLUDED, "release", EXCLUDED, False),  # release never un-excludes
        (ELIGIBLE, "exclude", EXCLUDED, True),
        (HELD, "exclude", EXCLUDED, True),
        (EXCLUDED, "exclude", EXCLUDED, False),
    ],
)
def test_transitions(category, start, action, end, changed):
    post = _post(category, start)
    apply = {
        "hold": lambda p: hold_post(p, "ai metadata"),
        "release": release_post,
        "exclude": lambda p: exclude_post(p, "stolen"),
    }[action]

    assert apply(post) is changed

    post.refresh_from_db()
    assert post.apex_status == end
    assert (post.apex_status_changed_at is not None) is changed


def test_reason_is_recorded_and_cleared_on_release(category):
    post = _post(category)
    hold_post(post, "x" * 300)
    post.refresh_from_db()
    assert post.apex_status_reason == "x" * 200
    release_post(post)
    post.refresh_from_db()
    assert post.apex_status_reason == ""


def test_transition_uses_the_locked_db_status_not_a_stale_instance(category):
    post = _post(category)
    stale = Post.objects.get(pk=post.pk)
    exclude_post(post, "stolen")
    assert release_post(stale) is False
    assert stale.apex_status == EXCLUDED


def test_apex_allowed_q(category):
    eligible = _post(category, ELIGIBLE)
    _post(category, HELD)
    _post(category, EXCLUDED)
    assert list(Post.objects.filter(apex_allowed_q())) == [eligible]
    assert apex_allowed_q("post__").children == [("post__apex_status", ELIGIBLE)]


def test_feed_and_detail_still_show_held_and_excluded_posts(category):
    held = _post(category, HELD, caption="held")
    excluded = _post(category, EXCLUDED, caption="excluded")
    client = Client()

    feed = client.get("/api/posts/").json()
    assert {item["public_id"] for item in feed["items"]} == {
        str(held.public_id),
        str(excluded.public_id),
    }
    for post in (held, excluded):
        detail = client.get(f"/api/posts/{post.public_id}")
        assert detail.status_code == 200
        assert "apex_status" not in detail.json()
    assert all("apex_status" not in item for item in feed["items"])


def test_admin_actions_record_the_admin_as_reason(category):
    admin_user = UserFactory(username="mod1", is_staff=True, is_superuser=True)
    a, b = _post(category), _post(category, HELD)
    request = RequestFactory().post("/admin/")
    request.user = admin_user
    request.session = {}
    request._messages = FallbackStorage(request)
    model_admin = PostAdmin(Post, AdminSite())

    model_admin.hold_from_apex(request, Post.objects.filter(pk=a.pk))
    model_admin.release_to_apex(request, Post.objects.filter(pk=b.pk))
    model_admin.exclude_from_apex(request, Post.objects.filter(pk=b.pk))

    a.refresh_from_db()
    b.refresh_from_db()
    assert (a.apex_status, a.apex_status_reason) == (HELD, "admin mod1")
    assert (b.apex_status, b.apex_status_reason) == (EXCLUDED, "admin mod1")


def test_transition_on_a_deleted_post_is_a_no_op(category):
    post = _post(category)
    Post.objects.filter(pk=post.pk).delete()
    assert hold_post(post, "x") is False
    assert release_post(post) is False
    assert exclude_post(post, "x") is False


def _admin_request():
    request = RequestFactory().post("/admin/")
    request.user = UserFactory(is_staff=True, is_superuser=True)
    request.session = {}
    request._messages = FallbackStorage(request)
    return request


def test_admin_action_skips_posts_deleted_mid_action(category):
    gone, kept = _post(category), _post(category)
    queryset = list(Post.objects.filter(pk__in=[gone.pk, kept.pk]).order_by("pk"))
    Post.objects.filter(pk=gone.pk).delete()
    PostAdmin(Post, AdminSite()).hold_from_apex(_admin_request(), queryset)
    kept.refresh_from_db()
    assert kept.apex_status == HELD


class _Form:
    def __init__(self, *changed):
        self.changed_data = list(changed)


def test_admin_post_edit_does_not_undo_a_concurrent_apex_change(category):
    post = _post(category, likes_count=0)
    stale = Post.objects.get(pk=post.pk)  # the admin form loads the post...
    hold_post(post, "ai metadata")  # ...a detector holds it...
    Post.objects.filter(pk=post.pk).update(likes_count=5)  # ...and a flush lands
    stale.title = "Edited"
    PostAdmin(Post, AdminSite()).save_model(_admin_request(), stale, _Form("title"), change=True)

    post.refresh_from_db()
    assert (post.title, post.apex_status) == ("Edited", HELD)
    assert post.apex_status_reason == "ai metadata"
    assert post.likes_count == 5


def test_provenance_and_source_url_are_read_only_in_admin():
    assert {"provenance", "source_url"} <= set(PostAdmin.readonly_fields)
