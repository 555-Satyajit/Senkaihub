"use client";

import { useState } from "react";
import { Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { SeriesKind } from "@/features/tracker";
import type { LockedPosts } from "../model/clan";
import { lockedGroupLabel } from "../model/vault-view";

const SHOWN = 6;

/** What is still locked: a count per episode or chapter, which is all the page is ever sent. */
export function LockedPostGroups({ kind, locked }: { kind: SeriesKind; locked: LockedPosts[] }) {
  const [isExpanded, setIsExpanded] = useState(false);
  if (locked.length === 0) return null;
  const shown = isExpanded ? locked : locked.slice(0, SHOWN);
  return (
    <section aria-labelledby="vault-locked" className="flex flex-col gap-3">
      <h2 id="vault-locked" className="font-heading text-sm font-bold text-foreground">
        Still locked
      </h2>
      <ul className="grid gap-2 sm:grid-cols-2">
        {shown.map((group) => (
          <li
            key={group.unlock_unit}
            className="flex items-center gap-2.5 rounded-lg border border-dashed border-border/60 bg-secondary/25 px-4 py-3 text-sm text-muted-foreground"
          >
            <Lock aria-hidden="true" className="size-4 shrink-0 text-accent" />
            {lockedGroupLabel(kind, group)}
          </li>
        ))}
      </ul>
      {locked.length > SHOWN && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-expanded={isExpanded}
          onClick={() => setIsExpanded(!isExpanded)}
          className="self-start"
        >
          {isExpanded ? "Show fewer" : `Show ${locked.length - SHOWN} more`}
        </Button>
      )}
    </section>
  );
}
