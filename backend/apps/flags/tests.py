from importlib import import_module
from io import StringIO
from unittest import mock

from django.apps import apps
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase

from apps.flags.decorators import require_feature
from apps.flags.models import FeatureFlag
from apps.flags.services import FLAGS_CACHE_KEY, get_all_flags, is_feature_enabled
from common.errors import RuleViolation


class FeatureFlagTests(TestCase):
    """Tests for hierarchical feature flags, caching, and decorator enforcement."""

    def setUp(self) -> None:
        cache.delete(FLAGS_CACHE_KEY)

    def test_parent_disabled_disables_children(self) -> None:
        clans = FeatureFlag.objects.create(key="clans", name="Clans", is_enabled=False)
        FeatureFlag.objects.create(
            key="clans.wars",
            name="Clan Wars",
            parent=clans,
            is_enabled=True,
        )

        flags = get_all_flags()
        self.assertFalse(flags["clans"])
        self.assertFalse(flags["clans.wars"])

    def test_read_from_the_database_while_the_cache_is_down(self) -> None:
        FeatureFlag.objects.create(key="clans.chat", name="Clan Chat", is_enabled=False)
        down = mock.Mock(get=mock.Mock(side_effect=OSError), set=mock.Mock(side_effect=OSError))
        with mock.patch("apps.flags.services.cache", down):
            self.assertFalse(is_feature_enabled("clans.chat"))

    def test_cache_invalidation_on_save(self) -> None:
        flag = FeatureFlag.objects.create(key="feed", name="Feed", is_enabled=True)
        self.assertTrue(is_feature_enabled("feed"))

        flag.is_enabled = False
        flag.save()
        self.assertFalse(is_feature_enabled("feed"))

    def test_require_feature_decorator_blocks_disabled(self) -> None:
        FeatureFlag.objects.create(key="chat", name="Chat", is_enabled=False)

        @require_feature("chat")
        def sample_endpoint() -> str:
            return "ok"

        with self.assertRaises(RuleViolation) as ctx:
            sample_endpoint()
        self.assertEqual(ctx.exception.code, "FEATURE_DISABLED")

    def test_list_flags_endpoint(self) -> None:
        FeatureFlag.objects.create(key="clans", name="Clans", is_enabled=True)
        response = self.client.get("/api/flags/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"flags": {"clans": True}})


class ClanFlagDefaultTests(TestCase):
    """Clan chat, wars and vaults stay off until they are built. A missing flag counts as on."""

    UNBUILT = ("clans.chat", "clans.wars", "clans.vaults")

    def setUp(self) -> None:
        cache.delete(FLAGS_CACHE_KEY)

    def test_fresh_seed_leaves_unbuilt_clan_features_off(self) -> None:
        call_command("seed_flags", stdout=StringIO())
        flags = get_all_flags()
        self.assertTrue(flags["clans"])
        self.assertTrue(flags["clans.create"])
        off = {key for key, on in flags.items() if not on}
        self.assertEqual(off, {*self.UNBUILT, "notifications.push", "account.deletion"})

    def test_seeding_again_keeps_what_an_admin_chose(self) -> None:
        call_command("seed_flags", stdout=StringIO())
        FeatureFlag.objects.filter(key="clans.chat").update(is_enabled=True)
        FeatureFlag.objects.filter(key="feed").update(is_enabled=False)
        call_command("seed_flags", stdout=StringIO())
        self.assertTrue(is_feature_enabled("clans.chat"))
        self.assertFalse(is_feature_enabled("feed"))

    def test_deleting_accounts_starts_off_without_seeding(self) -> None:
        migration = import_module("apps.flags.migrations.0003_account_deletion_starts_off")
        migration.create_switched_off(apps, None)
        cache.delete(FLAGS_CACHE_KEY)
        self.assertEqual(get_all_flags(), {"account.deletion": False})

    def test_migration_turns_off_flags_that_already_exist(self) -> None:
        # pytest runs with --no-migrations, so call the migration's function directly.
        for key in ("clans", "clans.create", "clans.chat", "clans.wars"):
            FeatureFlag.objects.create(key=key, name=key, is_enabled=True)
        migration = import_module("apps.flags.migrations.0002_clan_flags_start_off")
        migration.turn_off_unbuilt_clan_flags(apps, None)
        cache.delete(FLAGS_CACHE_KEY)
        self.assertEqual(
            get_all_flags(),
            {"clans": True, "clans.create": True, "clans.chat": False, "clans.wars": False},
        )
