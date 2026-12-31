"""Creating a clan and editing its profile. Members and roles live in their own services."""

from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q, Value
from django.db.models.functions import Lower
from django.db.models.lookups import Exact
from django.utils import timezone
from django.utils.text import slugify

from apps.clans import access, text
from apps.clans.applications import close_applications
from apps.clans.events import record_event
from apps.clans.models import Clan, ClanApplication, ClanEvent, ClanMembership, ClanRole
from common.errors import RuleViolation

# Slugs that are, or will be, pages and API paths of their own.
RESERVED_SLUGS = frozenset({"me", "invites", "new", "create", "wars"})
SLUG_STEM_MAX = 45  # leaves room for a tag and a number within Clan.slug
CREATE_ATTEMPTS = 5


def already_in_clan() -> RuleViolation:
    return RuleViolation("already_in_clan", "You're already in a clan.", status=409)


def _same_name(name: str) -> Exact:
    # Lowercased by the database on both sides, exactly as the unique constraint does it.
    return Exact(Lower("name"), Lower(Value(name)))


def _name_holders():
    """Clans whose name, slug and tag are taken: live ones, and disbanded ones still reserved."""
    return Clan.objects.filter(names_released_at__isnull=True)


def _release_expired_names(match: Q) -> None:
    """Free the names of matching clans that were disbanded long enough ago."""
    expired = (
        _name_holders()
        .filter(
            match,
            status=Clan.Status.DISBANDED,
            disbanded_at__lte=timezone.now() - timedelta(days=settings.CLAN_NAME_RESERVE_DAYS),
        )
        .select_for_update()
        .order_by("pk")
    )
    ids = [clan.pk for clan in expired]
    Clan.objects.filter(pk__in=ids).update(names_released_at=timezone.now())


def _check_name_free(name: str, *, clan: Clan | None = None) -> None:
    holders = _name_holders().filter(_same_name(name))
    if clan is not None:
        holders = holders.exclude(pk=clan.pk)
    if holders.exists():
        raise RuleViolation("name_taken", "That name is already taken.", status=409, field="name")


def _check_tag_free(tag: str) -> None:
    if _name_holders().filter(tag=tag).exists():
        raise RuleViolation("tag_taken", "That tag is already taken.", status=409, field="tag")


def _slug_stem(name: str) -> str:
    """Empty when the name has no Latin letters or digits."""
    return slugify(name)[:SLUG_STEM_MAX].strip("-")


def _free_slug(name: str, tag: str) -> str:
    """The name as a slug; with the tag, then a number, when that is empty, taken or reserved."""
    stem = _slug_stem(name)
    with_tag = f"{stem}-{tag.lower()}" if stem else tag.lower()
    taken = RESERVED_SLUGS | set(
        _name_holders().filter(slug__startswith=stem or with_tag).values_list("slug", flat=True)
    )
    number = 2
    slug = stem or with_tag
    while slug in taken:
        if slug == stem and slug != with_tag:
            slug = with_tag
        else:
            slug = f"{with_tag}-{number}"
            number += 1
    return slug


def _check_may_create(user) -> None:
    if user.trust_level < settings.CLAN_MIN_CREATE_TRUST_LEVEL:
        # Trust levels are never shown, so the message doesn't mention them.
        raise RuleViolation(
            "cannot_create_clan",
            "New accounts can't create a clan yet. Join in for a few days, then try again.",
            status=403,
        )
    if ClanMembership.objects.filter(user=user).exists():
        raise already_in_clan()
    since = timezone.now() - timedelta(days=settings.CLAN_CREATE_COOLDOWN_DAYS)
    if Clan.objects.filter(created_by=user, created_at__gt=since).exists():
        raise RuleViolation(
            "create_cooldown",
            "You created a clan recently. Wait a few days before creating another.",
            status=429,
        )


def _insert_clan(user, fields: dict) -> Clan:
    """Create the clan and its leader in one transaction."""
    name, tag = fields["name"], fields["tag"]
    with transaction.atomic():
        user = access.lock_user(user)
        _check_may_create(user)
        slugs = [_slug_stem(name), f"{_slug_stem(name)}-{tag.lower()}", tag.lower()]
        _release_expired_names(Q(_same_name(name)) | Q(tag=tag) | Q(slug__in=slugs))
        _check_name_free(name)
        _check_tag_free(tag)
        clan = Clan.objects.create(
            **fields, slug=_free_slug(name, tag), created_by=user, member_count=1
        )
        ClanMembership.objects.create(clan=clan, user=user, role=ClanRole.LEADER)
        close_applications(
            ClanApplication.objects.filter(user=user), ClanApplication.Status.CANCELLED
        )
        record_event(clan, ClanEvent.Kind.CREATED, actor=user)
    return clan


def create_clan(user, *, name: str, tag: str, **fields) -> Clan:
    fields = {
        key: text.CLEANERS[key](value) if key in text.CLEANERS else value
        for key, value in {"name": name, **fields}.items()
    }
    fields["tag"] = text.clean_tag(tag)
    for _ in range(CREATE_ATTEMPTS):
        try:
            return _insert_clan(user, fields)
        except IntegrityError:
            # Someone else committed between our checks and our insert. Three constraints can fail,
            # so look at what is taken now instead of guessing from the error.
            if ClanMembership.objects.filter(user=user).exists():
                raise already_in_clan() from None
            _check_name_free(fields["name"])
            _check_tag_free(fields["tag"])
            # Neither, so it was the slug: the next attempt picks another.
    raise RuleViolation("name_taken", "That name is already taken.", status=409, field="name")


def update_clan(user, slug: str, **fields) -> Clan:
    """Apply a partial edit. Only keys present in `fields` change; the slug and tag never do."""
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, user, "edit_clan")
        cleaned = {
            key: text.CLEANERS[key](value) if key in text.CLEANERS else value
            for key, value in fields.items()
        }
        changed = [key for key, value in cleaned.items() if getattr(clan, key) != value]
        if not changed:
            return clan
        if "name" in changed:
            _release_expired_names(Q(_same_name(cleaned["name"])))
            _check_name_free(cleaned["name"], clan=clan)
        for key in changed:
            setattr(clan, key, cleaned[key])
        try:
            with transaction.atomic():
                clan.save(update_fields=[*changed, "updated_at"])
        except IntegrityError:
            # Another clan took the name between the check and the save.
            raise RuleViolation(
                "name_taken", "That name is already taken.", status=409, field="name"
            ) from None
        record_event(clan, ClanEvent.Kind.UPDATED, actor=user, details={"fields": sorted(changed)})
    return clan
