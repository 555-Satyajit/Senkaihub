from django.core.management.base import BaseCommand

from apps.flags.models import FeatureFlag
from apps.flags.services import invalidate_flags_cache

# (key, name, parent key, description, on when first created). Existing flags keep their value.
INITIAL_FLAGS: list[tuple[str, str, str | None, str, bool]] = [
    ("auth", "Authentication", None, "Login, registration, and onboarding", True),
    ("feed", "Feed", None, "Main feed and discovery", True),
    ("posts", "Posts", None, "Posts system", True),
    ("posts.create", "Create Post", "posts", "Creating new posts", True),
    ("posts.comments", "Post Comments", "posts", "Commenting on posts", True),
    ("profile", "Profile", None, "User profiles and edit profile", True),
    (
        "account.deletion",
        "Delete account",
        None,
        "Members can delete their account. Turn on only once a task erases it after the 30 days",
        False,
    ),
    ("media", "Media", None, "Media uploads and attachments", True),
    ("notifications", "Notifications", None, "Notifications center", True),
    (
        "notifications.push",
        "Push Notifications",
        "notifications",
        "Browser popups, also while the site is closed. Needs the VAPID keys on the server",
        False,
    ),
    ("chat", "Chat", None, "Global and direct chat", True),
    ("clans", "Clans", None, "Clans hub and directory", True),
    ("clans.create", "Create Clan", "clans", "Creating a new clan", True),
    ("clans.chat", "Clan Chat", "clans", "Clan live chat and chat rooms", False),
    ("clans.wars", "Clan Wars", "clans", "Clan wars front view and battles", False),
    ("clans.vaults", "Clan Vaults", "clans", "Clan vaults", False),
    ("clans.leader_suite", "Clan Leader Suite", "clans", "Clan leader command suite", True),
    ("tracker", "Tracker / Apex", None, "Tracker and Apex features", True),
    ("hall_of_fame", "Hall of Fame", None, "Hall of Fame", True),
]


class Command(BaseCommand):
    """Seed initial SenkaiHub feature flags idempotently."""

    help = "Seed initial feature flags and sub-features."

    def handle(self, *args: object, **options: object) -> None:
        created_count = 0
        for key, name, parent_key, description, enabled in INITIAL_FLAGS:
            parent = FeatureFlag.objects.get(key=parent_key) if parent_key else None
            _, created = FeatureFlag.objects.get_or_create(
                key=key,
                defaults={
                    "name": name,
                    "parent": parent,
                    "description": description,
                    "is_enabled": enabled,
                },
            )
            if created:
                created_count += 1
        invalidate_flags_cache()
        self.stdout.write(self.style.SUCCESS(f"Seeded flags ({created_count} created)."))
