from django.apps import AppConfig


class PostsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.posts"

    def ready(self):
        from django.db.models.signals import pre_delete

        from .models import OriginalProof
        from .proof_services import discard_files_of_deleted_proof

        pre_delete.connect(
            discard_files_of_deleted_proof,
            sender=OriginalProof,
            dispatch_uid="posts.discard_files_of_deleted_proof",
        )
