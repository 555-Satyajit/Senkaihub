"""What the clan wars know about somebody whose account is erased. Results and votes stay."""

from apps.media import storage
from apps.wars.models import WarEntry, WarVote


def erase_traces(user) -> None:
    """Storage errors propagate. Running it again only does what is left."""
    entries = WarEntry.objects.filter(artist=user).exclude(blind_image_url="")
    for pk, url in list(entries.values_list("pk", "blind_image_url")):
        storage.delete(storage.key_from_public_url(url) or "")
        WarEntry.objects.filter(pk=pk).update(blind_image_url="")
    WarVote.objects.filter(voter=user).exclude(ip_hash="").update(ip_hash="")
