from django.apps import AppConfig
from django.conf import settings


class MediaConfig(AppConfig):
    name = "apps.media"

    def ready(self):
        from apps.media import scanners
        from apps.media.scanners.nsfw import scan_nsfw

        if settings.MEDIA_NSFW_SCAN_ENABLED and scan_nsfw not in scanners.POST_UPLOAD_SCANNERS:
            scanners.POST_UPLOAD_SCANNERS.append(scan_nsfw)
