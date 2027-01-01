from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notifications"

    def ready(self):
        from django.contrib.auth.signals import user_logged_out

        from apps.notifications.signals import remove_devices_on_sign_out

        user_logged_out.connect(remove_devices_on_sign_out, dispatch_uid="push_sign_out")
