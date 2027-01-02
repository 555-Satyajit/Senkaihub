"""The groups people choose by on the settings page. Every kind belongs to exactly one, except
those in BELL_ONLY."""

from dataclasses import dataclass

from apps.notifications.models import Notification, NotificationChoice

Kind = Notification.Kind
Group = NotificationChoice.Group
Choice = NotificationChoice.Choice


@dataclass(frozen=True)
class GroupRule:
    kinds: tuple[Kind, ...]
    default: Choice = Choice.POPUP
    choices: tuple[Choice, ...] = (Choice.POPUP, Choice.BELL, Choice.OFF)


# In the order of the settings page.
GROUPS: dict[Group, GroupRule] = {
    Group.COMMENTS: GroupRule(kinds=(Kind.COMMENT, Kind.REPLY)),
    Group.FOLLOWERS: GroupRule(kinds=(Kind.FOLLOW, Kind.FOLLOW_REQUEST), default=Choice.BELL),
    Group.CLAN_REQUESTS: GroupRule(
        kinds=(
            Kind.CLAN_INVITED,
            Kind.CLAN_APPLICATION,
            Kind.CLAN_ACCEPTED,
            Kind.CLAN_REJECTED,
        )
    ),
    # Losing a role or the whole clan is too important to miss: these always reach the bell.
    Group.CLAN_CHANGES: GroupRule(
        kinds=(
            Kind.CLAN_ROLE_CHANGED,
            Kind.CLAN_KICKED,
            Kind.CLAN_LEADER_CHANGED,
            Kind.CLAN_DISBANDED,
        ),
        choices=(Choice.POPUP, Choice.BELL),
    ),
    Group.CLAN_WARS: GroupRule(kinds=(Kind.WAR_MATCHED, Kind.WAR_CANCELLED, Kind.WAR_RESULT)),
}

# Messages from SenkaiHub itself. They always reach the bell and never pop up, so there is nothing
# to choose and no row for them on the settings page.
BELL_ONLY: tuple[Kind, ...] = (Kind.REPORT_DECIDED, Kind.CONTENT_REMOVED, Kind.EXPORT_READY)

GROUP_OF_KIND: dict[str, Group] = {
    kind: group for group, rule in GROUPS.items() for kind in rule.kinds
}


# What happens to somebody's own place in their clan reaches them whoever did it, because nobody
# can turn these off. Somebody hidden from them isn't named in it.
ABOUT_OWN_CLAN = GROUPS[Group.CLAN_CHANGES].kinds


def is_about_own_clan(kind: str) -> bool:
    return kind in ABOUT_OWN_CLAN


def effective_choice(group: Group, saved: str | None) -> str:
    """What somebody gets who saved this, or nothing (None), for the group."""
    rule = GROUPS[group]
    return saved if saved in rule.choices else rule.default
