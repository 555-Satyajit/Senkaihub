import uuid
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase, override_settings

from apps.posts.models import Post, PostCategory, PostComment

User = get_user_model()


class PostCommentModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="commenter",
            email="commenter@example.com",
            password="password123",
        )
        self.category = PostCategory.objects.create(name="General", slug="general")
        self.post = Post.objects.create(
            author=self.user,
            category=self.category,
            title="Test post for comments",
        )

    def test_post_comment_supports_reply_to_tombstone_and_idempotency(self):
        key = uuid.uuid4()
        parent = PostComment.objects.create(
            post=self.post,
            author=self.user,
            content="Parent comment",
            idempotency_key=key,
        )
        reply = PostComment.objects.create(
            post=self.post,
            author=self.user,
            content="WhatsApp-style reply",
            reply_to=parent,
        )

        self.assertEqual(reply.reply_to_id, parent.id)
        self.assertFalse(parent.is_deleted)
        self.assertIsNone(parent.deleted_at)
        self.assertIsNone(parent.edited_at)
        self.assertEqual(parent.reply_count, 0)
        self.assertEqual(parent.like_count, 0)

        with self.assertRaises(IntegrityError):
            PostComment.objects.create(
                post=self.post,
                author=self.user,
                content="Duplicate key",
                idempotency_key=key,
            )


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class CommentAntiSpamTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.user = User.objects.create_user(
            username="spammer",
            email="spammer@example.com",
            password="password123",
        )
        self.category = PostCategory.objects.create(name="General", slug="general-spam")
        self.post = Post.objects.create(
            author=self.user,
            category=self.category,
            title="Spam target post",
        )

    def test_duplicate_content_spam_is_blocked(self):
        from ninja.errors import HttpError
        from apps.posts.services import check_duplicate_comment_content

        check_duplicate_comment_content(self.user.id, self.post.id, "  Hello   World! ")
        with self.assertRaises(HttpError) as ctx:
            check_duplicate_comment_content(self.user.id, self.post.id, "hello world!")
        self.assertEqual(ctx.exception.status_code, 429)

    def test_comment_rate_limit_blocks_flood(self):
        from ninja.errors import HttpError
        from apps.posts.services import check_comment_rate_limit

        for _ in range(10):
            check_comment_rate_limit(self.user.id)

        with self.assertRaises(HttpError) as ctx:
            check_comment_rate_limit(self.user.id)
        self.assertEqual(ctx.exception.status_code, 429)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class CommentServiceConcurrencyTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.user = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="password123",
        )
        self.other_user = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="password123",
        )
        self.category = PostCategory.objects.create(name="General", slug="general-svc")
        self.post = Post.objects.create(
            author=self.user,
            category=self.category,
            title="Primary post",
        )
        self.other_post = Post.objects.create(
            author=self.user,
            category=self.category,
            title="Other post",
        )

    def test_idempotency_key_prevents_duplicate_creation_and_counter_drift(self):
        from apps.posts.services import add_comment

        key = uuid.uuid4()
        c1 = add_comment(self.user, self.post.public_id, "First!", idempotency_key=key)
        c2 = add_comment(self.user, self.post.public_id, "First!", idempotency_key=key)

        self.assertEqual(c1.id, c2.id)
        self.post.refresh_from_db()
        self.assertEqual(self.post.comments_count, 1)

    def test_reply_to_other_post_or_deleted_comment_fails(self):
        from ninja.errors import HttpError
        from apps.posts.services import add_comment, soft_delete_comment

        other_comment = add_comment(self.user, self.other_post.public_id, "Other post comment")
        with self.assertRaises(HttpError) as ctx:
            add_comment(self.user, self.post.public_id, "Cross-post reply", reply_to_id=other_comment.id)
        self.assertEqual(ctx.exception.status_code, 404)

        parent = add_comment(self.user, self.post.public_id, "Parent to delete")
        soft_delete_comment(self.user, parent.id)
        with self.assertRaises(HttpError) as ctx2:
            add_comment(self.other_user, self.post.public_id, "Reply to deleted", reply_to_id=parent.id)
        self.assertEqual(ctx2.exception.status_code, 409)

    def test_edit_after_delete_fails_and_double_delete_never_goes_negative(self):
        from ninja.errors import HttpError
        from apps.posts.services import add_comment, soft_delete_comment, update_comment

        c = add_comment(self.user, self.post.public_id, "Will be deleted")
        soft_delete_comment(self.user, c.id)

        self.post.refresh_from_db()
        self.assertEqual(self.post.comments_count, 0)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class CommentPaginationSelectorTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.user = User.objects.create_user(
            username="reader",
            email="reader@example.com",
            password="password123",
        )
        self.category = PostCategory.objects.create(name="General", slug="general-read")
        self.post = Post.objects.create(
            author=self.user,
            category=self.category,
            title="Paginated post",
        )

    def test_cursor_pagination_no_drift_and_tombstone_reply_to(self):
        from apps.posts.selectors import list_post_comments
        from apps.posts.services import add_comment, soft_delete_comment

        c1 = add_comment(self.user, self.post.public_id, "Comment 1")
        c2 = add_comment(self.user, self.post.public_id, "Comment 2", reply_to_id=c1.id)
        c3 = add_comment(self.user, self.post.public_id, "Comment 3")
        soft_delete_comment(self.user, c1.id)

        page1 = list_post_comments(self.user, self.post.public_id, limit=2)
        self.assertEqual([item["id"] for item in page1["items"]], [c1.id, c2.id])
        self.assertIsNotNone(page1["next_cursor"])

        # Tombstone on c1 and reply_to on c2
        self.assertTrue(page1["items"][0]["is_deleted"])
        self.assertEqual(page1["items"][0]["content"], "")
        self.assertTrue(page1["items"][1]["reply_to"]["is_deleted"])
        self.assertEqual(page1["items"][1]["reply_to"]["id"], c1.id)

        # New comment arrives while scrolling
        c4 = add_comment(self.user, self.post.public_id, "Comment 4")

        page2 = list_post_comments(
            self.user, self.post.public_id, cursor=page1["next_cursor"], limit=2
        )
        self.assertEqual([item["id"] for item in page2["items"]], [c3.id, c4.id])
        self.assertIsNone(page2["next_cursor"])

        with self.assertRaises(HttpError) as ctx:
            update_comment(self.user, c.id, "Resurrected?")
        self.assertEqual(ctx.exception.status_code, 404)

        with self.assertRaises(HttpError) as ctx2:
            soft_delete_comment(self.user, c.id)
        self.assertEqual(ctx2.exception.status_code, 404)

        self.post.refresh_from_db()
        self.assertEqual(self.post.comments_count, 0)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class CommentPaginationSelectorTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.user = User.objects.create_user(
            username="reader",
            email="reader@example.com",
            password="password123",
        )
        self.category = PostCategory.objects.create(name="General", slug="general-read")
        self.post = Post.objects.create(
            author=self.user,
            category=self.category,
            title="Paginated post",
        )

    def test_cursor_pagination_no_drift_and_tombstone_reply_to(self):
        from apps.posts.selectors import list_post_comments
        from apps.posts.services import add_comment, soft_delete_comment

        c1 = add_comment(self.user, self.post.public_id, "Comment 1")
        c2 = add_comment(self.user, self.post.public_id, "Comment 2", reply_to_id=c1.id)
        c3 = add_comment(self.user, self.post.public_id, "Comment 3")
        soft_delete_comment(self.user, c1.id)

        page1 = list_post_comments(self.user, self.post.public_id, limit=2)
        self.assertEqual([item["id"] for item in page1["items"]], [c1.id, c2.id])
        self.assertIsNotNone(page1["next_cursor"])

        # Tombstone on c1 and reply_to on c2
        self.assertTrue(page1["items"][0]["is_deleted"])
        self.assertEqual(page1["items"][0]["content"], "")
        self.assertTrue(page1["items"][1]["reply_to"]["is_deleted"])
        self.assertEqual(page1["items"][1]["reply_to"]["id"], c1.id)

        # New comment arrives while scrolling
        c4 = add_comment(self.user, self.post.public_id, "Comment 4")

        page2 = list_post_comments(
            self.user, self.post.public_id, cursor=page1["next_cursor"], limit=2
        )
        self.assertEqual([item["id"] for item in page2["items"]], [c3.id, c4.id])
        self.assertIsNone(page2["next_cursor"])
