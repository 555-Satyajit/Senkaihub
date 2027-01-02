import type { components } from "@/lib/api/schema";

type Schemas = components["schemas"];

export type Series = Schemas["SeriesOut"];
export type SeriesDetail = Schemas["SeriesDetailOut"];
export type SeriesKind = Series["kind"];
export type SeriesPage = Schemas["SeriesPageOut"];
export type Progress = Schemas["ProgressOut"];

/** The highest episode or chapter the API takes while a series has no confirmed total. */
const MAX_UNIT = 10_000;

const KIND_LABELS: Record<SeriesKind, string> = {
  anime: "Anime",
  manga: "Manga",
  manhwa: "Manhwa",
  manhua: "Manhua",
};

/** Whether the series is counted in episodes (anime) or chapters (manga/manhwa/manhua). */
export const isAnime = (kind: SeriesKind) => kind === "anime";

export const kindDisplayName = (kind: SeriesKind) => KIND_LABELS[kind] ?? "Anime";

/** What the series is counted in. */
export const unitName = (kind: SeriesKind) => (isAnime(kind) ? "episode" : "chapter");

export const unitLabel = (kind: SeriesKind, unit: number) =>
  `${isAnime(kind) ? "Episode" : "Chapter"} ${unit}`;

/** The question the progress field answers, such as "I've watched up to episode". */
export const progressQuestion = (kind: SeriesKind) =>
  isAnime(kind) ? "I’ve watched up to episode" : "I’ve read up to chapter";

export const highestUnit = (series: Pick<Series, "total_units" | "total_confirmed">) =>
  series.total_confirmed && series.total_units ? series.total_units : MAX_UNIT;

/** "Anime · 28 episodes". A total nobody has confirmed is left out. */
export function seriesKindLabel(series: Series): string {
  const kind = kindDisplayName(series.kind);
  if (!series.total_confirmed || !series.total_units) return kind;
  const unit = unitName(series.kind);
  return `${kind} · ${series.total_units} ${unit}${series.total_units === 1 ? "" : "s"}`;
}

/** The typed episode or chapter, or null when it isn't a whole number in the range. */
export function parseUnit(text: string, min: number, max: number): number | null {
  if (!/^\d+$/.test(text.trim())) return null;
  const unit = Number(text);
  return unit >= min && unit <= max ? unit : null;
}

/** The value after pressing − or +. Starts from the lowest one when nothing usable is typed. */
export function stepUnit(text: string, step: 1 | -1, min: number, max: number): string {
  const unit = /^\d+$/.test(text.trim()) ? Number(text) : min - step;
  return String(Math.min(max, Math.max(min, unit + step)));
}
