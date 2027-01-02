"use client";

import Link from "next/link";
import { Check, Pencil, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  isSeriesCompleted,
  progressPercent,
  progressSummary,
} from "../model/chronicles";
import {
  highestUnit,
  isAnime,
  kindDisplayName,
  unitName,
  type Progress,
} from "../model/series";
import { SeriesTile } from "./SeriesTile";

interface ChronicleEntryCardProps {
  entry: Progress;
  isBusy: boolean;
  onIncrement: (entry: Progress) => void;
  onEdit: (entry: Progress) => void;
  onRemove: (entry: Progress) => void;
}

/** One tracked anime or manga row in the user's Journal. */
export function ChronicleEntryCard({
  entry,
  isBusy,
  onIncrement,
  onEdit,
  onRemove,
}: ChronicleEntryCardProps) {
  const { series, unit } = entry;
  const max = highestUnit(series);
  const percent = progressPercent(series, unit);
  const completed = isSeriesCompleted(series, unit);
  const canIncrement = !completed && unit < max;
  const unitWord = unitName(series.kind);

  return (
    <article className="group flex min-w-0 flex-row items-center gap-3.5 border-b border-border/50 pb-4 sm:gap-4">
      <Link
        href={`/chronicles/${series.id}`}
        className="block shrink-0 rounded-[10px] focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
      >
        <SeriesTile
          series={series}
          posterOnly={Boolean(series.poster_url)}
          sizes="80px"
          className="h-24 w-17 shrink-0 rounded-[10px] border border-border/40 sm:h-28 sm:w-20"
        />
      </Link>

      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div className="flex min-w-0 items-start justify-between gap-2">
          <div className="min-w-0">
            <Link
              href={`/chronicles/${series.id}`}
              className="block truncate font-heading text-base font-bold text-foreground hover:text-primary"
            >
              {series.title}
            </Link>
            <p className="truncate text-xs text-muted-foreground">
              {kindDisplayName(series.kind)}
              {entry.source === "file" ? " · Imported" : ""}
              {completed ? " · Completed" : ""}
            </p>
          </div>
          <span className="shrink-0 font-heading text-sm font-semibold text-foreground tabular-nums">
            {progressSummary(series, unit)}
          </span>
        </div>

        {percent !== null && (
          <div
            role="progressbar"
            aria-valuenow={percent}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={`${series.title} progress`}
            className="h-1.5 w-full overflow-hidden rounded-full bg-secondary"
          >
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                completed ? "bg-accent" : "bg-primary"
              }`}
              style={{ width: `${percent}%` }}
            />
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2 pt-0.5">
          {completed ? (
            <span className="inline-flex h-8 items-center gap-1.5 rounded-[8px] bg-accent/15 px-3 text-xs font-semibold text-accent">
              <Check aria-hidden="true" className="size-3.5" />
              Done
            </span>
          ) : (
            <Button
              type="button"
              size="sm"
              disabled={isBusy || !canIncrement}
              onClick={() => onIncrement(entry)}
              aria-label={`Add one ${unitWord} to ${series.title}`}
              className="h-8 rounded-[8px] px-3 text-xs font-bold tabular-nums"
            >
              +1 {isAnime(series.kind) ? "Ep" : "Ch"}
            </Button>
          )}

          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={isBusy}
            onClick={() => onEdit(entry)}
            aria-label={`Edit progress for ${series.title}`}
            className="h-8 rounded-[8px] px-2.5 text-xs text-muted-foreground hover:text-foreground"
          >
            <Pencil aria-hidden="true" className="size-3.5" />
            Edit
          </Button>

          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={isBusy}
            onClick={() => onRemove(entry)}
            aria-label={`Remove ${series.title} from Journal`}
            className="ml-auto h-8 rounded-[8px] px-2.5 text-xs text-muted-foreground hover:text-destructive"
          >
            <Trash2 aria-hidden="true" className="size-3.5" />
            <span className="sr-only sm:not-sr-only">Remove</span>
          </Button>
        </div>
      </div>
    </article>
  );
}
