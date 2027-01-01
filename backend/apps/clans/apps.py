from django.apps import AppConfig


class ClansConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.clans"

    def ready(self):
        from django.contrib.auth import get_user_model
        from django.db.models.signals import pre_delete

        from .membership_services import remove_deleted_user

        pre_delete.connect(
            remove_deleted_user,
            sender=get_user_model(),
            dispatch_uid="clans.remove_deleted_user",
        )
