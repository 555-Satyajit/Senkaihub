import Link from "next/link";
import { ChevronRight } from "lucide-react";
import type { SeriesSearchResult } from "../api/search-api";

const TONES = [
  "from-primary/35 via-secondary to-card",
  "from-accent/30 via-secondary to-card",
  "from-primary/20 via-secondary to-accent/25",
  "from-secondary via-primary/20 to-card",
];

interface SearchSeriesRowProps {
  series: SeriesSearchResult;
  onNavigate?: () => void;
}

/** One borderless anime/manga series result row. */
export function SearchSeriesRow({ series, onNavigate }: SearchSeriesRowProps) {
  const kind = series.kind === "manga" ? "Manga" : "Anime";
  const unitLabel =
    series.total_confirmed && series.total_units
      ? `${series.total_units} ${series.kind === "manga" ? "ch" : "ep"}`
      : null;
  const initials = series.title
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word[0] ?? "")
    .join("")
    .toUpperCase();

  return (
    <Link
      href="/chronicles?tab=akashic"
      onClick={onNavigate}
      className="flex min-w-0 items-center gap-3 px-1 py-2.5 transition-colors hover:bg-secondary/30"
    >
      <span
        aria-hidden="true"
        className={`flex size-10 shrink-0 items-center justify-center rounded-[10px] border border-border/40 bg-linear-to-br font-heading text-xs font-black text-foreground ${
          TONES[series.id % TONES.length]
        }`}
      >
        {initials}
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate font-heading text-sm font-bold text-foreground">{series.title}</p>
        <p className="truncate text-xs text-muted-foreground tabular-nums">
          {unitLabel ? `${kind} · ${unitLabel}` : kind}
        </p>
      </div>
      <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-muted-foreground/70" />
    </Link>
  );
}
