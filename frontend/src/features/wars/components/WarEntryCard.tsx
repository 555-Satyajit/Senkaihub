import type { ReactNode } from "react";
import Image from "next/image";
import type { WarEntry } from "../model/war";

/** A sealed drawing, as its artist and the lineup's choosers see it. */
export function WarEntryCard({ entry, children }: { entry: WarEntry; children?: ReactNode }) {
  return (
    <div className="flex min-w-0 items-center gap-3 rounded-[12px] border border-border/50 bg-secondary/35 p-2.5">
      <span className="relative size-14 shrink-0 overflow-hidden rounded-[10px] bg-secondary">
        <Image
          src={entry.thumbnail_url || entry.image_url}
          alt=""
          fill
          sizes="56px"
          className="object-cover"
        />
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold text-foreground">{entry.title}</p>
        <p className="truncate text-xs text-muted-foreground">
          {entry.is_mine ? "By you" : `By ${entry.artist.display_name || entry.artist.username}`}
        </p>
      </div>
      {children}
    </div>
  );
}
