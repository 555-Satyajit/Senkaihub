from django.apps import AppConfig


class RealtimeConfig(AppConfig):
    name = "apps.realtime"

    def ready(self):
        from django.contrib.auth.signals import user_logged_out
        from django.db.models.signals import post_save

        from apps.realtime.signals import close_on_deactivation, close_on_sign_out

        user_logged_out.connect(close_on_sign_out, dispatch_uid="realtime_sign_out")
        post_save.connect(
            close_on_deactivation, sender="users.User", dispatch_uid="realtime_deactivation"
        )
