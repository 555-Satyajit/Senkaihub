from django.apps import AppConfig


class ModerationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.moderation"

    def ready(self):
        from .receivers import credit_reporters
        from .signals import integrity_signal_resolved

        integrity_signal_resolved.connect(
            credit_reporters, dispatch_uid="moderation.credit_reporters"
        )
