"""Tests for post image uploads: presigned PUT, scanners, and Celery processing."""

import pytest
from django.conf import settings

from apps.media.models import MediaUpload
from apps.users.tests.factories import UserFactory


@pytest.mark.django_db
def test_post_uploads_have_their_own_kind_and_limits():
    upload = MediaUpload.objects.create(
        owner=UserFactory(), kind=MediaUpload.Kind.POST, content_type="image/png", source_key="x"
    )
    upload.full_clean()
    assert (upload.thumb_key, upload.blur_data_url, upload.error_message) == ("", "", "")
    assert settings.MEDIA_POST_MAX_BYTES == 10 * 1024 * 1024
    assert settings.POST_UPLOADS_PER_HOUR == 30
