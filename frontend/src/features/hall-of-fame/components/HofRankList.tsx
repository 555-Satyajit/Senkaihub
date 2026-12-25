import { Card } from "@/components/ui/card";
import type { HallOfFameEntry } from "../model/apex-types";
import { hofCard } from "../model/hof-entry";
import {
  HofAction,
  HofAuthor,
  HofStats,
  HofTitle,
  type OnHofSharded,
} from "./HofEntryDetails";
import { HofImage } from "./HofImage";
import { HofRankBadge } from "./HofRankBadge";

/** The ranks below the podium, one row each. */
export function HofRankList({
  entries,
  onSharded,
}: {
  entries: HallOfFameEntry[];
  onSharded: OnHofSharded;
}) {
  return (
    <ol role="list" aria-label="More winners" className="flex flex-col gap-2">
      {entries.map((entry) => {
        const card = hofCard(entry);
        return (
          <li key={entry.rank}>
            <Card className="relative flex-row items-center gap-3 p-2.5">
              <HofRankBadge rank={entry.rank} />
              <HofImage card={card} className="size-16 shrink-0" />
              <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                <HofTitle card={card} />
                <HofAuthor card={card} />
                <HofStats entry={entry} />
              </div>
              <HofAction entry={entry} onSharded={onSharded} />
            </Card>
          </li>
        );
      })}
    </ol>
  );
}
