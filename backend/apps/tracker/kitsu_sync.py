"""Syncs popular Anime, Manga, Manhwa, and Manhua from Kitsu into Postgres + Cloudflare R2."""

import logging
import time
from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction

from apps.media import storage
from apps.media.images import InvalidImage, encode_series_art
from apps.tracker import kitsu
from apps.tracker.models import (
    KitsuSyncState,
    Series,
    SeriesExternalId,
    SeriesKind,
    SeriesRelation,
    SeriesStatus,
)

logger = logging.getLogger(__name__)

POSTER_MAX_WIDTH = 480
BANNER_MAX_WIDTH = 1280
CACHE_CONTROL = "public, max-age=31536000, immutable"
DEFAULT_KINDS = (
    SeriesKind.ANIME,
    SeriesKind.MANGA,
    SeriesKind.MANHWA,
    SeriesKind.MANHUA,
)


@dataclass
class SyncReport:
    created: int = 0
    updated: int = 0
    skipped_curated: int = 0
    images_uploaded: int = 0
    image_errors: int = 0
    relations_linked: int = 0
    per_kind_offsets: dict[str, int] = field(default_factory=dict)


def _r2_configured() -> bool:
    return bool(
        settings.R2_ACCOUNT_ID
        and settings.R2_ACCESS_KEY_ID
        and settings.R2_SECRET_ACCESS_KEY
        and settings.R2_BUCKET_NAME
        and settings.R2_PUBLIC_BASE_URL
    )


def _poster_key(kind: str, kitsu_id: str) -> str:
    return f"chronicles/posters/{kind}-{kitsu_id}.webp"


def _banner_key(kind: str, kitsu_id: str) -> str:
    return f"chronicles/banners/{kind}-{kitsu_id}.webp"


def _upload_art(
    client,
    source_url: str,
    *,
    key: str,
    max_width: int,
    report: SyncReport,
) -> tuple[str, str, str]:
    """Download, WebP-convert, and upload one image to R2. Returns (public_url, blur, hex)."""
    if not source_url:
        return "", "", ""
    raw = kitsu.download_image(client, source_url)
    if not raw:
        report.image_errors += 1
        return "", "", ""
    try:
        art = encode_series_art(raw, max_width=max_width)
    except InvalidImage:
        report.image_errors += 1
        return "", "", ""
    try:
        storage.upload(key, art.webp, content_type="image/webp", cache_control=CACHE_CONTROL)
    except storage.STORAGE_ERRORS:
        logger.warning("R2 upload failed for %s", key)
        report.image_errors += 1
        return "", "", ""
    report.images_uploaded += 1
    return storage.public_url(key), art.blur_data_url, art.accent_color


def _find_existing(entry: kitsu.KitsuEntry) -> Series | None:
    link = (
        SeriesExternalId.objects.select_related("series")
        .filter(
            provider=SeriesExternalId.Provider.KITSU,
            kind=entry.kind,
            external_id=entry.kitsu_id,
        )
        .first()
    )
    if link is not None:
        return link.series
    return Series.objects.filter(kind=entry.kind, title__iexact=entry.title).first()


def _link_pending_relations(
    pending: list[tuple[int, kitsu.KitsuRelation]], report: SyncReport
) -> None:
    """Resolve Kitsu target IDs to local Series rows and create bidirectional season links."""
    if not pending:
        return
    # Map ("anime"|"manga", external_id) -> series_id across all Kitsu-linked series.
    kitsu_map: dict[tuple[str, str], int] = {}
    for row in SeriesExternalId.objects.filter(
        provider=SeriesExternalId.Provider.KITSU
    ).values_list("kind", "external_id", "series_id"):
        kind, ext_id, series_id = row
        media_type = "anime" if kind == SeriesKind.ANIME else "manga"
        kitsu_map[(media_type, ext_id)] = series_id

    reverse_role = {
        SeriesRelation.Role.SEQUEL: SeriesRelation.Role.PREQUEL,
        SeriesRelation.Role.PREQUEL: SeriesRelation.Role.SEQUEL,
    }
    to_create: list[SeriesRelation] = []
    for from_id, rel in pending:
        to_id = kitsu_map.get((rel.target_media_type, rel.target_kitsu_id))
        if not to_id or to_id == from_id:
            continue
        to_create.append(SeriesRelation(from_series_id=from_id, to_series_id=to_id, role=rel.role))
        if rel.role in reverse_role:
            to_create.append(
                SeriesRelation(
                    from_series_id=to_id, to_series_id=from_id, role=reverse_role[rel.role]
                )
            )
    if to_create:
        created = SeriesRelation.objects.bulk_create(to_create, ignore_conflicts=True)
        report.relations_linked += len(created)


def _upsert_entry(
    client,
    entry: kitsu.KitsuEntry,
    *,
    upload_images: bool,
    report: SyncReport,
) -> int | None:
    existing = _find_existing(entry)
    if existing is not None and existing.is_curated:
        report.skipped_curated += 1
        return existing.pk

    poster_url = existing.poster_url if existing else ""
    banner_url = existing.banner_url if existing else ""
    blur_data_url = existing.blur_data_url if existing else ""
    accent_color = existing.accent_color if existing else ""

    if upload_images:
        if entry.poster_source_url and (not poster_url or not blur_data_url):
            p_url, blur, color = _upload_art(
                client,
                entry.poster_source_url,
                key=_poster_key(entry.kind, entry.kitsu_id),
                max_width=POSTER_MAX_WIDTH,
                report=report,
            )
            if p_url:
                poster_url, blur_data_url, accent_color = p_url, blur, color
        if entry.banner_source_url and not banner_url:
            b_url, _, _ = _upload_art(
                client,
                entry.banner_source_url,
                key=_banner_key(entry.kind, entry.kitsu_id),
                max_width=BANNER_MAX_WIDTH,
                report=report,
            )
            if b_url:
                banner_url = b_url

    trailer_id = existing.youtube_trailer_id if existing else ""
    if (
        entry.youtube_trailer_id
        and entry.youtube_trailer_id != trailer_id
        and (
            not upload_images or kitsu.is_playable_youtube_trailer(client, entry.youtube_trailer_id)
        )
    ):
        trailer_id = entry.youtube_trailer_id

    fields = {
        "title": entry.title,
        "title_native": entry.title_native,
        "subtype": entry.subtype,
        "status": entry.status,
        "synopsis": entry.synopsis,
        "genres": list(entry.genres),
        "start_date": entry.start_date,
        "popularity_rank": entry.popularity_rank,
        "youtube_trailer_id": trailer_id,
        "poster_url": poster_url,
        "banner_url": banner_url,
        "blur_data_url": blur_data_url,
        "accent_color": accent_color,
    }
    if entry.total_units is not None and (existing is None or not existing.total_confirmed):
        fields["total_units"] = entry.total_units
        if entry.status == SeriesStatus.FINISHED:
            fields["total_confirmed"] = True

    with transaction.atomic():
        if existing is None:
            series = Series.objects.create(kind=entry.kind, **fields)
            report.created += 1
        else:
            for attr, value in fields.items():
                setattr(existing, attr, value)
            existing.save(update_fields=list(fields.keys()))
            series = existing
            report.updated += 1

        SeriesExternalId.objects.get_or_create(
            provider=SeriesExternalId.Provider.KITSU,
            kind=entry.kind,
            external_id=entry.kitsu_id,
            defaults={"series": series},
        )
        return series.pk


def sync_kitsu_catalogue(
    *,
    per_kind: int = 100,
    kinds: tuple[str, ...] = DEFAULT_KINDS,
    start_offset: int | None = None,
    skip_images: bool = False,
    pace_seconds: float = kitsu.PACE_SECONDS,
) -> SyncReport:
    """Pull `per_kind` popular titles for each kind, convert posters to WebP in R2, save to DB."""
    report = SyncReport()
    upload_images = not skip_images and _r2_configured()
    if not skip_images and not upload_images:
        logger.warning("R2 is not configured; syncing Kitsu metadata without uploading images.")

    pending_relations: list[tuple[int, kitsu.KitsuRelation]] = []
    with kitsu.make_client() as client:
        for kind in kinds:
            state, _ = KitsuSyncState.objects.get_or_create(kind=kind)
            offset = state.next_offset if start_offset is None else start_offset
            fetched = 0
            exhausted = False

            while fetched < per_kind:
                batch_limit = min(kitsu.PAGE_LIMIT, per_kind - fetched)
                entries = kitsu.fetch_page(client, kind=kind, offset=offset, limit=batch_limit)
                if not entries:
                    exhausted = True
                    break
                for entry in entries:
                    series_id = _upsert_entry(
                        client, entry, upload_images=upload_images, report=report
                    )
                    if series_id is not None:
                        for rel in entry.relations:
                            pending_relations.append((series_id, rel))
                fetched += len(entries)
                offset += len(entries)
                if len(entries) < batch_limit:
                    exhausted = True
                    break
                if pace_seconds > 0:
                    time.sleep(pace_seconds)

            next_offset = 0 if exhausted else offset
            if start_offset is None:
                state.next_offset = next_offset
                state.save(update_fields=["next_offset", "updated_at"])
            report.per_kind_offsets[kind] = next_offset

    _link_pending_relations(pending_relations, report)
    return report
