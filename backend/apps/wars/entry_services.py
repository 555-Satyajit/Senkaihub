"""Members' drawings for the current war, and the clan's choice among them."""

from collections.abc import Collection
from uuid import UUID

from django.db import transaction

from apps.clans.models import Clan, ClanMembership
from apps.posts.apex_status import is_apex_banned
from apps.posts.models import Post, PostCategory
from apps.posts.schemas import PostCreateIn
from apps.posts.services import create_post
from apps.wars import access, lineups
from apps.wars.models import War, WarEntry
from apps.wars.withdrawals import withdraw
from common.errors import RuleViolation


def _lock_open_submissions() -> War:
    war = access.lock_current_war()
    if not access.submissions_are_open(war):
        raise RuleViolation(
            "submissions_closed", "This war isn't taking changes to entries.", status=409
        )
    return war


def _check_has_opponent(war: War, clan: Clan) -> None:
    match = access.match_of_clan(war, clan.pk)
    if match is None or match.is_bye:
        raise RuleViolation("clan_not_in_war", "Your clan isn't fighting in this war.", status=409)


def _check_may_enter(war: War, membership: ClanMembership, user) -> None:
    if membership.joined_at >= war.registration_closes_at:
        raise access.not_eligible(
            "You joined after registration closed. You can enter the next war."
        )
    if is_apex_banned(user):
        raise access.not_eligible("You can't enter wars right now.")


def _check_category(slug: str) -> None:
    allowed = PostCategory.objects.filter(is_active=True, is_war_eligible=True)
    if "\x00" in slug or not allowed.filter(slug=slug).exists():
        raise RuleViolation(
            "category_not_allowed", "Pick one of the drawing categories.", field="category_slug"
        )


def enter_war(
    user, *, title: str, caption: str, category_slug: str, image_upload_id: UUID
) -> WarEntry:
    with transaction.atomic():
        war = _lock_open_submissions()
        clan, membership = access.lock_own_clan(user)
        _check_has_opponent(war, clan)
        _check_may_enter(war, membership, user)
        _check_category(category_slug)
        if WarEntry.objects.filter(war=war, artist=user).exists():
            raise RuleViolation(
                "already_entered", "You already have an entry in this war.", status=409
            )
        # The way every post is made, with its upload scan, copy detection and AI check.
        post = create_post(
            user,
            PostCreateIn(
                title=title.replace("\x00", ""),  # Postgres refuses NUL characters
                caption=caption.replace("\x00", ""),
                category_slug=category_slug,
                image_upload_id=image_upload_id,
                provenance=Post.Provenance.ORIGINAL,
            ),
            sealed_for=clan,
        )
        return WarEntry.objects.create(war=war, clan=clan, artist=user, post=post)


def withdraw_own_entry(user) -> None:
    """Take the entry back. Nothing happens without one. The artist may enter again."""
    with transaction.atomic():
        war = _lock_open_submissions()
        mine = WarEntry.objects.filter(war=war, artist=user)
        clan_id = mine.values_list("clan_id", flat=True).first()
        if clan_id is not None:
            Clan.objects.select_for_update().get(pk=clan_id)
            withdraw(mine)


def _invalid_lineup(message: str) -> RuleViolation:
    return RuleViolation("invalid_lineup", message, field="entry_ids")


def set_lineup(user, entry_ids: Collection[int]) -> None:
    """Choose one to three entries, in the order of their slots. Replaces the lineup so far."""
    with transaction.atomic():
        war = _lock_open_submissions()
        clan, _ = access.lock_own_clan(user, access.MANAGE_WAR)
        _check_has_opponent(war, clan)
        if not 1 <= len(entry_ids) <= len(lineups.SLOTS) or len(set(entry_ids)) != len(entry_ids):
            raise _invalid_lineup("Choose one to three different entries.")
        entries = {
            entry.pk: entry
            for entry in WarEntry.objects.filter(war=war, clan=clan).select_related(
                "post", "artist"
            )
        }
        if not entries.keys() >= set(entry_ids):
            raise _invalid_lineup("One of those entries isn't there any more.")
        chosen = [entries[pk] for pk in entry_ids]
        for entry in chosen:
            if not lineups.can_fight(entry):
                name = entry.post.title if entry.post else "That drawing"
                raise _invalid_lineup(f"“{name}” can't be used in this war. Choose another one.")
        lineups.save(entries.values(), dict(zip(lineups.SLOTS, chosen, strict=False)))


def unseal(war: War, *, publish: bool) -> None:
    """The war is over: its posts stop being secret. The caller locked the war.

    Published lineups become public. Everything else is for the clan's members.
    """
    sealed = Post.objects.filter(war_entry__war=war, audience=Post.Audience.SEALED)
    if publish:
        fought = list(sealed.filter(war_entry__slot__isnull=False).values_list("pk", flat=True))
        Post.objects.filter(pk__in=fought).update(audience=Post.Audience.PUBLIC)
    rest = list(sealed.values_list("pk", flat=True))
    Post.objects.filter(pk__in=rest).update(audience=Post.Audience.CLAN)
