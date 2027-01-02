"""What a clan keeps of a member whose account is erased."""

from django.db import transaction

from apps.clans.models import Clan
from apps.clans.services import IMAGES
from apps.media import storage
from apps.media.services import copy_for_clan, result_url, use_copy


def keep_clan_images(user) -> None:
    """Crests and banners belong to the clan, so a copy replaces each one this person uploaded.

    The original goes with their other files. Storage errors propagate, and running it again only
    does what is left.
    """
    for image in IMAGES:
        clans = Clan.objects.filter(**{f"{image}_upload__owner": user})
        for clan in clans.select_related(f"{image}_upload"):
            original = getattr(clan, f"{image}_upload")
            try:
                copy = copy_for_clan(original)
            except (storage.ObjectMissing, storage.ObjectTooLarge):
                copy = None  # the clan's page shows a broken image already
            with transaction.atomic():
                clan = Clan.objects.select_for_update().get(pk=clan.pk)
                if getattr(clan, f"{image}_upload_id") != original.pk:
                    continue  # replaced meanwhile; the unused copy is cleaned up by the media app
                if copy is not None:
                    use_copy(copy)
                setattr(clan, f"{image}_upload", copy)
                setattr(clan, f"{image}_url", (result_url(copy) or "") if copy else "")
                clan.save(update_fields=[f"{image}_upload", f"{image}_url", "updated_at"])
