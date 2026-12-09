import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("senkaihub")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "flush-post-soul-shards": {
        "task": "apps.posts.tasks.flush_soul_shards_task",
        "schedule": 30.0,
    },
    "flush-comment-soul-shards": {
        "task": "apps.posts.tasks.flush_comment_soul_shards_task",
        "schedule": 30.0,
    },
    "flush-post-views": {
        "task": "apps.posts.tasks.flush_post_views_task",
        "schedule": 30.0,
    },
}
