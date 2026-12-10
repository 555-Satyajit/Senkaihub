from django.core.cache import cache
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
