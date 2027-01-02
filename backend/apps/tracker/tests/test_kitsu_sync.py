from datetime import date
from io import BytesIO
from unittest.mock import patch

import pytest
from PIL import Image

from apps.media.images import encode_series_art
from apps.tracker import kitsu
from apps.tracker.kitsu_sync import sync_kitsu_catalogue
from apps.tracker.models import (
    KitsuSyncState,
    Series,
    SeriesExternalId,
    SeriesKind,
    SeriesRelation,
    SeriesStatus,
)
from apps.tracker.tests.api_client import TrackerApi
from apps.tracker.tests.factories import SeriesFactory

pytestmark = pytest.mark.django_db


def _png_bytes(
    color: tuple[int, int, int] = (220, 40, 60), size: tuple[int, int] = (120, 180)
) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


def _sample_entry(**overrides) -> kitsu.KitsuEntry:
    base = {
        "kitsu_id": "42",
        "kind": SeriesKind.ANIME,
        "title": "Frieren",
        "title_native": "葬送のフリーレン",
        "subtype": "tv",
        "status": SeriesStatus.FINISHED,
        "synopsis": "An elf mage retraces her journey.",
        "genres": ("Adventure", "Fantasy"),
        "start_date": date(2023, 9, 29),
        "popularity_rank": 5,
        "total_units": 28,
        "youtube_trailer_id": "abc123XYZ",
        "poster_source_url": "https://media.kitsu.app/anime/poster_images/42/medium.jpg",
        "banner_source_url": "https://media.kitsu.app/anime/cover_images/42/large.jpg",
    }
    return kitsu.KitsuEntry(**(base | overrides))


def test_encode_series_art_produces_webp_blur_and_accent_hex():
    art = encode_series_art(_png_bytes((220, 40, 60), (600, 900)), max_width=480)
    assert art.width == 480
    assert art.height == 720
    assert art.webp[:4] == b"RIFF"
    assert art.blur_data_url.startswith("data:image/webp;base64,")
    assert art.accent_color.startswith("#") and len(art.accent_color) == 7


def test_sync_kitsu_catalogue_uploads_webp_and_advances_offset(settings):
    settings.R2_ACCOUNT_ID = "acc"
    settings.R2_ACCESS_KEY_ID = "key"
    settings.R2_SECRET_ACCESS_KEY = "sec"
    settings.R2_BUCKET_NAME = "bucket"
    settings.R2_PUBLIC_BASE_URL = "https://cdn.example.com"

    entries_by_kind = {
        SeriesKind.ANIME: [_sample_entry(kitsu_id="1", kind=SeriesKind.ANIME, title="Frieren")],
        SeriesKind.MANHWA: [
            _sample_entry(
                kitsu_id="99",
                kind=SeriesKind.MANHWA,
                title="Solo Leveling",
                subtype="manhwa",
                total_units=200,
                banner_source_url="",
            )
        ],
    }
    uploaded: dict[str, bytes] = {}

    def fake_fetch(_client, *, kind, offset, limit):
        return entries_by_kind.get(kind, []) if offset == 0 else []

    def fake_upload(key, data, **_kwargs):
        uploaded[key] = data

    with (
        patch("apps.tracker.kitsu.fetch_page", side_effect=fake_fetch),
        patch("apps.tracker.kitsu.download_image", return_value=_png_bytes()),
        patch("apps.tracker.kitsu.is_playable_youtube_trailer", return_value=True),
        patch("apps.media.storage.upload", side_effect=fake_upload),
    ):
        report = sync_kitsu_catalogue(
            per_kind=1,
            kinds=(SeriesKind.ANIME, SeriesKind.MANHWA),
            pace_seconds=0,
        )

    assert report.created == 2
    assert report.images_uploaded == 3  # Frieren poster + banner, Solo Leveling poster
    assert "chronicles/posters/anime-1.webp" in uploaded
    assert "chronicles/banners/anime-1.webp" in uploaded
    assert "chronicles/posters/manhwa-99.webp" in uploaded

    frieren = Series.objects.get(title="Frieren")
    assert frieren.total_units == 28
    assert frieren.total_confirmed is True
    assert frieren.poster_url == "https://cdn.example.com/chronicles/posters/anime-1.webp"
    assert frieren.banner_url == "https://cdn.example.com/chronicles/banners/anime-1.webp"
    assert frieren.blur_data_url.startswith("data:image/webp;base64,")
    assert frieren.accent_color.startswith("#")
    assert frieren.genres == ["Adventure", "Fantasy"]
    assert frieren.youtube_trailer_id == "abc123XYZ"
    assert SeriesExternalId.objects.filter(
        series=frieren, provider=SeriesExternalId.Provider.KITSU, external_id="1"
    ).exists()
    assert KitsuSyncState.objects.get(kind=SeriesKind.ANIME).next_offset == 1


def test_sync_kitsu_skips_curated_series():
    curated = SeriesFactory(
        title="Frieren", kind=SeriesKind.ANIME, is_curated=True, synopsis="Keep"
    )
    with patch("apps.tracker.kitsu.fetch_page", return_value=[_sample_entry(kitsu_id="1")]):
        report = sync_kitsu_catalogue(
            per_kind=1, kinds=(SeriesKind.ANIME,), skip_images=True, pace_seconds=0
        )
    assert report.skipped_curated == 1
    curated.refresh_from_db()
    assert curated.synopsis == "Keep"


def test_series_detail_endpoint_and_popularity_order(client):
    low = SeriesFactory(title="Obscure Show", popularity_rank=500)
    top = SeriesFactory(
        title="Top Hit",
        popularity_rank=1,
        synopsis="Top synopsis",
        youtube_trailer_id="vid123",
        genres=["Action"],
    )
    sequel = SeriesFactory(title="Top Hit Season 2", popularity_rank=2)
    SeriesRelation.objects.create(
        from_series=top, to_series=sequel, role=SeriesRelation.Role.SEQUEL
    )

    # Empty search orders by popularity_rank ascending.
    search_resp = TrackerApi().search()
    assert search_resp.status_code == 200
    assert [item["title"] for item in search_resp.json()["items"]] == [
        "Top Hit",
        "Top Hit Season 2",
        "Obscure Show",
    ]
    assert low.pk != top.pk

    # Detail endpoint returns full metadata, ordered seasons chain, and linked relations.
    detail_resp = client.get(f"/api/tracker/series/{top.pk}")
    assert detail_resp.status_code == 200
    body = detail_resp.json()
    assert body["synopsis"] == "Top synopsis"
    assert body["youtube_trailer_id"] == "vid123"
    assert body["genres"] == ["Action"]
    assert [s["title"] for s in body["seasons"]] == ["Top Hit", "Top Hit Season 2"]
    assert len(body["relations"]) == 1
    assert body["relations"][0]["role"] == "sequel"
    assert body["relations"][0]["series"]["title"] == "Top Hit Season 2"

    # Missing series returns 404.
    assert client.get("/api/tracker/series/999999").status_code == 404
