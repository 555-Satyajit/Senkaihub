"""What each person chose to be told about, and what that means for a notification."""

from django.db import transaction

from apps.notifications.groups import BELL_ONLY, GROUP_OF_KIND, GROUPS, Choice, effective_choice
from apps.notifications.models import NotificationChoice, PopupSettings
from apps.notifications.popup_settings import (
    get_popup_settings,
    popup_changes,
    popup_settings_out,
)
from common.errors import RuleViolation


def get_settings(user) -> dict:
    """All settings of the user, with the defaults where they never chose."""
    saved = dict(NotificationChoice.objects.filter(user=user).values_list("group", "choice"))
    return {
        "groups": [
            {
                "group": group,
                "choice": effective_choice(group, saved.get(group)),
                "choices": list(rule.choices),
            }
            for group, rule in GROUPS.items()
        ],
        **popup_settings_out(get_popup_settings(user)),
    }


def update_settings(user, *, groups: dict[str, str] | None = None, **popups) -> None:
    """Save these and keep the others. All of them, or none if one isn't allowed.

    `popups` are the arguments of popup_changes.
    """
    groups = groups or {}
    for group, choice in groups.items():
        if choice not in GROUPS[group].choices:
            raise RuleViolation(
                "choice_not_allowed", "These can't be turned off.", field=f"groups.{group}"
            )
    changes = popup_changes(**popups)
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
        if changes:
            PopupSettings.objects.update_or_create(user=user, defaults=changes)


def wants_popup(user, kind: str) -> bool:
    return bool(wanting_popup({user.pk}, kind))


def wanting_popup(user_ids: set[int], kind: str) -> set[int]:
    """Those of them who want this kind to pop up. One query, however many they are."""
    choices = _choices(user_ids, kind)
    return {user_id for user_id in user_ids if choices[user_id] == Choice.POPUP}


def without_turned_off(user_ids: set[int], kind: str) -> set[int]:
    """Those of them who want this kind in their bell. One query, however many they are."""
    choices = _choices(user_ids, kind)
    return {user_id for user_id in user_ids if choices[user_id] != Choice.OFF}


def _choices(user_ids: set[int], kind: str) -> dict[int, str]:
    """What each of them gets for this kind, with the default where they never chose."""
    if kind in BELL_ONLY:
        return dict.fromkeys(user_ids, Choice.BELL)
    group = GROUP_OF_KIND[kind]
    rows = NotificationChoice.objects.filter(user_id__in=user_ids, group=group)
    saved = dict(rows.values_list("user_id", "choice"))
    return {user_id: effective_choice(group, saved.get(user_id)) for user_id in user_ids}
