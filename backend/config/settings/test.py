from .base import *  # noqa: F403
from .base import env

DEBUG = False
# SQLite by default. CI also runs the few Postgres-only tests with TEST_DATABASE_URL set.
DATABASES = {"default": env.db("TEST_DATABASE_URL", default="sqlite://:memory:")}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
# Never call OpenAI from tests, whatever the developer's .env says.
MEDIA_NSFW_SCAN_ENABLED = False
OPENAI_API_KEY = ""
SAUCENAO_API_KEY = ""
# Push is off in tests unless they ask for it, whatever the developer's .env says.
VAPID_PUBLIC_KEY = VAPID_PRIVATE_KEY = VAPID_SUBJECT = ""
SAUCENAO_MIN_INTERVAL_SECONDS = 0  # eager tasks run back to back
