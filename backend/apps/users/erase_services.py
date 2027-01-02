"""Erasing the accounts whose 30 days to change one's mind are over.

Everything goes except the places in the Hall of Fame and in clan wars, without the name, and what
moderation.kept_records keeps of somebody who was struck, banned or locked.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import router, transaction
from django.db.models import QuerySet
from django.db.models.deletion import Collector
from django.utils import timezone

from apps.clans.erase_services import keep_clan_images
from apps.clans.membership_services import remove_deleted_user
from apps.exports.services import erase_exports
from apps.media.services import erase_uploads
from apps.moderation.erase_services import erase_evidence
from apps.notifications.models import Notification
from apps.posts import erase_services as post_erasing
from apps.posts.models import CommentSoulShard, Post
from apps.users.models import User
from apps.users.services import invalidate_profile_on_commit, recompute_shards_earned
from apps.users.session_services import delete_sessions
from apps.wars import erase_services as war_erasing

logger = logging.getLogger(__name__)


class FilesLeft(Exception):
    """Storage didn't delete everything. The rows that know the files must stay until it does."""


def _due() -> QuerySet[User]:
    """From the moment that deletion_services.keep_account refuses, so the two never cross."""
    days = timedelta(days=settings.ACCOUNT_DELETION_DAYS)
    return User.objects.filter(deletion_requested_at__lte=timezone.now() - days)


def erase_due_accounts() -> int:
    """Erase every account that is due. Returns how many. One that fails is tried again next time,
    and doesn't keep the others waiting."""
    erased = 0
    for user_id in list(_due().order_by("pk").values_list("pk", flat=True)):
        try:
            erased += erase_account(user_id)
        except Exception:
            logger.exception("Could not erase account %s", user_id)
    return erased


def erase_account(user_id: int) -> bool:
    """Erase one account that is due. False if it isn't.

    The slow parts come first and can be repeated: each leaves the account as it was, minus what is
    gone. The account itself goes last and at once, so until then nothing is forgotten.
    """
    user = _due().filter(pk=user_id).first()
    if user is None:
        return False
    keep_clan_images(user)
    war_erasing.erase_traces(user)
    post_erasing.delete_old_images(user)
    # Both always run, so that one file that won't go doesn't keep the rest.
    if not all([erase_uploads(user), erase_exports(user)]):
        raise FilesLeft
    post_erasing.take_back_interactions(user)
    delete_sessions(user)
    return _delete_row(user)


def _delete_row(user: User) -> bool:
    with transaction.atomic():
        # Locked in the order of the rest of the code: their clan, their posts, then people.
        remove_deleted_user(user)
        own_posts = Post.objects.select_for_update(no_key=True).filter(author=user).order_by("pk")
        list(own_posts.values_list("pk", flat=True))
        # Whoever got Soul Shards for a comment on a post that goes now.
        losing = CommentSoulShard.objects.filter(comment__post__author=user)
        losing = set(losing.values_list("comment__author", flat=True)) - {user.pk}
        people = User.objects.select_for_update(no_key=True).filter(pk__in={user.pk, *losing})
        list(people.order_by("pk").values_list("pk", flat=True))
        if not _due().filter(pk=user.pk).exists():
            transaction.set_rollback(True)
            return False
        post_erasing.leave_hall_of_fame(user)
        erase_evidence(user)
        # "You are the new leader" goes to the whole clan, with who it is.
        Notification.objects.filter(data__leader_id=user.pk).update(data={})
        invalidate_profile_on_commit(user.username)
        _delete_with_admin_log(user)
        for user_id in sorted(losing):
            recompute_shards_earned(user_id)
    return True


def _delete_with_admin_log(user: User) -> None:
    """Delete the account and all that hangs on it. The admin's history names each object that was
    edited there, such as a post by its title, so those lines go too."""
    collector = Collector(using=router.db_for_write(User, instance=user), origin=user)
    collector.collect([user])
    logged = LogEntry.objects.order_by().values_list("content_type", flat=True).distinct()
    logged_types = ContentType.objects.in_bulk(set(logged) - {None}).values()
    logged_models = {content_type.model_class(): content_type for content_type in logged_types}
    rows = [*collector.data.items(), *((rows.model, rows) for rows in collector.fast_deletes)]
    for model, objects in rows:
        if model in logged_models:
            ids = [str(row.pk) for row in objects]
            LogEntry.objects.filter(content_type=logged_models[model], object_id__in=ids).delete()
    collector.delete()
