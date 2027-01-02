"""The single NinjaAPI instance. Every app's router is mounted here."""

from ninja import NinjaAPI

from apps.chat.api import router as chat_router
from apps.clans.api import router as clans_router
from apps.exports.api import router as exports_router
from apps.flags.api import router as flags_router
from apps.media.api import router as media_router
from apps.moderation.api import router as moderation_router
from apps.notifications.api import router as notifications_router
from apps.posts.api import router as posts_router
from apps.tracker.api import router as tracker_router
from apps.users.api import router as users_router
from apps.wars.api import router as wars_router
from common.errors import register_exception_handlers
from common.health import router as health_router

api = NinjaAPI(
    title="SenkaiHub API",
    version="0.1.0",
    urls_namespace="api",
)

register_exception_handlers(api)

api.add_router("/health", health_router)
api.add_router("/flags", flags_router)
api.add_router("/users", users_router)
api.add_router("/media", media_router)
api.add_router("/posts", posts_router)
api.add_router("/moderation", moderation_router)
api.add_router("/clans", clans_router)
api.add_router("/chat", chat_router)
api.add_router("/notifications", notifications_router)
api.add_router("/tracker", tracker_router)
api.add_router("/wars", wars_router)
api.add_router("/exports", exports_router)
