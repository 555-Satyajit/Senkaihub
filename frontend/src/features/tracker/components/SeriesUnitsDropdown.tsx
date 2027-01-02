"use client";

import { useState } from "react";
import { Check, ChevronDown } from "lucide-react";
import { isAnime, unitName, type SeriesDetail } from "../model/series";

const CHUNK_SIZE = 50;

interface SeriesUnitsDropdownProps {
  series: SeriesDetail;
  currentUnit: number;
  isBusy: boolean;
  onSelectUnit: (unit: number) => void;
}

/** Collapsible Episodes / Chapters selector with chunked ranges for long series. */
export function SeriesUnitsDropdown({
  series,
  currentUnit,
  isBusy,
  onSelectUnit,
}: SeriesUnitsDropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [chunkIndex, setChunkIndex] = useState(0);

  const total = series.total_units ?? 0;
  // Don't show an empty dropdown when total episodes/chapters are unknown (e.g. ongoing manhwa).
  if (total < 1) return null;

  const anime = isAnime(series.kind);
  const pluralLabel = anime ? "Episodes" : "Chapters";
  const singularShort = anime ? "Ep" : "Ch";
  const unitWord = unitName(series.kind);

  const chunkCount = Math.ceil(total / CHUNK_SIZE);
  const safeChunk = Math.min(chunkIndex, Math.max(0, chunkCount - 1));
  const rangeStart = safeChunk * CHUNK_SIZE + 1;
  const rangeEnd = Math.min(total, (safeChunk + 1) * CHUNK_SIZE);
  const numbers = Array.from({ length: rangeEnd - rangeStart + 1 }, (_, i) => rangeStart + i);

  const subtitle =
    series.status === "upcoming"
      ? anime
        ? "Upcoming release — not yet aired."
        : "Upcoming release — not yet published."
      : series.status === "airing"
        ? anime
          ? `Currently airing · tap any ${unitWord} to update your Journal.`
          : `Ongoing · tap any ${unitWord} to update your Journal.`
        : `Tap any ${unitWord} to set your Journal progress.`;

  return (
    <section className="border-t border-border/50 pt-5">
      <button
        type="button"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((prev) => !prev)}
        className="flex w-full cursor-pointer items-center justify-between gap-3 rounded-[12px] border border-border/50 bg-secondary/25 px-4 py-3 text-left transition-colors hover:bg-secondary/45"
      >
        <div className="min-w-0">
          <p className="font-heading text-sm font-bold text-foreground">
            {pluralLabel} ({total})
          </p>
          <p className="text-xs text-muted-foreground">{subtitle}</p>
        </div>
        <ChevronDown
          aria-hidden="true"
          className={`size-4 shrink-0 text-muted-foreground transition-transform duration-200 ${
            isOpen ? "rotate-180" : ""
          }`}
        />
      </button>

      {isOpen && (
        <div className="mt-3 flex flex-col gap-3 rounded-[12px] border border-border/40 bg-card/60 p-3.5 sm:p-4">
          {chunkCount > 1 && (
            <div
              role="group"
              aria-label={`${pluralLabel} ranges`}
              className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-1"
            >
              {Array.from({ length: chunkCount }, (_, idx) => {
                const start = idx * CHUNK_SIZE + 1;
                const end = Math.min(total, (idx + 1) * CHUNK_SIZE);
                const active = idx === safeChunk;
                return (
                  <button
                    key={idx}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setChunkIndex(idx)}
                    className={`h-7 shrink-0 cursor-pointer rounded-[6px] px-2.5 text-xs font-semibold tabular-nums transition-colors ${
                      active
                        ? "bg-primary text-primary-foreground"
                        : "bg-secondary/60 text-muted-foreground hover:bg-secondary hover:text-foreground"
                    }`}
                  >
                    {start}–{end}
                  </button>
                );
              })}
            </div>
          )}

          <div className="grid grid-cols-4 gap-1.5 sm:grid-cols-6 md:grid-cols-8 lg:grid-cols-10">
            {numbers.map((num) => {
              const watched = num <= currentUnit;
              return (
                <button
                  key={num}
                  type="button"
                  disabled={isBusy}
                  onClick={() => onSelectUnit(num)}
                  aria-label={`Set progress to ${unitWord} ${num}`}
                  className={`flex h-9 cursor-pointer items-center justify-center gap-1 rounded-[8px] border text-xs font-semibold tabular-nums transition-colors ${
                    watched
                      ? "border-primary/50 bg-primary/15 text-foreground hover:bg-primary/25"
                      : "border-border/50 bg-secondary/30 text-muted-foreground hover:border-border hover:bg-secondary/60 hover:text-foreground"
                  }`}
                >
                  {watched && <Check aria-hidden="true" className="size-3 text-primary" />}
                  <span>
                    {singularShort} {num}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
