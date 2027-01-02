from django.db.models import Case, IntegerField, Q, Value, When
from django.db.models.functions import Coalesce, Replace

from apps.tracker.models import Series, SeriesKind, SeriesRelation, UserProgress
from common.cursors import decode_count_cursor, encode_cursor
from common.errors import RuleViolation

SERIES_PER_PAGE = 20
# The highest episode or chapter anyone can enter while a series has no confirmed total.
MAX_UNIT = 10_000
MAX_ID = 2**63 - 1


def series_not_found() -> RuleViolation:
    return RuleViolation("series_not_found", "Series not found.", status=404)


def get_series(series_id: int) -> Series:
    """Any series, offered or not: a vault can outlive its series' place in the search."""
    series = Series.objects.filter(pk=series_id).first() if 0 < series_id <= MAX_ID else None
    if series is None:
        raise series_not_found()
    return series


def highest_unit(series: Series) -> int:
    """The last episode or chapter that makes sense for this series."""
    return series.total_units if series.total_confirmed else MAX_UNIT


def unit_name(kind: str) -> str:
    return "episode" if kind == SeriesKind.ANIME else "chapter"


def _season_chain(series: Series) -> list[Series]:
    """Walk prequel/sequel links of the same kind to return seasons in chronological order."""
    # Walk backwards to the earliest prequel (capped to guard against cycles).
    root = series
    seen_back = {root.pk}
    for _ in range(25):
        prequel_rel = (
            SeriesRelation.objects.select_related("to_series")
            .filter(
                from_series=root,
                role=SeriesRelation.Role.PREQUEL,
                to_series__kind=series.kind,
            )
            .first()
        )
        if prequel_rel is None or prequel_rel.to_series_id in seen_back:
            break
        root = prequel_rel.to_series
        seen_back.add(root.pk)

    # Walk forward along sequel links from root.
    seasons = [root]
    seen_fwd = {root.pk}
    current = root
    for _ in range(25):
        sequel_rel = (
            SeriesRelation.objects.select_related("to_series")
            .filter(
                from_series=current,
                role=SeriesRelation.Role.SEQUEL,
                to_series__kind=series.kind,
            )
            .first()
        )
        if sequel_rel is None or sequel_rel.to_series_id in seen_fwd:
            break
        current = sequel_rel.to_series
        seen_fwd.add(current.pk)
        seasons.append(current)

    return seasons


def get_series_detail(series_id: int) -> dict:
    """One series with its ordered franchise seasons and other linked works."""
    series = get_series(series_id)
    seasons = _season_chain(series)
    relations = [
        {"role": rel.role, "series": rel.to_series}
        for rel in series.outgoing_relations.select_related("to_series").order_by("pk")
    ]
    return {"series": series, "seasons": seasons, "relations": relations}


def _match_rank(q: str) -> Case:
    """0 for the exact title, 1 for a title that starts with `q`, 2 for the rest."""
    return Case(
        When(Q(typed_title__iexact=q) | Q(title_native__iexact=q), then=Value(0)),
        When(Q(typed_title__istartswith=q) | Q(title_native__istartswith=q), then=Value(1)),
        default=Value(2),
        output_field=IntegerField(),
    )


def search_series(*, q: str = "", kind: str | None = None, cursor: str | None = None) -> dict:
    """One page of the series on offer, best matches first."""
    series = Series.objects.filter(is_active=True)
    if kind:
        series = series.filter(kind=kind)
    # Postgres refuses NUL characters. People type the × in "Spy × Family" as an x.
    q = q.replace("\x00", "").replace("×", "x").strip()
    if q:
        series = series.annotate(typed_title=Replace("title", Value("×"), Value("x")))
        series = series.filter(Q(typed_title__icontains=q) | Q(title_native__icontains=q))
        series = series.annotate(rank=_match_rank(q))
    else:
        series = series.annotate(
            rank=Coalesce("popularity_rank", Value(10_000_000), output_field=IntegerField())
        )
    if cursor:
        rank, last_id = decode_count_cursor(cursor, "series")
        series = series.filter(Q(rank__gt=rank) | Q(rank=rank, id__gt=last_id))

    rows = list(series.order_by("rank", "id")[: SERIES_PER_PAGE + 1])
    page = rows[:SERIES_PER_PAGE]
    more = len(rows) > SERIES_PER_PAGE
    return {
        "items": page,
        "next_cursor": encode_cursor("series", page[-1].rank, page[-1].pk) if more else None,
    }


def progress_of(user) -> list[UserProgress]:
    """The user's own list, last changed first."""
    progress = UserProgress.objects.filter(user=user).select_related("series")
    return list(progress.order_by("-updated_at", "-pk"))
