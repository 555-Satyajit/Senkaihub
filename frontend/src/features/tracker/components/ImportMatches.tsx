"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { unmatchedText, type ListRead } from "../model/list-import";
import { seriesKindLabel, unitLabel } from "../model/series";

const PER_PAGE = 50;

interface ImportMatchesProps {
  list: ListRead;
  picked: ReadonlySet<number>;
  onPickedChange: (picked: ReadonlySet<number>) => void;
  disabled: boolean;
}

/** What was found in the list. Nothing is ticked to begin with: a title is only a suggestion. */
export function ImportMatches({ list, picked, onPickedChange, disabled }: ImportMatchesProps) {
  const id = useId();
  const [shown, setShown] = useState(PER_PAGE);
  const { matches, unmatched } = list;
  const isAllPicked = matches.length > 0 && picked.size === matches.length;

  const toggle = (seriesId: number) => {
    const next = new Set(picked);
    if (!next.delete(seriesId)) next.add(seriesId);
    onPickedChange(next);
  };

  return (
    <div className="flex min-w-0 flex-col gap-4">
      {matches.length > 0 && (
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-foreground">
              Tick the ones that are right. {picked.size} of {matches.length} ticked.
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={disabled}
              onClick={() =>
                onPickedChange(new Set(isAllPicked ? [] : matches.map(({ series }) => series.id)))
              }
            >
              {isAllPicked ? "Untick all" : "Tick all"}
            </Button>
          </div>
          <ul
            aria-label="Matches"
            className="max-h-64 divide-y divide-border/40 overflow-y-auto rounded-lg border border-border/60"
          >
            {matches.slice(0, shown).map(({ series, unit, current_unit }) => (
              <li key={series.id} className="flex items-center gap-3 px-3 py-2">
                <Checkbox
                  id={`${id}-${series.id}`}
                  checked={picked.has(series.id)}
                  onCheckedChange={() => toggle(series.id)}
                  disabled={disabled}
                />
                <Label
                  htmlFor={`${id}-${series.id}`}
                  className="flex min-w-0 flex-1 cursor-pointer flex-col items-start gap-0.5 leading-normal"
                >
                  <span className="break-words">{series.title}</span>
                  <span className="text-xs font-normal text-muted-foreground">
                    {seriesKindLabel(series)} · {current_unit === 0 ? "Not started" : current_unit} →{" "}
                    {unitLabel(series.kind, unit)}
                  </span>
                </Label>
              </li>
            ))}
          </ul>
          {matches.length > shown && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setShown(shown + PER_PAGE)}
              className="self-start"
            >
              Show more
            </Button>
          )}
        </div>
      )}
      {matches.length === 0 && (
        <p role="status" className="text-sm text-muted-foreground">
          Nothing in this list would raise your progress.
        </p>
      )}
      {list.already_count > 0 && (
        <p className="text-xs text-muted-foreground">
          {list.already_count} more {list.already_count === 1 ? "is" : "are"} already this far or further.
        </p>
      )}
      {unmatched.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer font-medium text-foreground">
            {list.unmatched_count} couldn’t be used
          </summary>
          <p className="mt-2 text-xs text-muted-foreground">
            You can set these by hand in their vaults.
            {list.unmatched_count > unmatched.length && ` The first ${unmatched.length}:`}
          </p>
          <ul className="mt-1 max-h-40 list-disc space-y-1 overflow-y-auto pl-5 text-xs text-muted-foreground">
            {unmatched.map((entry, index) => (
              <li key={index} className="break-words">
                {unmatchedText(entry)}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
