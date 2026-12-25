from django.apps import AppConfig
from django.conf import settings


class MediaConfig(AppConfig):
    name = "apps.media"

    def ready(self):
        from apps.media import scanners
        from apps.media.scanners.ai_metadata import scan_ai_metadata
        from apps.media.scanners.nsfw import scan_nsfw
        from apps.media.scanners.phash import scan_phash

        if settings.MEDIA_NSFW_SCAN_ENABLED and scan_nsfw not in scanners.POST_UPLOAD_SCANNERS:
            scanners.POST_UPLOAD_SCANNERS.append(scan_nsfw)
        # After the NSFW check: a rejected image never becomes a post, so its tags don't matter.
        if scan_ai_metadata not in scanners.POST_UPLOAD_SCANNERS:
            scanners.POST_UPLOAD_SCANNERS.append(scan_ai_metadata)
        if scan_phash not in scanners.POST_UPLOAD_SCANNERS:
            scanners.POST_UPLOAD_SCANNERS.append(scan_phash)
