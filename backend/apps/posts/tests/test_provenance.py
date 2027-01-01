import json

import pytest
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.test import Client, override_settings

from apps.posts.apex_status import provenance_apex_q
from apps.posts.models import Post, PostCategory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

P = Post.Provenance


@pytest.fixture
def categories():
    return (
        PostCategory.objects.create(name="Fan Art", slug="fan-art"),
        PostCategory.objects.create(name="AI Art", slug="ai-art", is_ai_category=True),
    )


@pytest.mark.parametrize(
    ("provenance", "ai_category", "eligible"),
    [
        (P.ORIGINAL, False, True),
        (P.ORIGINAL, True, True),
        (P.REPOST, False, False),
        (P.REPOST, True, False),
        (P.AI_ASSISTED, False, False),
        (P.AI_ASSISTED, True, True),
        (P.AI_GENERATED, False, False),
        (P.AI_GENERATED, True, True),
    ],
)
def test_provenance_apex_q_matches_the_rule_table(categories, provenance, ai_category, eligible):
    normal, ai = categories
    post = Post.objects.create(
        author=UserFactory(),
        category=ai if ai_category else normal,
        title="Art",
        provenance=provenance,
        source_url="https://www.pixiv.net/en/artworks/1" if provenance == P.REPOST else "",
    )
    assert Post.objects.filter(provenance_apex_q()).filter(pk=post.pk).exists() is eligible


def test_provenance_apex_q_supports_a_prefix():
    q = provenance_apex_q("post__")
    assert ("post__provenance", P.ORIGINAL) in q.children


def test_feed_and_detail_include_provenance_fields(categories):
    normal, _ = categories
    post = Post.objects.create(
        author=UserFactory(),
        category=normal,
        title="Repost",
        caption="credit",
        provenance=P.REPOST,
        source_url="https://www.pixiv.net/en/artworks/9",
    )
    client = Client()
    item = client.get("/api/posts/").json()["items"][0]
    detail = client.get(f"/api/posts/{post.public_id}").json()
    for data in (item, detail):
        assert data["provenance"] == "repost"
        assert data["source_url"] == "https://www.pixiv.net/en/artworks/9"


def test_provenance_cannot_be_changed_after_creation(categories):
    normal, _ = categories
    author = UserFactory()
    post = Post.objects.create(author=author, category=normal, title="Art", caption="x")
    client = Client()
    client.force_login(author)
    res = client.patch(
        f"/api/posts/{post.public_id}",
        data=json.dumps({"caption": "edited", "provenance": "repost", "source_url": "https://a.b"}),
        content_type="application/json",
    )
    assert res.status_code == 200
    post.refresh_from_db()
    assert (post.caption, post.provenance, post.source_url) == ("edited", P.ORIGINAL, "")


def test_existing_posts_migrate_as_original():
    """Rows written before the migration get provenance 'original' and an empty source."""
    with connection.cursor() as cursor:  # a column of that time, dropped by 0018
        cursor.execute("ALTER TABLE posts_post ADD COLUMN clan_name varchar(80) DEFAULT ''")
    with override_settings(MIGRATION_MODULES={}):
        loader = MigrationLoader(connection)
        migration = loader.get_migration("posts", "0011_integrity_fields")
        before = loader.project_state(
            [n for n in loader.graph.leaf_nodes() if n[0] != "posts"]
            + [("posts", "0010_post_gallery_index")]
        )
        HistUser = before.apps.get_model("users", "User")
        HistCategory = before.apps.get_model("posts", "PostCategory")
        HistPost = before.apps.get_model("posts", "Post")
        author = HistUser.objects.create(username="mig_prov", email="mig_prov@example.com")
        category = HistCategory.objects.create(name="Mig Prov", slug="mig-prov")
        old = HistPost.objects.create(author=author, category=category, title="Old")

        field = migration.operations[[op.name for op in migration.operations].index("provenance")]
        assert field.field.db_default == P.ORIGINAL

    post = Post.objects.get(pk=old.pk)
    assert post.provenance == P.ORIGINAL
    assert post.source_url == ""
    assert post.apex_status == Post.ApexStatus.ELIGIBLE
    assert PostCategory.objects.get(pk=category.pk).is_ai_category is False
