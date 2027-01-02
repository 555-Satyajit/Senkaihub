import Image from "next/image";
import { seriesStatusLabel } from "../model/chronicles";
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
  /** Show status pill on top-left when available (e.g. Airing, Upcoming). */
  showStatus?: boolean;
  /** Hide overlaid text when the caller renders title/meta outside the poster. */
  posterOnly?: boolean;
  sizes?: string;
  className?: string;
}

/** Displays a series' R2 WebP poster with colorful blur placeholder, or a styled fallback tile. */
export function SeriesTile({
  series,
  as: Heading = "h3",
  showStatus = false,
  posterOnly = false,
  sizes = "(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 220px",
  className = "",
}: SeriesTileProps) {
  const hasPoster = Boolean(series.poster_url);
  const statusText = showStatus ? seriesStatusLabel(series.status, series.kind) : null;

  return (
    <div
      className={`relative flex min-w-0 flex-col justify-end overflow-hidden bg-linear-to-br ${
        TONES[series.id % TONES.length]
      } ${className}`}
    >
      {hasPoster && (
        <Image
          src={series.poster_url!}
          alt={series.title}
          fill
          sizes={sizes}
          placeholder={series.blur_data_url ? "blur" : "empty"}
          blurDataURL={series.blur_data_url || undefined}
          className="object-cover transition-transform duration-300 group-hover:scale-[1.03]"
        />
      )}

      {statusText && (
        <span className="absolute top-2 left-2 z-10 rounded-[6px] bg-background/85 px-2 py-0.5 text-[10px] font-bold tracking-wide text-foreground uppercase backdrop-blur-sm">
          {statusText}
        </span>
      )}

      {!posterOnly && (
        <>
          {hasPoster && (
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-x-0 bottom-0 h-3/5 bg-linear-to-t from-background/95 via-background/60 to-transparent"
            />
          )}
          <div className="relative z-10 flex min-w-0 flex-col gap-0.5 p-3">
            <p className="text-[11px] font-semibold text-muted-foreground">
              {seriesKindLabel(series)}
            </p>
            <Heading className="line-clamp-2 font-heading text-sm leading-snug font-bold break-words text-foreground sm:text-base">
              {series.title}
            </Heading>
            {!hasPoster && series.title_native && series.title_native !== series.title && (
              <p className="truncate text-xs text-muted-foreground">{series.title_native}</p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
