"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { runClanAction } from "@/features/clans";
import { LineupPicker } from "../components/LineupPicker";
import { useSaveLineup } from "../hooks/use-wars";
import { isSameLineup, moveEntry, presentOnly, savedLineup, toggleEntry } from "../model/lineup";
import type { WarEntry } from "../model/war";
import { WAR_ERROR_OVERRIDES } from "../model/war-errors";

/** Key it by the saved lineup, so that somebody else's change replaces an outdated draft. */
export function LineupContainer({ entries }: { entries: WarEntry[] }) {
  const saved = savedLineup(entries);
  const [draft, setDraft] = useState(saved);
  const save = useSaveLineup();
  const lineup = presentOnly(draft, entries);
  const isChanged = !isSameLineup(lineup, saved);

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <LineupPicker
        entries={entries}
        lineup={lineup}
        onToggle={(id) => setDraft(toggleEntry(lineup, id))}
        onMove={(id, by) => setDraft(moveEntry(lineup, id, by))}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="button"
          disabled={!isChanged || lineup.length === 0 || save.isPending}
          onClick={() =>
            void runClanAction(() => save.mutateAsync(lineup), "Lineup saved", WAR_ERROR_OVERRIDES)
          }
        >
          {save.isPending ? "Saving…" : "Save lineup"}
        </Button>
        {isChanged && <p className="text-xs text-muted-foreground">You have unsaved changes.</p>}
      </div>
    </div>
  );
}
