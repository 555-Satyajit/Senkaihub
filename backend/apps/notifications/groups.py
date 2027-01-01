"""The groups people choose by on the settings page. Every kind belongs to exactly one."""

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
    Group.FOLLOWERS: GroupRule(kinds=(Kind.FOLLOW,), default=Choice.BELL),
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

GROUP_OF_KIND: dict[str, Group] = {
    kind: group for group, rule in GROUPS.items() for kind in rule.kinds
}


def effective_choice(group: Group, saved: str | None) -> str:
    """What somebody gets who saved this, or nothing (None), for the group."""
    rule = GROUPS[group]
    return saved if saved in rule.choices else rule.default
