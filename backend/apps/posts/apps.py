from django.apps import AppConfig


class PostsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.posts"

    def ready(self):
        from django.db.models.signals import pre_delete

        from .apex_services import keep_spoiler_of_deleted_post
        from .models import OriginalProof, Post
        from .proof_services import discard_files_of_deleted_proof

        pre_delete.connect(
            discard_files_of_deleted_proof,
            sender=OriginalProof,
            dispatch_uid="posts.discard_files_of_deleted_proof",
        )
        pre_delete.connect(
            keep_spoiler_of_deleted_post,
            sender=Post,
            dispatch_uid="posts.keep_spoiler_of_deleted_post",
        )
