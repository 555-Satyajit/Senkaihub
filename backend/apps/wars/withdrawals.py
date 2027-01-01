"""Taking entries out of a war while it still accepts them.

The clans app calls this for everyone who leaves, so it must not import that app's services.
"""

from collections.abc import Collection

from django.db.models import QuerySet
from django.utils import timezone

from apps.posts.models import Post
from apps.wars.models import War, WarEntry


def _open_entries() -> QuerySet[WarEntry]:
    """Entries that can still be withdrawn. Later they stay in, whatever happens to the artist."""
    return WarEntry.objects.filter(
        war__status=War.Status.SUBMISSION,
        war__submissions_close_at__gt=timezone.now(),
        war__lineups_closed_at__isnull=True,
    )


def withdraw(entries: QuerySet[WarEntry]) -> None:
    """Remove the entries. Their posts become their authors' alone. The caller locked the clan."""
    rows = dict(entries.values_list("pk", "post_id"))
    if not rows:
        return
    # A members-only post without a clan is only for its author. It must never become public.
    Post.objects.filter(pk__in=rows.values(), audience=Post.Audience.SEALED).update(
        audience=Post.Audience.CLAN, clan=None
    )
    WarEntry.objects.filter(pk__in=rows).delete()


def withdraw_from_clan(clan_id: int, user_ids: Collection[int] | None = None) -> None:
    """These people are leaving the clan, or everyone is. The caller locked the clan."""
    entries = _open_entries().filter(clan_id=clan_id)
    withdraw(entries if user_ids is None else entries.filter(artist_id__in=user_ids))


def drop_entry_of_deleted_post(sender, instance: Post, **kwargs) -> None:
    """Deleting the post withdraws it. Once submissions have closed, the entry stays without it."""
    _open_entries().filter(post_id=instance.pk).delete()
