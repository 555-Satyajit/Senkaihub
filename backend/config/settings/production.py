from .base import *  # noqa: F403
from .base import env

DEBUG = False

# Dokploy terminates TLS at its proxy and forwards the original scheme.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# The same proxy appends the client IP to X-Forwarded-For (see NINJA_NUM_PROXIES in base.py).
NINJA_NUM_PROXIES = env.int("TRUSTED_PROXY_COUNT", default=1)  # noqa: F405
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)  # noqa: F405
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=60 * 60 * 24 * 365)  # noqa: F405
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Frontend and API live on sibling subdomains, so cookies are shared on the parent domain.
SESSION_COOKIE_DOMAIN = env("DJANGO_COOKIE_DOMAIN", default=None)  # noqa: F405
CSRF_COOKIE_DOMAIN = SESSION_COOKIE_DOMAIN

# WhiteNoise serves collected static files (the admin's CSS/JS) from the app process.
# Production only: locally, runserver serves static files and staticfiles/ does not exist.
MIDDLEWARE = [
    MIDDLEWARE[0],  # noqa: F405  SecurityMiddleware must stay first
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],  # noqa: F405
]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Scans uploads made through /api/media/post-uploads; needs OPENAI_API_KEY. The site's own form
# still uses /api/media/post-image, which is not scanned, until #49 and #50.
MEDIA_NSFW_SCAN_ENABLED = env.bool("MEDIA_NSFW_SCAN_ENABLED", default=True)
