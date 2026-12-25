"""Batched Apex Champion summary selectors derived from published HallOfFameEntry rows."""

from collections.abc import Iterable

from .models import HallOfFameEntry


def _reduce_champion_rows(rows: Iterable[dict], id_field: str) -> dict[int, dict]:
    """Collapse HallOfFameEntry value dicts into per-id champion summaries."""
    grouped: dict[int, tuple[int, int, object, int, str, str]] = {}
    for row in rows:
        key = row[id_field]
        if key is None:
            continue
        row_id = row["id"]
        rank = row["rank"]
        awarded_at = row["awarded_at"]
        period_type = row["period_type"]
        period_key = row["period_key"]
        current = grouped.get(key)
        if current is None:
            grouped[key] = (1, rank, awarded_at, row_id, period_type, period_key)
        else:
            count, best_rank, latest_at, latest_id, latest_type, latest_key = current
            best_rank = min(best_rank, rank)
            if (awarded_at, row_id) > (latest_at, latest_id):
                latest_at = awarded_at
                latest_id = row_id
                latest_type = period_type
                latest_key = period_key
            grouped[key] = (count + 1, best_rank, latest_at, latest_id, latest_type, latest_key)

    return {
        key: {
            "count": count,
            "best_rank": best_rank,
            "latest_period_type": latest_type,
            "latest_period_key": latest_key,
        }
        for key, (
            count,
            best_rank,
            _latest_at,
            _latest_id,
            latest_type,
            latest_key,
        ) in grouped.items()
    }


def champion_summaries_for_posts(post_ids: list[int]) -> dict[int, dict]:
    """Return Apex Champion summaries keyed by post_id in a single query."""
    if not post_ids:
        return {}
    rows = HallOfFameEntry.objects.filter(
        post_id__in=post_ids, status=HallOfFameEntry.Status.PUBLISHED
    ).values("id", "post_id", "rank", "period_type", "period_key", "awarded_at")
    return _reduce_champion_rows(rows, "post_id")


def champion_summaries_for_users(user_ids: list[int]) -> dict[int, dict]:
    """Return Apex Champion summaries keyed by author_id in a single query."""
    if not user_ids:
        return {}
    rows = HallOfFameEntry.objects.filter(
        author_id__in=user_ids, status=HallOfFameEntry.Status.PUBLISHED
    ).values("id", "author_id", "rank", "period_type", "period_key", "awarded_at")
    return _reduce_champion_rows(rows, "author_id")
