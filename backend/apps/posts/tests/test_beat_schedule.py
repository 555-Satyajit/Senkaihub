from django.conf import settings

from config.celery import app


def test_celery_beat_schedule_matches_settings():
    expected_keys = {
        "purge-discarded-banners",
        "flush-soul-shards",
        "flush-comment-soul-shards",
        "flush-post-views",
    }
    assert set(settings.CELERY_BEAT_SCHEDULE.keys()) == expected_keys
    assert set(app.conf.beat_schedule.keys()) == set(settings.CELERY_BEAT_SCHEDULE.keys())
    assert "purge-discarded-banners" in app.conf.beat_schedule
