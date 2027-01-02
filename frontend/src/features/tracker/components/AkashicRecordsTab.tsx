"use client";

import { Check, Plus, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { KIND_FILTERS, progressSummary, type KindFilter } from "../model/chronicles";
import type { Series } from "../model/series";
import { SeriesTile } from "./SeriesTile";

interface AkashicRecordsTabProps {
  query: string;
  onQueryChange: (value: string) => void;
  kindFilter: KindFilter;
  onKindFilterChange: (kind: KindFilter) => void;
  items: Series[];
  trackedUnits: ReadonlyMap<number, number>;
  isPending: boolean;
  isRefreshing: boolean;
  isError: boolean;
  hasNextPage: boolean;
  isFetchingNextPage: boolean;
  onLoadMore: () => void;
  onRetry: () => void;
  onSelectSeries: (series: Series, currentUnit: number) => void;
}

/** Browse and search the full anime and manga catalogue (Akashic Records). */
export function AkashicRecordsTab({
  query,
  onQueryChange,
  kindFilter,
  onKindFilterChange,
  items,
  trackedUnits,
  isPending,
  isRefreshing,
  isError,
  hasNextPage,
  isFetchingNextPage,
  onLoadMore,
  onRetry,
  onSelectSeries,
}: AkashicRecordsTabProps) {
  return (
    <section aria-label="Akashic Records catalogue" className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-sm">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            value={query}
            onChange={(event) => onQueryChange(event.target.value)}
            placeholder="Search Akashic Records…"
            aria-label="Search Akashic Records"
            maxLength={100}
            className="h-10 rounded-[10px] border-border/60 bg-secondary/40 pl-9"
          />
        </div>

        <div role="group" aria-label="Filter by format" className="flex items-center gap-1.5">
          {KIND_FILTERS.map((filter) => {
            const active = kindFilter === filter.id;
            return (
              <button
                key={filter.id}
                type="button"
                aria-pressed={active}
                onClick={() => onKindFilterChange(filter.id)}
                className={`h-8 cursor-pointer rounded-[8px] px-3 text-xs font-semibold transition-colors ${
                  active
                    ? "bg-primary text-primary-foreground"
                    : "bg-secondary/50 text-muted-foreground hover:bg-secondary hover:text-foreground"
                }`}
              >
                {filter.label}
              </button>
            );
          })}
        </div>
      </div>

      {isError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm"
        >
          <span>Could not load Akashic Records. Please try again.</span>
          <Button type="button" variant="outline" size="sm" onClick={onRetry}>
            Try again
          </Button>
        </div>
      )}

      {isPending && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5">
          {Array.from({ length: 10 }, (_, index) => (
            <div
              key={index}
              aria-hidden="true"
              className="aspect-[3/4] animate-pulse rounded-[12px] bg-secondary/50"
            />
          ))}
        </div>
      )}

      {!isPending && !isError && items.length === 0 && (
        <div className="border-t border-border/50 py-12 text-center">
          <p className="font-heading text-base font-bold text-foreground">No records found</p>
          <p className="mt-1 text-sm text-muted-foreground">
            {query.trim()
              ? "Try a shorter title or switch the Anime / Manga filter."
              : "No series are available in the catalogue yet."}
          </p>
        </div>
      )}

      {!isPending && items.length > 0 && (
        <div
          aria-busy={isRefreshing}
          className={`grid grid-cols-2 gap-3 transition-opacity sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5 ${
            isRefreshing ? "opacity-60" : ""
          }`}
        >
          {items.map((series) => {
            const currentUnit = trackedUnits.get(series.id);
            const isTracked = currentUnit !== undefined;
            return (
              <div key={series.id} className="group flex min-w-0 flex-col gap-2">
                <SeriesTile
                  series={series}
                  className="aspect-[3/4] w-full rounded-[12px] border border-border/40"
                />
                <Button
                  type="button"
                  size="sm"
                  variant={isTracked ? "secondary" : "outline"}
                  onClick={() => onSelectSeries(series, currentUnit ?? 0)}
                  className="h-8 w-full rounded-[8px] text-xs font-semibold"
                >
                  {isTracked ? (
                    <>
                      <Check aria-hidden="true" className="size-3.5 text-accent" />
                      {progressSummary(series, currentUnit)}
                    </>
                  ) : (
                    <>
                      <Plus aria-hidden="true" className="size-3.5" />
                      Add to Journal
                    </>
                  )}
                </Button>
              </div>
            );
          })}
        </div>
      )}

      {hasNextPage && (
        <div className="flex justify-center pt-2">
          <Button
            type="button"
            variant="outline"
            disabled={isFetchingNextPage}
            onClick={onLoadMore}
            className="rounded-[8px]"
          >
            {isFetchingNextPage ? "Loading…" : "Load more records"}
          </Button>
        </div>
      )}
    </section>
  );
}
