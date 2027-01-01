from django.contrib import admin
from django.urls import include, path

from apps.moderation.queue_admin import integrity_queue_view
from apps.realtime.views import stream_view
from config.api import api

urlpatterns = [
    # Before the admin's own URLs, which would answer 404 for this path.
    path(
        "admin/moderation/queue/",
        admin.site.admin_view(integrity_queue_view),
        name="integrity_queue",
    ),
    path("admin/", admin.site.urls),
    # Before the API, whose URLs would answer 404 for this path.
    path("api/realtime/stream", stream_view, name="realtime_stream"),
    path("api/", api.urls),
    path("_allauth/", include("allauth.headless.urls")),
    path("accounts/", include("allauth.urls")),
]
