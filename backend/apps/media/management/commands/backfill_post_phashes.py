from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.media import images, storage
from apps.media.models import MediaUpload
from apps.media.scanners.phash import hash_pair
from apps.posts.models import Post


def _legacy_upload(post: Post, key: str) -> None:
    """Give a post from before uploads had rows its own claimed row, so its hash has a place.

    Dated like the post, or it would use up the author's upload quota.
    """
    with transaction.atomic():
        upload = MediaUpload.objects.create(
            owner_id=post.author_id,
            kind=MediaUpload.Kind.POST,
            status=MediaUpload.Status.READY,
            content_type="image/webp",
            result_key=key,
            thumb_key=storage.key_from_public_url(post.thumbnail_url) or "",
            blur_data_url=post.blur_data_url,
            claimed_at=timezone.now(),
        )
        MediaUpload.objects.filter(pk=upload.pk).update(created_at=post.created_at)
        linked = Post.objects.filter(pk=post.pk, image_upload__isnull=True).update(
            image_upload=upload
        )
        if not linked:  # deleted or linked meanwhile
            upload.delete()
            return
    post.image_upload = upload


class Command(BaseCommand):
    help = (
        "Hash the images of existing posts, so new copies of them are found. Safe to run again: "
        "it only looks at posts without a hash. Records no signals."
    )

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=100)

    def handle(self, *args, batch_size: int, **options):
        todo = (
            Post.objects.exclude(image_url="")
            .filter(Q(image_upload__isnull=True) | Q(image_upload__phash__isnull=True))
            .select_related("image_upload")
            .order_by("pk")
        )
        counts = {"hashed": 0, "too plain": 0, "not ours": 0, "failed": 0}
        last_pk = 0
        # By key instead of one long cursor: each image takes a download.
        while batch := list(todo.filter(pk__gt=last_pk)[:batch_size]):
            last_pk = batch[-1].pk
            for post in batch:
                counts[self._hash(post)] += 1
            self.stdout.write(f"Up to post {last_pk}: {counts}")
        self.stdout.write(self.style.SUCCESS(f"Done: {counts}"))

    def _hash(self, post: Post) -> str:
        key = storage.key_from_public_url(post.image_url)
        if key is None:
            return "not ours"
        try:
            data = storage.download(key, max_bytes=settings.MEDIA_POST_MAX_BYTES)
            hashes = hash_pair(images.open_image(data))
        except (
            *storage.STORAGE_ERRORS,
            storage.ObjectMissing,
            storage.ObjectTooLarge,
            images.InvalidImage,
        ) as exc:
            self.stderr.write(f"Post {post.pk}: {exc!r}")
            return "failed"
        if hashes is None:
            return "too plain"
        if post.image_upload is None:
            _legacy_upload(post, key)
        MediaUpload.objects.filter(pk=post.image_upload_id).update(
            phash=hashes[0],
            phash_mirror=hashes[1],
            duplicates_checked_at=timezone.now(),  # or the hourly job would check every old post
        )
        return "hashed"
