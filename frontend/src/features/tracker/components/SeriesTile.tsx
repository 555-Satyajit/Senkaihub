import type { Series } from "../model/series";
import { seriesKindLabel } from "../model/series";

const TONES = [
  "from-primary/35 via-secondary to-card",
  "from-accent/30 via-secondary to-card",
  "from-primary/25 via-card to-accent/25",
  "from-secondary via-primary/20 to-card",
];

interface SeriesTileProps {
  series: Series;
  /** The heading level on the page it is shown on. */
  as?: "h1" | "h3";
  className?: string;
}

/** Stands in for a cover: the title on a tile whose colour belongs to the series. */
export function SeriesTile({ series, as: Heading = "h3", className = "" }: SeriesTileProps) {
  return (
    <div
      className={`flex min-w-0 flex-col justify-end gap-1 bg-linear-to-br p-4 ${TONES[series.id % TONES.length]} ${className}`}
    >
      <p className="text-xs font-semibold text-muted-foreground">{seriesKindLabel(series)}</p>
      <Heading className="line-clamp-3 font-heading text-lg leading-snug font-bold break-words text-foreground">
        {series.title}
      </Heading>
      {series.title_native && series.title_native !== series.title && (
        <p className="truncate text-xs text-muted-foreground">{series.title_native}</p>
      )}
    </div>
  );
}
