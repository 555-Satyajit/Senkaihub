from django.core.management.base import BaseCommand

from apps.flags.models import FeatureFlag
from apps.flags.services import invalidate_flags_cache

INITIAL_FLAGS: list[tuple[str, str, str | None, str]] = [
    ("auth", "Authentication", None, "Login, registration, and onboarding"),
    ("feed", "Feed", None, "Main feed and discovery"),
    ("posts", "Posts", None, "Posts system"),
    ("posts.create", "Create Post", "posts", "Creating new posts"),
    ("posts.comments", "Post Comments", "posts", "Commenting on posts"),
    ("profile", "Profile", None, "User profiles and edit profile"),
    ("media", "Media", None, "Media uploads and attachments"),
    ("notifications", "Notifications", None, "Notifications center"),
    ("chat", "Chat", None, "Global and direct chat"),
    ("clans", "Clans", None, "Clans hub and directory"),
    ("clans.create", "Create Clan", "clans", "Creating a new clan"),
    ("clans.chat", "Clan Chat", "clans", "Clan live chat and chat rooms"),
    ("clans.wars", "Clan Wars", "clans", "Clan wars front view and battles"),
    ("clans.vaults", "Clan Vaults", "clans", "Clan vaults"),
    ("clans.leader_suite", "Clan Leader Suite", "clans", "Clan leader command suite"),
    ("tracker", "Tracker / Apex", None, "Tracker and Apex features"),
    ("hall_of_fame", "Hall of Fame", None, "Hall of Fame"),
]


class Command(BaseCommand):
    """Seed initial SenkaiHub feature flags idempotently."""

    help = "Seed initial feature flags and sub-features."

    def handle(self, *args: object, **options: object) -> None:
        created_count = 0
        for key, name, parent_key, description in INITIAL_FLAGS:
            parent = FeatureFlag.objects.get(key=parent_key) if parent_key else None
            _, created = FeatureFlag.objects.get_or_create(
                key=key,
                defaults={
                    "name": name,
                    "parent": parent,
                    "description": description,
                    "is_enabled": True,
                },
            )
            if created:
                created_count += 1
        invalidate_flags_cache()
        self.stdout.write(self.style.SUCCESS(f"Seeded flags ({created_count} created)."))
