"""What each person chose to be told about, and what that means for a notification."""

from django.db import transaction

from apps.notifications.groups import GROUP_OF_KIND, GROUPS, Choice, effective_choice
from apps.notifications.models import NotificationChoice
from common.errors import RuleViolation


def get_settings(user) -> dict:
    """Every group with the user's choice, or the default where they never made one."""
    saved = dict(NotificationChoice.objects.filter(user=user).values_list("group", "choice"))
    return {
        "groups": [
            {
                "group": group,
                "choice": effective_choice(group, saved.get(group)),
                "choices": list(rule.choices),
            }
            for group, rule in GROUPS.items()
        ]
    }


def update_settings(user, *, groups: dict[str, str] | None = None) -> None:
    """Save these choices and keep the others. All of them, or none if one isn't allowed."""
    groups = groups or {}
    for group, choice in groups.items():
        if choice not in GROUPS[group].choices:
            raise RuleViolation(
                "choice_not_allowed", "These can't be turned off.", field=f"groups.{group}"
            )
    with transaction.atomic():
        NotificationChoice.objects.bulk_create(
            [
                NotificationChoice(user=user, group=group, choice=choice)
                for group, choice in groups.items()
            ],
            update_conflicts=True,
            unique_fields=["user", "group"],
            update_fields=["choice"],
        )


def without_turned_off(user_ids: set[int], kind: str) -> set[int]:
    """Those of them who want this kind in their bell. One query, however many they are."""
    group = GROUP_OF_KIND[kind]
    saved = NotificationChoice.objects.filter(user_id__in=user_ids, group=group)
    return user_ids - {
        user_id
        for user_id, choice in saved.values_list("user_id", "choice")
        if effective_choice(group, choice) == Choice.OFF
    }
