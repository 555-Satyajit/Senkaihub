import { isAnime, type Progress, type Series, type SeriesKind } from "./series";

export type ChroniclesTab = "journal" | "oracle" | "akashic";
export type KindFilter = "all" | SeriesKind;

export const CHRONICLES_TABS: readonly { id: ChroniclesTab; label: string }[] = [
  { id: "journal", label: "Journal" },
  { id: "oracle", label: "Oracle" },
  { id: "akashic", label: "Akashic Records" },
];

export const KIND_FILTERS: readonly { id: KindFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "anime", label: "Anime" },
  { id: "manga", label: "Manga" },
  { id: "manhwa", label: "Manhwa" },
  { id: "manhua", label: "Manhua" },
];

const STATUS_LABELS: Record<NonNullable<Series["status"]>, string | null> = {
  airing: "Airing",
  upcoming: "Upcoming",
  finished: "Finished",
  hiatus: "Hiatus",
  unknown: null,
};

export function seriesStatusLabel(
  status: Series["status"],
  kind?: SeriesKind,
): string | null {
  if (!status) return null;
  if (status === "airing" && kind && !isAnime(kind)) return "Ongoing";
  return STATUS_LABELS[status];
}

export function parseChroniclesTab(value: string | null | undefined): ChroniclesTab {
  if (value === "oracle" || value === "akashic" || value === "journal") return value;
  return "journal";
}

export function filterProgressByKind(items: Progress[], filter: KindFilter): Progress[] {
  if (filter === "all") return items;
  return items.filter((item) => item.series.kind === filter);
}

export function countProgressByKind(items: Progress[]): Record<KindFilter, number> {
  const counts: Record<KindFilter, number> = {
    all: items.length,
    anime: 0,
    manga: 0,
    manhwa: 0,
    manhua: 0,
  };
  for (const item of items) {
    counts[item.series.kind] += 1;
  }
  return counts;
}

/** Short label like "Ep 12 / 24" or "Ch 5" when the total is unconfirmed. */
export function progressSummary(series: Series, unit: number): string {
  const prefix = isAnime(series.kind) ? "Ep" : "Ch";
  if (series.total_confirmed && series.total_units) {
    return `${prefix} ${unit} / ${series.total_units}`;
  }
  return `${prefix} ${unit}`;
}

/** 0-100 progress percentage when the series has a confirmed total, else null. */
export function progressPercent(series: Series, unit: number): number | null {
  if (!series.total_confirmed || !series.total_units || series.total_units <= 0) return null;
  return Math.min(100, Math.max(0, Math.round((unit / series.total_units) * 100)));
}

/** Whether a series is finished according to its confirmed total. */
export function isSeriesCompleted(series: Series, unit: number): boolean {
  return Boolean(series.total_confirmed && series.total_units && unit >= series.total_units);
}
