from django.apps import AppConfig


class ModerationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.moderation"

    def ready(self):
        from django.contrib.auth import get_user_model
        from django.db.models.signals import pre_delete

        from .kept_records import keep_record
        from .receivers import credit_reporters
        from .signals import integrity_signal_resolved

        integrity_signal_resolved.connect(
            credit_reporters, dispatch_uid="moderation.credit_reporters"
        )
        pre_delete.connect(
            keep_record, sender=get_user_model(), dispatch_uid="moderation.keep_record"
        )
