from django.apps import AppConfig


class FlagsConfig(AppConfig):
    """App configuration for feature flags."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.flags"

    def ready(self) -> None:
        from django.db.models.signals import post_delete, post_save

        from apps.flags.models import FeatureFlag
        from apps.flags.services import invalidate_flags_cache

        def _clear_cache(**kwargs: object) -> None:
            invalidate_flags_cache()

        post_save.connect(_clear_cache, sender=FeatureFlag, weak=False)
        post_delete.connect(_clear_cache, sender=FeatureFlag, weak=False)
