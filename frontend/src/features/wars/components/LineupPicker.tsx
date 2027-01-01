"use client";

import { ArrowDown, ArrowUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { WarEntry } from "../model/war";
import { LINEUP_SIZE, lineupHint } from "../model/lineup";
import { WarEntryCard } from "./WarEntryCard";

interface LineupPickerProps {
  entries: WarEntry[];
  /** The chosen entries' ids, in the order of their duels. */
  lineup: number[];
  onToggle: (id: number) => void;
  onMove: (id: number, by: -1 | 1) => void;
}

interface MoveButtonProps {
  label: string;
  isAtEnd: boolean;
  onMove: () => void;
  up?: boolean;
}

/** Stays focusable at either end, so that moving something up twice doesn't lose the keyboard. */
function MoveButton({ label, isAtEnd, onMove, up }: MoveButtonProps) {
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <Button
      type="button"
      variant="outline"
      size="icon"
      aria-label={label}
      aria-disabled={isAtEnd}
      onClick={() => !isAtEnd && onMove()}
      className="aria-disabled:cursor-default aria-disabled:opacity-40"
    >
      <Icon aria-hidden="true" />
    </Button>
  );
}

/** Choose up to three drawings and put them in order. Everything is a button. */
export function LineupPicker({ entries, lineup, onToggle, onMove }: LineupPickerProps) {
  const chosen = lineup.flatMap((id) => entries.find((entry) => entry.id === id) ?? []);
  const spare = entries.filter((entry) => !lineup.includes(entry.id));
  const isFull = lineup.length >= LINEUP_SIZE;
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <section aria-labelledby="war-lineup" className="flex flex-col gap-2">
        <h3 id="war-lineup" className="text-sm font-bold text-foreground">
          Lineup
        </h3>
        <ol className="flex flex-col gap-3">
          {chosen.map((entry, index) => (
            <li key={entry.id} className="flex min-w-0 flex-wrap items-center gap-2">
              <span className="inline-flex h-6 w-14 shrink-0 items-center justify-center rounded-[6px] bg-secondary text-[11px] font-semibold text-foreground">
                Duel {index + 1}
              </span>
              <div className="min-w-40 flex-1">
                <WarEntryCard entry={entry} />
              </div>
              <span className="flex gap-1.5">
                <MoveButton
                  up
                  label={`Move “${entry.title}” up`}
                  isAtEnd={index === 0}
                  onMove={() => onMove(entry.id, -1)}
                />
                <MoveButton
                  label={`Move “${entry.title}” down`}
                  isAtEnd={index === chosen.length - 1}
                  onMove={() => onMove(entry.id, 1)}
                />
                <Button
                  type="button"
                  variant="ghost"
                  aria-label={`Take “${entry.title}” out`}
                  onClick={() => onToggle(entry.id)}
                >
                  Take out
                </Button>
              </span>
            </li>
          ))}
        </ol>
        <p role="status" className="text-xs text-muted-foreground">
          {lineup.length} of {LINEUP_SIZE} chosen. {lineupHint(lineup, entries.length)}
        </p>
      </section>

      {spare.length > 0 && (
        <section aria-labelledby="war-entries" className="flex flex-col gap-2">
          <h3 id="war-entries" className="text-sm font-bold text-foreground">
            Other entries
          </h3>
          <ul className="flex flex-col gap-3">
            {spare.map((entry) => (
              <li key={entry.id}>
                <WarEntryCard entry={entry}>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={isFull}
                    aria-label={`Add “${entry.title}” to the lineup`}
                    onClick={() => onToggle(entry.id)}
                  >
                    Add
                  </Button>
                </WarEntryCard>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
