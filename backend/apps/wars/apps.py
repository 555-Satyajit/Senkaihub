from django.apps import AppConfig


class WarsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.wars"

    def ready(self):
        from django.db.models.signals import pre_delete

        from apps.posts.models import Post

        from .withdrawals import drop_entry_of_deleted_post

        # A signal, because posts are also deleted in the admin and along with their author.
        pre_delete.connect(
            drop_entry_of_deleted_post,
            sender=Post,
            dispatch_uid="wars.drop_entry_of_deleted_post",
        )
