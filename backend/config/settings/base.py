"""Settings shared by every environment. Values that differ per deploy come from env vars."""

import hashlib
from pathlib import Path

import environ
from celery.schedules import crontab
from corsheaders.defaults import default_headers
from kombu import Queue

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
# Key for hashing client IPs (view dedup, shard logs). Changing it resets IP-based dedup.
IP_HASH_SECRET = (
    env("IP_HASH_SECRET", default="")
    or hashlib.sha256(f"ip-hash:{SECRET_KEY}".encode()).hexdigest()
)
# Key for which drawing of a clan war's duel a voter sees on the left.
WAR_BALLOT_SECRET = (
    env("WAR_BALLOT_SECRET", default="")
    or hashlib.sha256(f"war-ballot:{SECRET_KEY}".encode()).hexdigest()
)
# Key for recognising a Google account that was erased while banned (moderation.kept_records).
# Changing it makes those records useless.
ACCOUNT_HASH_SECRET = (
    env("ACCOUNT_HASH_SECRET", default="")
    or hashlib.sha256(f"account-hash:{SECRET_KEY}".encode()).hexdigest()
)
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "unfold",
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "corsheaders",
    "django_celery_beat",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.headless",
    # Local
    "apps.flags",
    "apps.users",
    "apps.media",
    "apps.posts",
    "apps.moderation",
    "apps.tracker",
    "apps.clans",
    "apps.notifications",
    "apps.realtime",
    "apps.chat",
    "apps.wars",
    "apps.exports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    # Below CORS so the rewritten error response still gets CORS headers.
    "common.middleware.ApiErrorEnvelopeMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {"default": env.db("DATABASE_URL")}
# Persistent connections are not reused reliably under ASGI and pile up idle; use a pool instead.
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DATABASE_CONN_MAX_AGE", default=0)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Valkey speaks the Redis protocol, so Django's RedisCache and Celery's redis transport work as-is.
# Cache keys always carry a TTL: Valkey runs volatile-lru, so keys without one are never evicted.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("VALKEY_CACHE_URL"),
        "KEY_PREFIX": "senkaihub",
        "TIMEOUT": 300,
    }
}

AUTH_USER_MODEL = "users.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Auth lives in an httpOnly session cookie. The CSRF cookie stays readable so the
# frontend can echo it back in the X-CSRFToken header.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True

# django-allauth runs headless: the Next.js app renders every auth screen and talks to
# /_allauth/browser/v1/. Google is the only sign-in method for now, so local signup is closed
# (see apps.users.adapters); /accounts/ only serves the OAuth callback.
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:3000")
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
HEADLESS_ONLY = True
HEADLESS_CLIENTS = ("browser",)
HEADLESS_FRONTEND_URLS = {
    "socialaccount_login_error": f"{FRONTEND_URL}/login?error=social",
}
ACCOUNT_ADAPTER = "apps.users.adapters.AccountAdapter"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]
ACCOUNT_EMAIL_VERIFICATION = "none"
SOCIALACCOUNT_ADAPTER = "apps.users.adapters.SocialAccountAdapter"
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SOCIALACCOUNT_STORE_TOKENS = False
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APPS": [
            {
                "client_id": env("GOOGLE_OAUTH_CLIENT_ID", default=""),
                "secret": env("GOOGLE_OAUTH_CLIENT_SECRET", default=""),
            }
        ],
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": {"access_type": "online", "prompt": "select_account"},
        "EMAIL_AUTHENTICATION": True,
    }
}

# How long somebody who deleted their account can still sign in to keep it.
ACCOUNT_DELETION_DAYS = 30
# How long a copy of somebody's data can be downloaded.
DATA_EXPORT_DAYS = 7

# Who may join, by the date of birth they give (apps.users.age).
MINIMUM_AGE = 16

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

NINJA_PAGINATION_CLASS = "ninja.pagination.PageNumberPagination"
NINJA_PAGINATION_PER_PAGE = 20
NINJA_MAX_PER_PAGE_SIZE = 100
# Reverse proxies in front of Django. Client IPs (throttling, anonymous view dedup) are read
# from X-Forwarded-For only this many hops deep; 0 means use REMOTE_ADDR and ignore the header.
NINJA_NUM_PROXIES = env.int("TRUSTED_PROXY_COUNT", default=0)

CELERY_BROKER_URL = env("VALKEY_BROKER_URL")
# Unacked tasks are redelivered after this many seconds; raise it before adding longer tasks.
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 3600}
CELERY_RESULT_BACKEND = None
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
# Pushes wait on other companies' servers, so they have a queue of their own. A worker started
# without -Q takes both; give "push" its own, so that a slow push service can't hold up the rest.
# Without a routing key each, both queues would get every task, and each would run twice.
CELERY_TASK_QUEUES = [Queue("celery", routing_key="celery"), Queue("push", routing_key="push")]
CELERY_TASK_ROUTES = {"apps.notifications.tasks.send_push_task": {"queue": "push"}}
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
# The database scheduler copies these entries into its tables when beat starts.
CELERY_BEAT_SCHEDULE = {
    "purge-discarded-banners": {
        "task": "apps.media.tasks.purge_discarded_banners_task",
        "schedule": 3600,  # seconds; retries failed R2 deletes, drops unused and abandoned uploads
    },
    # Copy detection for posts whose own check was lost.
    "check-missed-duplicates": {
        "task": "apps.media.tasks.check_missed_duplicates_task",
        "schedule": crontab(minute=40),
    },
    # Valkey write-behind flushes (apps.posts.tasks). Each run drains up to 1000 dirty ids.
    "flush-soul-shards": {
        "task": "apps.posts.tasks.flush_soul_shards_task",
        "schedule": 10,
    },
    "flush-comment-soul-shards": {
        "task": "apps.posts.tasks.flush_comment_soul_shards_task",
        "schedule": 10,
    },
    "flush-post-views": {
        "task": "apps.posts.tasks.flush_post_views_task",
        "schedule": 30,
    },
    # Integrity: refresh every user's trust level (apps.users.trust) nightly.
    "recompute-trust-levels": {
        "task": "apps.users.tasks.recompute_trust_levels_task",
        "schedule": crontab(minute=0, hour=3),
    },
    # Accounts deleted more than ACCOUNT_DELETION_DAYS ago. One that fails is tried again next day.
    "erase-deleted-accounts": {
        "task": "apps.users.tasks.erase_deleted_accounts_task",
        "schedule": crontab(minute=30, hour=2),
    },
    # What was kept of erased accounts that were banned, once the ban is over.
    "moderation-purge-kept-records": {
        "task": "apps.moderation.tasks.purge_kept_records_task",
        "schedule": crontab(minute=15, hour=2),
    },
    # Copies of people's data: retries failed R2 deletes, drops expired ones and those of erased
    # accounts.
    "purge-data-exports": {
        "task": "apps.exports.tasks.purge_exports_task",
        "schedule": crontab(minute=20),
    },
    # Clan applications nobody answered within CLAN_APPLICATION_TTL_DAYS.
    "clans-expire-applications": {
        "task": "apps.clans.tasks.expire_applications_task",
        "schedule": crontab(minute=30, hour=3),
    },
    # A new leader for clans whose leader is inactive, deactivated or deleted.
    "clans-replace-inactive-leaders": {
        "task": "apps.clans.tasks.replace_inactive_leaders_task",
        "schedule": crontab(minute=0, hour=4),
    },
    # Notifications older than NOTIFICATION_RETENTION_DAYS.
    "notifications-purge": {
        "task": "apps.notifications.tasks.purge_old_notifications_task",
        "schedule": crontab(minute=45, hour=3),
    },
    # Chronicles catalogue: daily incremental Kitsu sync (100 per format, WebP posters in R2).
    "tracker-sync-kitsu-catalogue": {
        "task": "apps.tracker.tasks.sync_kitsu_catalogue_task",
        "schedule": crontab(minute=15, hour=4),
    },
    # The text of chat messages deleted more than CHAT_DELETED_TEXT_DAYS ago.
    "chat-erase-deleted": {
        "task": "apps.chat.tasks.erase_deleted_messages_task",
        "schedule": crontab(minute=15, hour=4),
    },
    # Clan wars: every step that is due, in order. Safe to run at any time and more than once.
    "wars-advance": {
        "task": "apps.wars.tasks.advance_wars_task",
        "schedule": env.int("WAR_TASK_SECONDS", default=300),
    },
    # The Apex: Hall of Fame periodic snapshots (UTC).
    "apex-hof-weekly": {
        "task": "apps.posts.tasks.compute_hall_of_fame_task",
        "args": ("weekly",),
        "schedule": crontab(minute=15, hour=0, day_of_week="mon"),
    },
    "apex-hof-monthly": {
        "task": "apps.posts.tasks.compute_hall_of_fame_task",
        "args": ("monthly",),
        "schedule": crontab(minute=20, hour=0, day_of_month="1"),
    },
    "apex-hof-yearly": {
        "task": "apps.posts.tasks.compute_hall_of_fame_task",
        "args": ("yearly",),
        "schedule": crontab(minute=30, hour=0, day_of_month="1", month_of_year="1"),
    },
    # Publishes reviewed winners. At :35, so it runs right after the 24h window of the jobs above.
    "apex-hof-publish": {
        "task": "apps.posts.tasks.publish_provisional_hof_task",
        "schedule": crontab(minute=35),
    },
    # Integrity checks of finalists that replaced a revoked entry since the last run.
    "apex-hof-finalist-checks": {
        "task": "apps.moderation.tasks.check_hof_finalists_task",
        "schedule": crontab(minute=50),
    },
    # The Apex: Art Gallery sorted-set rebuilds (Valkey cache).
    "apex-gallery-trending": {
        "task": "apps.posts.tasks.refresh_apex_gallery_scores_task",
        "args": ("trending",),
        "schedule": 300,
    },
    "apex-gallery-top": {
        "task": "apps.posts.tasks.refresh_apex_gallery_scores_task",
        "args": ("top",),
        "schedule": 1800,
    },
    "apex-spotlight": {
        "task": "apps.posts.tasks.pick_apex_spotlight_task",
        "schedule": crontab(minute=5, hour=0, day_of_week="mon"),
    },
}

CORS_ALLOW_HEADERS = [*default_headers, "idempotency-key"]

# Cloudflare R2 (S3-compatible). Empty values keep tests and CI offline; only apps.media.storage
# talks to R2. R2_PUBLIC_BASE_URL is the bucket's public address (r2.dev or a custom domain).
R2_ACCOUNT_ID = env("R2_ACCOUNT_ID", default="")
R2_ACCESS_KEY_ID = env("R2_ACCESS_KEY_ID", default="")
R2_SECRET_ACCESS_KEY = env("R2_SECRET_ACCESS_KEY", default="")
R2_BUCKET_NAME = env("R2_BUCKET_NAME", default="")
R2_PUBLIC_BASE_URL = env("R2_PUBLIC_BASE_URL", default="").rstrip("/")
# Proof files (Verified OC) go here: a second bucket without a public address. Empty turns proofs
# off; they never fall back to the public bucket.
R2_PRIVATE_BUCKET = env("R2_PRIVATE_BUCKET", default="")

MEDIA_BANNER_MAX_BYTES = 10 * 1024 * 1024
MEDIA_POST_MAX_BYTES = 10 * 1024 * 1024
POST_UPLOADS_PER_HOUR = 30
MEDIA_PROOF_MAX_BYTES = 10 * 1024 * 1024
PROOF_UPLOADS_PER_HOUR = 12
# NSFW check on post uploads (apps.media.scanners.nsfw). It fails closed: when it is on and
# OPENAI_API_KEY is missing or wrong, every post upload is refused. Off here, on in production.
OPENAI_API_KEY = env("OPENAI_API_KEY", default="")
MEDIA_NSFW_SCAN_ENABLED = env.bool("MEDIA_NSFW_SCAN_ENABLED", default=False)
# For images OpenAI only scores "sexual"; "sexual/minors" is text-only and always 0.
MEDIA_NSFW_REJECT_CATEGORIES = ["sexual", "sexual/minors"]

# The Apex (Art Gallery + Hall of Fame)
APEX_MIN_ACCOUNT_AGE_DAYS = env.int("APEX_MIN_ACCOUNT_AGE_DAYS", default=7)
APEX_MIN_SHARDS_EARNED = env.int("APEX_MIN_SHARDS_EARNED", default=10)
APEX_HOF_MIN_UNIQUE_SHARDERS = env.int("APEX_HOF_MIN_UNIQUE_SHARDERS", default=5)
# Shards from accounts below this trust level are normal likes but never count for The Apex.
APEX_MIN_SHARDER_TRUST_LEVEL = env.int("APEX_MIN_SHARDER_TRUST_LEVEL", default=1)
APEX_HOF_TOP_N = 10
# How long new Hall of Fame entries stay provisional, so admins can review them first.
APEX_HOF_REVIEW_HOURS = env.int("APEX_HOF_REVIEW_HOURS", default=24)
APEX_TRENDING_WINDOW_DAYS = env.int("APEX_TRENDING_WINDOW_DAYS", default=14)
APEX_GALLERY_PAGE_CACHE_TTL = 60
APEX_BOOST_SLOT_INDEX = 3  # 0-based: the 4th card on the first feed page
APEX_BOOST_POOL_SIZE = 20

# Integrity trust levels (apps.users.trust). TL0 new or inactive, TL1 established after
# TL1_MIN_DAYS since onboarding with any activity, TL2 trusted after TL2_MIN_DAYS with
# TL2_MIN_ACTIVITY posts + comments and few rejected reports, TL3 verified artists.
TRUST_TL1_MIN_DAYS = env.int("TRUST_TL1_MIN_DAYS", default=7)
TRUST_TL2_MIN_DAYS = env.int("TRUST_TL2_MIN_DAYS", default=30)
TRUST_TL2_MIN_ACTIVITY = env.int("TRUST_TL2_MIN_ACTIVITY", default=10)
TRUST_TL2_MAX_REJECTED_REPORTS = env.int("TRUST_TL2_MAX_REJECTED_REPORTS", default=3)

# Reports (apps.moderation.report_services). A post leaves The Apex until an admin decides once
# its open reporters' weights, by trust level, add up to the hold weight.
TRUST_REPORT_WEIGHTS = {0: 0, 1: 0.5, 2: 1, 3: 1}
INTEGRITY_REPORT_HOLD_WEIGHT = env.float("INTEGRITY_REPORT_HOLD_WEIGHT", default=2.0)
REPORTS_PER_DAY = 20
CLAN_REPORTS_PER_DAY = 10

# Copies of an image (apps.media.duplicates): how many of the 64 hash bits may differ.
INTEGRITY_PHASH_MAX_DISTANCE = env.int("INTEGRITY_PHASH_MAX_DISTANCE", default=8)

# Shard anomalies on Hall of Fame finalists (apps.moderation.shard_anomalies).
ANOMALY_SPIKE_MIN_SHARDS = env.int("ANOMALY_SPIKE_MIN_SHARDS", default=10)
ANOMALY_SPIKE_SHARE = env.float("ANOMALY_SPIKE_SHARE", default=0.5)
ANOMALY_IP_CLUSTER_MIN = env.int("ANOMALY_IP_CLUSTER_MIN", default=3)
ANOMALY_YOUNG_SHARE = env.float("ANOMALY_YOUNG_SHARE", default=0.5)
ANOMALY_YOUNG_ACCOUNT_DAYS = env.int("ANOMALY_YOUNG_ACCOUNT_DAYS", default=30)
ANOMALY_RING_MIN = env.int("ANOMALY_RING_MIN", default=3)
ANOMALY_RING_SHARE = env.float("ANOMALY_RING_SHARE", default=0.5)
ANOMALY_RING_MIN_GIVEN = env.int("ANOMALY_RING_MIN_GIVEN", default=3)
ANOMALY_RING_DAYS = env.int("ANOMALY_RING_DAYS", default=30)

# SauceNAO lookup of Hall of Fame finalists (apps.moderation.saucenao). An empty key turns it off.
SAUCENAO_API_KEY = env("SAUCENAO_API_KEY", default="")
SAUCENAO_MIN_SIMILARITY = env.float("SAUCENAO_MIN_SIMILARITY", default=85)
SAUCENAO_DAILY_LIMIT = env.int("SAUCENAO_DAILY_LIMIT", default=90)
SAUCENAO_MIN_INTERVAL_SECONDS = env.int("SAUCENAO_MIN_INTERVAL_SECONDS", default=8)

# Strikes (apps.moderation.strike_services). Theft and undisclosed AI also ban from The Apex.
STRIKE_DURATION_DAYS = env.int("STRIKE_DURATION_DAYS", default=90)
STRIKE_REVIEW_THRESHOLD = env.int("STRIKE_REVIEW_THRESHOLD", default=3)
APEX_BAN_DAYS = env.int("APEX_BAN_DAYS", default=30)
# How long an erased account that was locked stays locked out (apps.moderation.kept_records).
LOCKED_RECORD_DAYS = 2 * 365

# Clans (apps.clans)
CLAN_MAX_MEMBERS = env.int("CLAN_MAX_MEMBERS", default=50)
CLAN_MAX_CO_LEADERS = env.int("CLAN_MAX_CO_LEADERS", default=3)
CLAN_MAX_OFFICERS = env.int("CLAN_MAX_OFFICERS", default=8)
CLAN_MIN_CREATE_TRUST_LEVEL = env.int("CLAN_MIN_CREATE_TRUST_LEVEL", default=1)
CLAN_CREATE_COOLDOWN_DAYS = env.int("CLAN_CREATE_COOLDOWN_DAYS", default=7)
# How long a disbanded clan's name, slug and tag stay reserved.
CLAN_NAME_RESERVE_DAYS = env.int("CLAN_NAME_RESERVE_DAYS", default=90)
CLAN_MAX_PENDING_APPLICATIONS = env.int("CLAN_MAX_PENDING_APPLICATIONS", default=3)
CLAN_APPLICATION_TTL_DAYS = env.int("CLAN_APPLICATION_TTL_DAYS", default=14)
CLAN_REAPPLY_COOLDOWN_HOURS = env.int("CLAN_REAPPLY_COOLDOWN_HOURS", default=24)
CLAN_LEADER_INACTIVE_DAYS = env.int("CLAN_LEADER_INACTIVE_DAYS", default=30)
CLAN_MAX_OPEN_INVITES = env.int("CLAN_MAX_OPEN_INVITES", default=20)
CLAN_DIRECT_INVITE_DAYS = env.int("CLAN_DIRECT_INVITE_DAYS", default=7)
CLAN_REINVITE_COOLDOWN_DAYS = env.int("CLAN_REINVITE_COOLDOWN_DAYS", default=7)

# Event stream (apps.realtime). One Valkey subscription per process, outside Django's cache.
REALTIME_VALKEY_URL = env("VALKEY_CACHE_URL")
REALTIME_KEEPALIVE_SECONDS = 20
# A stream closes after this long, give or take the jitter, and the browser opens a new one.
REALTIME_STREAM_SECONDS = 30 * 60
REALTIME_STREAM_JITTER_SECONDS = 5 * 60
REALTIME_MAX_STREAMS_PER_USER = 3
# Events that may wait for one browser. One that falls further behind is disconnected.
REALTIME_QUEUE_SIZE = 100

# Clan chat (apps.chat)
CHAT_MAX_EXTRA_ROOMS = env.int("CHAT_MAX_EXTRA_ROOMS", default=5)  # besides the main room
CHAT_RATE_MESSAGES = 10
CHAT_RATE_WINDOW_SECONDS = 10
CHAT_REPORTS_PER_DAY = 20
CHAT_DELETED_TEXT_DAYS = 30

# Clan wars (apps.wars). The four phases add up to one war, by default exactly a week from Monday
# 00:00 UTC (apps.wars.calendar). Make them shorter to run a whole war in minutes.
WAR_REGISTRATION_MINUTES = env.int("WAR_REGISTRATION_MINUTES", default=24 * 60)
WAR_SUBMISSION_MINUTES = env.int("WAR_SUBMISSION_MINUTES", default=3 * 24 * 60)
WAR_VOTING_MINUTES = env.int("WAR_VOTING_MINUTES", default=2 * 24 * 60)
WAR_REVIEW_MINUTES = env.int("WAR_REVIEW_MINUTES", default=24 * 60)
WAR_SEASON_WARS = env.int("WAR_SEASON_WARS", default=8)
WAR_MIN_MEMBERS = env.int("WAR_MIN_MEMBERS", default=5)
WAR_MIN_VOTER_TRUST_LEVEL = env.int("WAR_MIN_VOTER_TRUST_LEVEL", default=1)
WAR_MIN_DUEL_VOTES = env.int("WAR_MIN_DUEL_VOTES", default=10)  # with fewer it is a draw
# Victory points per match.
WAR_VP_WIN, WAR_VP_DRAW, WAR_VP_LOSS, WAR_VP_BYE = 3, 1, 0, 1

# How long notifications are kept, read or not.
NOTIFICATION_RETENTION_DAYS = 90

# Browser push (apps.notifications). Any of the three empty turns it off, whatever the flag says.
# Changing the keys means that everybody has to turn push on again.
VAPID_PUBLIC_KEY = env("VAPID_PUBLIC_KEY", default="")
VAPID_PRIVATE_KEY = env("VAPID_PRIVATE_KEY", default="")
VAPID_SUBJECT = env("VAPID_SUBJECT", default="")  # mailto: or https: contact for push services
PUSH_MAX_DEVICES_PER_USER = 10

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
    # They log full request URLs: SauceNAO takes its API key in the query string, and a push
    # device's address is a secret.
    "loggers": {
        "httpx": {"level": "WARNING"},
        "httpcore": {"level": "WARNING"},
        "urllib3": {"level": "WARNING"},
    },
}

UNFOLD = {
    "SITE_TITLE": "SenkaiHub Admin",
    "SITE_HEADER": "SenkaiHub Admin Portal",
    "SITE_SUBHEADER": "Control Center & Management",
    "SITE_SYMBOL": "shield",
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": "Monitoring",
                "separator": True,
                "items": [
                    {
                        "title": "Live Monitoring",
                        "icon": "monitoring",
                        "link": "/admin/posts/post/monitoring/",
                    },
                ],
            },
            {
                "title": "Posts",
                "separator": True,
                "items": [
                    {"title": "Posts", "icon": "article", "link": "/admin/posts/post/"},
                    {"title": "Post comments", "icon": "chat", "link": "/admin/posts/postcomment/"},
                    {
                        "title": "Post Categories",
                        "icon": "category",
                        "link": "/admin/posts/postcategory/",
                    },
                    {
                        "title": "Soul shards",
                        "icon": "local_fire_department",
                        "link": "/admin/posts/soulshard/",
                    },
                    {
                        "title": "Comment soul shards",
                        "icon": "thumb_up",
                        "link": "/admin/posts/commentsoulshard/",
                    },
                ],
            },
            {
                "title": "Moderation",
                "separator": True,
                "items": [
                    {
                        "title": "Integrity queue",
                        "icon": "checklist",
                        "link": "/admin/moderation/queue/",
                    },
                    {
                        "title": "Integrity signals",
                        "icon": "gpp_maybe",
                        "link": "/admin/moderation/integritysignal/",
                    },
                    {
                        "title": "Reports",
                        "icon": "outlined_flag",
                        "link": "/admin/moderation/report/",
                    },
                    {
                        "title": "Strikes",
                        "icon": "gavel",
                        "link": "/admin/moderation/strike/",
                    },
                ],
            },
            {
                "title": "Clans",
                "separator": True,
                "items": [
                    {"title": "Clans", "icon": "groups", "link": "/admin/clans/clan/"},
                    {"title": "Members", "icon": "badge", "link": "/admin/clans/clanmembership/"},
                    {
                        "title": "Applications",
                        "icon": "inbox",
                        "link": "/admin/clans/clanapplication/",
                    },
                    {"title": "Bans", "icon": "block", "link": "/admin/clans/clanban/"},
                    {"title": "Activity", "icon": "history", "link": "/admin/clans/clanevent/"},
                    {"title": "Vaults", "icon": "lock", "link": "/admin/clans/clanvault/"},
                ],
            },
            {
                "title": "Clan Wars",
                "separator": True,
                "items": [
                    {"title": "Wars", "icon": "swords", "link": "/admin/wars/war/"},
                    {"title": "Themes", "icon": "palette", "link": "/admin/wars/wartheme/"},
                    {"title": "Duels", "icon": "compare", "link": "/admin/wars/warduel/"},
                    {"title": "Votes", "icon": "how_to_vote", "link": "/admin/wars/warvote/"},
                ],
            },
            {
                "title": "Tracker",
                "separator": True,
                "items": [
                    {"title": "Series", "icon": "movie", "link": "/admin/tracker/series/"},
                ],
            },
            {
                "title": "Users & Media",
                "separator": True,
                "items": [
                    {"title": "Users", "icon": "person", "link": "/admin/users/user/"},
                    {
                        "title": "Artist links",
                        "icon": "verified",
                        "link": "/admin/users/artistlink/?status__exact=pending",
                    },
                    {
                        "title": "Media uploads",
                        "icon": "image",
                        "link": "/admin/media/mediaupload/",
                    },
                ],
            },
            {
                "title": "Feature Flags",
                "separator": True,
                "items": [
                    {
                        "title": "Feature flags",
                        "icon": "flag",
                        "link": "/admin/flags/featureflag/",
                    },
                ],
            },
            {
                "title": "Periodic Tasks",
                "separator": True,
                "items": [
                    {
                        "title": "Periodic tasks",
                        "icon": "schedule",
                        "link": "/admin/django_celery_beat/periodictask/",
                    },
                    {
                        "title": "Intervals",
                        "icon": "timer",
                        "link": "/admin/django_celery_beat/intervalschedule/",
                    },
                    {
                        "title": "Crontabs",
                        "icon": "event_repeat",
                        "link": "/admin/django_celery_beat/crontabschedule/",
                    },
                ],
            },
        ],
    },
    "COLORS": {
        "primary": {
            "50": "255 241 242",
            "100": "255 228 230",
            "200": "254 205 211",
            "300": "253 164 175",
            "400": "251 113 133",
            "500": "244 63 94",
            "600": "225 29 72",
            "700": "190 18 60",
            "800": "159 18 57",
            "900": "136 19 55",
            "950": "76 5 25",
        },
    },
}
