"""The anonymous copies of the drawings that voters see.

A post's image address contains its owner's id. So each chosen drawing gets a copy with a random
name and nothing in it but pixels. Storage is slow and can fail, so none of this runs inside a
transaction, and each run only makes the copies that are missing.
"""

import logging
from random import SystemRandom
from uuid import uuid4

from django.conf import settings
from django.db.models import QuerySet

from apps.media import storage
from apps.media.images import InvalidImage, encode_anonymous
from apps.wars.models import FINAL_STATUSES, War, WarEntry

logger = logging.getLogger(__name__)

# They are deleted when the war is over, so nothing may keep them for long.
CACHE_CONTROL = "public, max-age=3600"
# With storage down, every further attempt only costs time. The next run goes on.
MAX_FAILURES = 3
# Converting can leave a file slightly larger than the upload it came from.
MAX_BYTES = 2 * settings.MEDIA_POST_MAX_BYTES


def _missing(war_id: int) -> QuerySet[WarEntry]:
    return WarEntry.objects.filter(
        war_id=war_id, slot__isnull=False, post__isnull=False, blind_image_url=""
    )


def make_missing(war_id: int) -> bool:
    """Copy every chosen drawing that has no copy yet. False if storage failed."""
    entries = list(_missing(war_id).select_related("post"))
    # In random order: the storage shows when each file was made, and neighbours would tell which
    # drawings belong to one clan.
    SystemRandom().shuffle(entries)
    failures = 0
    for entry in entries:
        try:
            _copy(entry)
        except (storage.ObjectMissing, storage.ObjectTooLarge, InvalidImage):
            # It will never work, and the other duels mustn't wait for it.
            logger.exception("No anonymous copy of war entry %s is possible", entry.pk)
        except storage.STORAGE_ERRORS:
            logger.warning("Could not copy war entry %s", entry.pk, exc_info=True)
            failures += 1
            if failures == MAX_FAILURES:
                break
    return failures == 0


def _copy(entry: WarEntry) -> None:
    source = storage.key_from_public_url(entry.post.image_url)
    if source is None:
        raise storage.ObjectMissing(entry.post.image_url)
    # Downloaded and uploaded again: a copy inside the storage would keep the object's metadata.
    data = encode_anonymous(storage.download(source, max_bytes=MAX_BYTES))
    key = f"wars/{uuid4()}.webp"
    storage.upload(key, data, content_type="image/webp", cache_control=CACHE_CONTROL)
    url = storage.public_url(key)
    if not WarEntry.objects.filter(pk=entry.pk, blind_image_url="").update(blind_image_url=url):
        storage.delete(key)  # another worker was faster


def delete_finished() -> None:
    """Delete the copies of wars that are over. What fails is tried again by the next run."""
    finished: QuerySet[War] = War.objects.filter(status__in=FINAL_STATUSES)
    entries = WarEntry.objects.filter(war__in=finished).exclude(blind_image_url="")
    for pk, url in list(entries.values_list("pk", "blind_image_url")):
        try:
            storage.delete(storage.key_from_public_url(url) or "")
        except storage.STORAGE_ERRORS:
            logger.warning("Could not delete the copy of war entry %s", pk, exc_info=True)
            return
        WarEntry.objects.filter(pk=pk).update(blind_image_url="")
