"""What people may read about wars.

Nothing here may hint at entries, lineups, duels or votes before the war is published.
"""

from django.conf import settings
from django.utils import timezone

from apps.clans.models import Clan, ClanMembership
from apps.clans.permissions import has_permission
from apps.clans.selectors import clan_mini, membership_of
from apps.posts.apex_status import is_apex_banned
from apps.posts.models import Post
from apps.posts.selectors import _visibility_q
from apps.wars import access, calendar
from apps.wars.models import War, WarEntry, WarMatch, WarRegistration
from common.errors import RuleViolation

MAX_ID = 2**63 - 1


def shown_clan(clan: Clan | None) -> dict | None:
    """Only active clans, as on posts: a name that an admin hid mustn't live on in its wars."""
    return clan_mini(clan) if clan is not None and clan.status == Clan.Status.ACTIVE else None


def _match_out(match: WarMatch, war: War) -> dict:
    return {
        "id": match.pk,
        "clan_a": shown_clan(match.clan_a),
        "clan_b": shown_clan(match.clan_b),
        "is_bye": match.is_bye,
        "result": match.result if war.status == War.Status.PUBLISHED else None,
    }


def match_of(matches: list[WarMatch], clan_id: int) -> WarMatch | None:
    return next((m for m in matches if clan_id in (m.clan_a_id, m.clan_b_id)), None)


def _viewer_out(war: War, matches: list[WarMatch], membership: ClanMembership, user) -> dict:
    clan = membership.clan
    is_active = clan.status == Clan.Status.ACTIVE
    can_manage = is_active and has_permission(membership.role, access.MANAGE_WAR)
    registered = WarRegistration.objects.filter(war=war, clan=clan).exists()
    match = match_of(matches, clan.pk)
    fights = match is not None and not match.is_bye
    may_change_entries = is_active and fights and access.submissions_are_open(war)
    may_change_registration = can_manage and access.registration_is_open(war)
    return {
        "clan_slug": clan.slug,
        "registered": registered,
        "match_id": match.pk if match else None,
        "has_bye": match is not None and match.is_bye,
        "can_manage": can_manage,
        "can_register": may_change_registration
        and not registered
        and clan.member_count >= settings.WAR_MIN_MEMBERS,
        "can_withdraw": may_change_registration and registered,
        "can_submit": may_change_entries
        and membership.joined_at < war.registration_closes_at
        and not is_apex_banned(user)
        and not WarEntry.objects.filter(war=war, artist=user).exists(),
        "can_set_lineup": may_change_entries and can_manage,
    }


def war_out(war: War, viewer) -> dict:
    matches = list(war.matches.select_related("clan_a", "clan_b"))
    membership = membership_of(viewer)
    return {
        "id": war.pk,
        "season": war.season.number,
        "number": war.number,
        "theme": war.theme,
        "status": war.status,
        "starts_at": war.starts_at,
        "registration_closes_at": war.registration_closes_at,
        "submissions_close_at": war.submissions_close_at,
        "voting_closes_at": war.voting_closes_at,
        "results_at": war.results_at,
        "server_time": timezone.now(),
        "matches": [_match_out(match, war) for match in matches],
        "viewer": _viewer_out(war, matches, membership, viewer) if membership else None,
    }


def get_current_war(viewer) -> dict:
    war = access.current_war()
    if war is None:
        raise access.no_current_war()
    return war_out(war, viewer)


def get_war(war_id: int, viewer) -> dict:
    war = None
    if 0 < war_id <= MAX_ID:
        war = War.objects.select_related("season", "theme").filter(pk=war_id).first()
    if war is None:
        raise RuleViolation("war_not_found", "War not found.", status=404)
    return war_out(war, viewer)


def get_schedule() -> dict:
    now = timezone.now()
    slot = calendar.slot_at(now)
    is_due = (
        now < slot.registration_closes_at
        and not War.objects.filter(starts_at__gte=slot.starts_at).exists()
    )
    last = War.objects.filter(status=War.Status.PUBLISHED).order_by("-starts_at")
    return {
        "server_time": now,
        "next_opens_at": slot.starts_at if is_due else calendar.next_opening(now),
        "last_results_war_id": last.values_list("pk", flat=True).first(),
    }


def _entry_out(entry: WarEntry, viewer, *, show_slot: bool) -> dict:
    post, artist = entry.post, entry.artist
    return {
        "id": entry.pk,
        "artist": {
            "username": artist.username,
            "display_name": artist.display_name,
            "avatar_url": artist.avatar_url,
        },
        "is_mine": entry.artist_id == viewer.pk,
        "post_id": post.public_id,
        "title": post.title,
        "caption": post.caption,
        "image_url": post.image_url,
        "thumbnail_url": post.thumbnail_url,
        "blur_data_url": post.blur_data_url,
        "slot": entry.slot if show_slot else None,
        "created_at": entry.created_at,
    }


def list_entries(viewer) -> list[dict]:
    """The clan's entries for those who choose its lineup, and everybody else's own.

    Posts are filtered by the usual rule too, so nothing is listed that can't be opened.
    """
    war = access.current_war()
    if war is None:
        raise access.no_current_war()
    membership = membership_of(viewer)
    manages = membership is not None and has_permission(membership.role, access.MANAGE_WAR)
    entries = WarEntry.objects.filter(
        war=war, artist__isnull=False, post__in=Post.objects.filter(_visibility_q(viewer))
    )
    entries = entries.filter(clan=membership.clan_id) if manages else entries.filter(artist=viewer)
    found = entries.select_related("post", "artist").order_by("created_at", "pk")
    return [_entry_out(entry, viewer, show_slot=manages) for entry in found]
